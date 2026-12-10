# -*- coding: utf-8 -*-
"""Ask a batch of documents what they are, before believing their file names.

Intake has one step where a person asserts something a file cannot prove about
itself: `normalize_names.py --dirs <folder> --as main` decides the kind, and
`check_kind_guard.py` then argues the *kind* against the same DOI's other kind.
Neither asks the easier and more damaging question, which is whether the DOI in
the name is the DOI of the document. It is not a hypothetical:

  * on 2026-10-29 a cache named for one DOI held another paper's text, and a
    reference-list hit alone had looked like verification;
  * on 2026-10-30 `wechat-wiley-chem.pdf`, a QR-code promotional page, was filed
    as `__main.pdf` for 13 DOIs, and 36 database rows rested on it;
  * and `归档_分工B_1022/pdf` holds `10.1002_adma._please.pdf` and
    `10.1002_anie.200_will.pdf` - accepted manuscripts saved before the
    publisher assigned a number, whose page 1 literally reads
    `DOI: 10.1002/adma.((please add manuscript number))`. `looks_like_doi` passes
    both, because it only looks at the prefix, so the renamer would cheerfully
    canonise them into `10.1002_adma._please__main.pdf` and the corpus would
    gain two DOIs that resolve nowhere.

So a document states its own DOI, usually in the running head or the citation
line on page 1, and this reads it. Three signals are reported together and the
verdict needs the name to appear among them - a publisher cover page that prints
the article's DOI is agreement even when the body prints nothing.

Verdicts:

    self-agrees   the name's DOI is printed in the document. Land it.
    name-wrong    the document prints a DOI and it is not the name's. The printed
                  one wins; renaming is `fix_cache_doi.py`, whose own rule is that
                  a re-attribution needs external corroboration.
    unproven      no DOI anywhere in the pages read. Not evidence of a wrong name,
                  only of no name: read more pages, or resolve by title.
    not-a-doi     the stem does not decode to a plausible DOI. Never canonise it.
    unreadable    the file would not open, or has no text layer.

Reads only, until `--quarantine`: that moves every document this tool could not
confirm into the sibling folder `unresolved/`, so the folder that is about to be
registered in `textindex.FOLDERS` holds only identities the documents themselves
attest. Exit 1 unless every document self-agrees.

Usage:
    python 工作_si_main/intake_identity.py --dir 归档_分工B_1022/pdf
    python 工作_si_main/intake_identity.py --dir <folder> --pages 3 \
        --out 数据文件/_intake_identity_<tag>.json
    python 工作_si_main/intake_identity.py --dir <folder> --quarantine
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(ROOT, '数据文件')

import cofnames as C          # noqa: E402
import textindex as T         # noqa: E402

DOC_EXT = ('.pdf', '.docx', '.doc', '.txt')
# a DOI as a publisher prints it. The tail stops at whitespace and at the
# punctuation a copy of the DOI tends to carry (`10.1021/jacs.0c05970,`), but a
# real suffix ends in alphanumerics, so a trailing `).>”,;` is shaved off below.
DOI_RE = re.compile(r'(?:(?:https?://(?:dx\.)?doi\.org/|DOI[:\s]*)?)(10\.\d{4,5}/[^\s|<>{}"\'\\]+)')
TRAIL = ' \t.,;:!?)]}>”’"\''


def plausible(stem):
    """`cofnames.plausible_doi`, under the name this tool's verdicts use.

    One spelling of the rule, in the module that writes names: `build_plan` in
    `normalize_names.py` refuses the same stems this reports as `not-a-doi`, so a
    file cannot be canonised past a check it would have failed.
    """
    return C.plausible_doi(stem)


def stem_to_doi(stem):
    return C.doi_from_stem(stem)


def page_text(path, pages):
    """The first `pages` pages of text, or None when there is no text layer."""
    low = path.lower()
    try:
        if low.endswith('.pdf'):
            import pymupdf
            with pymupdf.open(path) as doc:
                return '\n'.join(doc[i].get_text() for i in range(min(pages, doc.page_count)))
        if low.endswith('.txt'):
            with open(path, encoding='utf-8', errors='ignore') as fh:
                return fh.read(60000)
        if low.endswith(('.docx', '.doc')):
            import zipfile
            with zipfile.ZipFile(path) as z:
                xml = z.read('word/document.xml').decode('utf-8', 'ignore')
            return re.sub(r'<[^>]+>', ' ', xml)
    except Exception as exc:                       # noqa: BLE001 - a bad file is a result
        return None if not isinstance(exc, KeyboardInterrupt) else exc
    return None


def pdf_shape(path):
    """(pages, characters) of a document, or (0, 0) when it is not a PDF.

    A body floor exists because the identifier check alone cannot see a preview: on
    2026-10-30 `chem.201904860.pdf` arrived, printed its own DOI and its own title on
    one page of 2,710 characters over 11 images, and passed every identity test above -
    it is a Wiley article-preview sheet, the same class as the `wechat-wiley-chem.pdf`
    flyer that 36 rows once rested on. A paper that made a COF is not one page long.
    """
    if not str(path).lower().endswith('.pdf'):
        return 0, 0
    try:
        import pymupdf
        with pymupdf.open(path) as doc:
            return doc.page_count, sum(len(p.get_text()) for p in doc)
    except Exception:                              # noqa: BLE001 - a bad file is a result
        return 0, 0


def printed_dois(text):
    out = []
    for m in DOI_RE.finditer(text or ''):
        d = m.group(1).rstrip(TRAIL)
        if d not in out:
            out.append(d)
    return out


def canon(doi):
    """A DOI as one value, for comparison only.

    Nature writes the same identifier it registers in running-head capitals
    (`10.1038/NCHEM.2689` for `10.1038/nchem.2689`), and a case-sensitive compare
    called that a wrong name. Dashes come in three code points for the same
    reason, so `S1872‐2067(22)…` with U+2010 reads as the ASCII one.
    """
    return (doi or '').translate(str.maketrans('\u2010\u2011\u2012\u2013\u2014\u2015',
                                               '------')).lower()


def inspect(path, pages):
    """One document -> (verdict, name_doi, printed list, note)."""
    name = os.path.basename(path)
    stem = C.parse_name(name)['doi'] or os.path.splitext(name)[0]
    doi = stem_to_doi(stem)
    if not plausible(stem):
        return 'not-a-doi', doi, [], 'the stem does not decode to a DOI'
    text = page_text(path, pages)
    if text is None:
        return 'unreadable', doi, [], 'would not open'
    if not text.strip():
        return 'unreadable', doi, [], 'no text layer'
    got = printed_dois(text)
    if not got:
        return 'unproven', doi, [], 'no DOI in the first page(s)'
    if any(canon(g) == canon(doi) for g in got):
        return 'self-agrees', doi, got, ''
    return 'name-wrong', doi, got, 'the document prints a different DOI'


UNCONFIRMED = 'unresolved'


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def token_coverage(needle, haystack):
    """Fraction of `needle`'s meaningful tokens present in `haystack`.

    The same shape of test gate 1 uses on a quote: an outside record is accepted as
    this document's identity only if the document itself prints the record's title.
    Tokens shorter than 4 characters are skipped - `the`, `of`, `a` prove nothing.
    """
    ht = set(norm(haystack).split())
    words = [w for w in norm(needle).split() if len(w) >= 4]
    if not words:
        return 0.0
    return len([w for w in words if w in ht]) / float(len(words))


def holding(doi):
    """Which part of this DOI the corpus already holds, as ['main'] / ['si'] / both.

    Asked through the index, so the answer is the one every other tool in the pipeline
    gives. The part matters: 15 of these 21 bodies were already there, but a batch of
    bodies is not a duplicate at all where the corpus holds only the SI - and the SI is
    the half a row's conditions usually are *not* in.
    """
    stem = (doi or '').replace('/', '_', 1)
    parts = []
    if not stem:
        return parts
    if T.texts(stem, T.MAIN) or T.pdfs(stem, T.MAIN):
        parts.append('main')
    if T.texts(stem, T.SI) or T.pdfs(stem, T.SI):
        parts.append('si')
    return parts


def title_from_document(text, fname):
    """The document's own title, in the spelling the document prints.

    The names in this batch are copy-pastes with the spaces eaten by the download
    (`two-dimensionalphthalocyanine`, `frameworkas a strong electrophile`,
    `photoreduction withH2O`), and a query built from such a name matches nothing:
    measured, Europe PMC returns 1 record for the real title of the phthalocyanine
    paper and 0 for the name as received. The document, though, prints its title
    correctly, so the name is used only to *find* that title: strip the spaces from
    both sides, and when the eaten version sits inside the page, hand back the spaced
    words the page actually used.
    """
    words = re.findall(r"[A-Za-z0-9\u00c0-\u024f'\-]+", text[:4000])
    # compare on letters-and-digits only: the eaten name has lost its spaces *and*
    # its hyphens (`two-dimensionalphthalocyanine`), while the page keeps the hyphen
    reduced = [re.sub(r'[^a-z0-9]', '', w.lower()) for w in words]
    joined = ''.join(reduced)
    needle = re.sub(r'[^a-z0-9]', '', re.sub(r'\(\d+\)\s*$', '', fname.lower()))
    if not needle or needle not in joined:
        return ''
    at = joined.find(needle)
    run, out = 0, []
    for i, w in enumerate(words):
        if out:
            out.append(w)
        elif run + len(reduced[i]) > at:
            out = [w]
        run += len(reduced[i])
        if out and run >= at + len(needle):
            break
    return ' '.join(out)[:200]


MIN_BODY_PAGES = 3
MIN_BODY_CHARS = 5000


def identify(path, pages, offline=False):
    """One document whose *name* says nothing -> what it is.

    Measured on the batch that arrived 2026-10-30 by WeChat: 6 files named like
    `anie.202417115.pdf` (a Wiley article number, not a DOI) and 15 named like
    `Synthesis of a phthalocyanine 2D covalent organic framework.pdf` (a title, no
    identifier at all). `inspect()` short-circuits those to `not-a-doi` and never
    opens them, which is right for a rename plan and useless for an intake: the
    person who downloaded them cannot be asked to also type the DOI, and a file
    filed by hand is exactly how a neighbouring paper lands under the wrong name.

    So the document is read. Its own DOI, if it prints one on the pages read, is the
    identity, but only after Crossref agrees on the title - the standing rule that a
    re-attribution needs external corroboration, applied to an intake rather than to
    a cache. No printed DOI: the file name is used as a title query and the hit has
    to be printed inside the document.
    """
    name = os.path.basename(path)
    out = {'file': name, 'verdict': '', 'doi': '', 'printed': [], 'title': '',
           'coverage': None, 'held': False, 'held_parts': [], 'note': ''}
    text = page_text(path, pages)
    if not text or not text.strip():
        out['verdict'] = 'unreadable'
        out['note'] = 'would not open, or has no text layer'
        return out
    got = [d for d in printed_dois(text) if plausible(d)]
    out['printed'] = got[:4]
    import crossref as X
    best, ties = own_doi(text, name)
    if best:
        from build_nodoi_mention_queue import canonical_doi as fold
        # Wiley prints one paper as two DOIs (`anie` = International Edition, `ange` =
        # the German one), and an accepted-manuscript cover page often carries only the
        # `ange` spelling. The corpus is named for the edition the rest of the pipeline
        # already uses, so the collapse - the mention queue's own, shared import so the
        # two routes cannot disagree about what one paper is - is applied before the
        # external check: the identifier asserted is the identifier checked.
        answered = fold(best)
        t, src = crossref_title(answered, offline=offline)
        if str(t).startswith('crossref failed') and not offline:
            recs, esrc = epmc('DOI:"%s"' % answered)
            if not recs and answered != best:
                recs, esrc = epmc('DOI:"%s"' % best)
                if recs:
                    answered = best
            if recs:
                t, src = recs[0]['title'], esrc
        cov = token_coverage(t, text) if t and not str(t).startswith('crossref failed') else -1.0
        out['coverage'] = None if cov < 0 else round(cov, 2)
        out['doi'] = answered
        out['title'] = '' if str(t).startswith('crossref failed') else t
        # A title the outside index names and the document prints is the strongest
        # agreement available here: it decides, even when a second DOI also appears on
        # the page (a Data Availability DOI, or the same identifier in running-head
        # capitals). Ties are reported, not treated as doubt, because the tie rule only
        # exists to stop a *reference* DOI winning - and a reference's title is not the
        # title of the page it sits on.
        if cov >= 0.6:
            out['verdict'] = 'identity-printed'
            out['note'] = 'title check by %s%s%s' % (
                src, '' if answered == best else ' (named for %s, folded to this one)' % best,
                '' if ties == 1 else ' (%d identifiers printed; this one is '
                'the one whose title is inside)' % ties)
        elif cov < 0:
            out['verdict'] = 'identity-unverified'
            out['note'] = 'neither outside index answered (%s)' % src
        else:
            out['verdict'] = 'identity-ambiguous'
            out['note'] = ('the DOI these pages print resolves to a title only %.0f%% of '
                           'which is inside; %d candidate(s) printed'
                           % (100 * cov, len(set(out['printed']))))
        out['held_parts'] = holding(out['doi'])
        out['held'] = 'main' in out['held_parts']
        return out
    title_q = title_from_document(text, os.path.splitext(name)[0]) \
        or re.sub(r'\s*\(\d+\)\s*$', '', os.path.splitext(name)[0])
    hits, source = ([], 'offline') if offline else X.search_bib(title_q)
    if not hits and not offline:
        recs, esrc = epmc('TITLE:"%s"' % title_q, rows=2)
        hits = [{'doi': r['doi'], 'title': r['title']} for r in recs]
        source = esrc
    if not hits and not offline:
        # the phrase query failed, which is what a hyphenated or re-set title does to a
        # name copied out of a browser: ask for the words instead of the string. The
        # document still has to print the record's title, so this cannot invent one.
        rare = sorted({re.sub(r'[^a-z]', '', w.lower())
                       for w in re.split(r'[\s_\-:,;()]+', title_q) if len(w) >= 8})
        rare = [w for w in rare if len(w) >= 8][:5]
        if rare:
            recs, esrc = epmc(' AND '.join('TITLE:%s' % w for w in rare), rows=3)
            hits = [{'doi': r['doi'], 'title': r['title']} for r in recs]
            source = '%s(word-set)' % esrc
    for h in hits or []:
        if not h.get('doi'):
            continue
        cov = token_coverage(h.get('title') or '', text)
        if cov >= 0.6:
            out['verdict'] = 'identity-by-title'
            out['doi'] = canonical_doi_shape(h['doi'])
            out['title'] = h['title']
            out['coverage'] = round(cov, 2)
            out['note'] = 'no DOI printed; %s title query, corroborated inside' % source
            out['held_parts'] = holding(out['doi'])
            out['held'] = 'main' in out['held_parts']
            return out
    out['verdict'] = 'identity-unresolved'
    out['note'] = ('no DOI printed and no %s title hit printed inside (tried %d)'
                   % (source or 'Crossref', len(hits or [])))
    return out


def canonical_doi_shape(doi):
    """The canonical spelling of a DOI an outside record handed back."""
    return (doi or '').strip().lower()


# A DOI a publisher prints on every one of its pages before an article number is
# assigned, or that a regex cut short. `plausible()` only tests the prefix, so all of
# these pass it, and one of them was this batch's answer for `pen.25015.pdf`.
TEMPLATE = re.compile(r'(b000000x|please|captured|^10\.\d{4,5}/[a-z.]{1,12}$)', re.I)


def own_doi(text, fname):
    """The DOI this document states for itself, or None.

    Three signals, in this order:
      * a printed DOI whose suffix is the article number the file was downloaded
        under - name and document agree, which is the strongest thing an unnamed
        intake can ask for;
      * otherwise the printed DOI that appears most often in the pages read, because
        a paper repeats its own identifier in the header, the citation line and the
        open-access badge while a reference appears once;
      * never a template placeholder, and never a capture the regex cut short
        (`10.1002/pen` from `10.1002/pen.25015`): `strict_doi` is the mention queue's
        own four-digit-suffix test, shared import so the two cannot drift.
    """
    from build_nodoi_mention_queue import plausible_doi as strict_doi
    got = [d for d in printed_dois(text) if strict_doi(d) and not TEMPLATE.search(d)]
    if not got:
        return None, 0
    code = re.sub(r'[^a-z0-9]', '', os.path.splitext(fname)[0].lower())
    if code:
        for d in got:
            if re.sub(r'[^a-z0-9]', '', d.split('/', 1)[-1].lower()) in code or \
               code in re.sub(r'[^a-z0-9]', '', d.lower()):
                return d, got.count(d)
    ranked = sorted(set(got), key=lambda d: (-got.count(d), d))
    ties = len([d for d in set(got) if got.count(d) == got.count(ranked[0])])
    return ranked[0], ties


def crossref_title(doi, offline=False):
    """`crossref.title` with the throttle this API asks for: it answers 429 when a
    batch of 20 goes through it at full speed, and a rate limit is not evidence that
    a DOI does not match its document."""
    import crossref as X
    if offline:
        return X.title(doi, offline=True)
    for i, wait in enumerate((0, 4, 9, 18)):
        if wait:
            time.sleep(wait)
        t, src = X.title(doi, offline=False)
        if not str(t).startswith('crossref failed'):
            return t, src
        if '429' not in str(t) and i >= 2:
            return t, src
    return t, src


EPMC_REST = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'


def epmc(query, rows=3):
    """Ask Europe PMC, the second outside index, when Crossref is throttling.

    Measured on this batch: 9 of 21 documents could not be externally checked because
    `api.crossref.org` answered 429 through the retry ladder. A rate limit is a fact
    about the caller, not about the document, and leaving 9 identities unverified for
    that reason is a worse answer than asking an index that answers - Europe PMC
    resolves `DOI:"..."` to a title and `TITLE:"..."` back to a DOI, over plain
    urllib, without a key. Same contract as the Crossref calls: it only ever *names*
    a title, and the document still has to print it.
    """
    import urllib.error
    import urllib.parse
    import urllib.request
    u = (EPMC_REST + '?query=' + urllib.parse.quote(query)
         + '&format=json&resultType=lite&pageSize=%d' % rows)
    try:
        req = urllib.request.Request(u, headers={'User-Agent': 'COF-audit/1.0'})
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return [], 'epmc error: %s' % e
    out = [{'doi': (rec.get('doi') or '').strip(), 'title': rec.get('title') or ''}
           for rec in ((d.get('resultList') or {}).get('result') or [])]
    return [o for o in out if o['doi'] and o['title']], 'epmc'


PART = {'main': '--main', 'si': '--si'}


def identify_mode(a):
    """Read a batch of unnamed documents and say what each one is.

    The sheet this writes is the input `browser_intake.py` installs from, because that
    is the only tool allowed to put a byte string into the corpus under a canonical
    name (magic bytes, a size floor, a ledger). Identity is asserted here; landing is
    refused there if the file is not a document. Keeping the two apart is the point:
    this run cannot, by itself, put anything in the corpus.
    """
    rows = []
    counts = collections.Counter()
    for d in a.dir:
        dd = os.path.abspath(d)
        if not os.path.isdir(dd):
            print('no such folder:', d)
            continue
        T.build(force=True)
        for fp in T._walk(dd):
            if not fp.lower().endswith(DOC_EXT):
                continue
            r = identify(fp, a.pages, offline=a.offline)
            if r['doi']:
                r['pages'], r['chars'] = pdf_shape(fp)
                if (r['verdict'] in ('identity-printed', 'identity-by-title')
                        and r['chars'] and (r['pages'] < MIN_BODY_PAGES
                                            or r['chars'] < MIN_BODY_CHARS)):
                    r['verdict'] = 'front-matter-only'
                    r['note'] = ('%d page(s), %d characters: a preview sheet that prints '
                                 'its DOI and its title, not an article body'
                                 % (r['pages'], r['chars']))
            time.sleep(0.4)
            r['rel'] = os.path.relpath(fp, ROOT).replace(os.sep, '/')
            counts[r['verdict']] += 1
            rows.append(r)
    print('intake identify: %d document(s) read over %d page(s) each'
          % (len(rows), a.pages))
    for k in ('identity-printed', 'identity-by-title', 'front-matter-only',
              'identity-ambiguous', 'identity-unverified', 'identity-unresolved',
              'unreadable'):
        if counts[k]:
            print('  %-21s %4d' % (k, counts[k]))
    for r in rows[:a.show]:
        print('  [%-21s] %-46s %s' % (r['verdict'], r['file'][:46], r['doi'] or '-'))
        if r['title']:
            print('       %s%s' % (r['title'][:96], '  [HELD]' if r['held'] else ''))
        if r['note']:
            print('       %s' % r['note'][:120])
    fresh = [r for r in rows if r['verdict'] in ('identity-printed', 'identity-by-title')
             and r['doi'] and not r['held']]
    si_only = [r for r in rows if r['doi'] and not r['held'] and r.get('held_parts')]
    sheet = os.path.join(DATA_DIR, '_intake_identified_%s.tsv' % a.date) if a.apply else ''
    if sheet:
        with open(sheet, 'w', encoding='utf-8') as f:
            for r in fresh:
                f.write('%s\t%s\n' % (r['doi'], r['rel']))
    print('  installable (identified, no body in the corpus): %d' % len(fresh))
    print('  body already in the corpus, will not be landed twice: %d'
          % len([r for r in rows if r.get('held')]))
    print('  of the installable, only the SI was there (the body is new): %d%s'
          % (len(si_only), ': ' + ', '.join(r['doi'] for r in si_only[:6]) if si_only else ''))
    print('  verdict_identity: %s' % ('yes' if rows and len(fresh) + len([
        r for r in rows if r.get('held')]) == len(rows) else
        'no (%d unresolved)' % (len(rows) - len(fresh) - len([r for r in rows
                                                              if r.get('held')]))))
    if sheet:
        print('  next: python 工作_si_main/browser_intake.py ' +
              ' '.join(['--doi %s --name %s' % (r['doi'], os.path.basename(r['rel']))
                        for r in fresh[:3]]) +
              ' ... --downloads-dir %s --out-dir 工作_si_main/pdf --apply'
              % os.path.relpath(os.path.dirname(rows[0]['rel']), ROOT).replace(os.sep, '/'))
        print('  sheet:', sheet)
    if a.out:
        json.dump({'pages': a.pages, 'dirs': a.dir, 'counts': dict(counts),
                   'rows': rows, 'installable': [r['doi'] for r in fresh]},
                  open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', a.out)
    return 0 if fresh or rows else 1



def quarantine(rows):
    """Move what this tool cannot confirm out of the folder the index will read.

    Registering an intake folder is what makes the corpus see a batch, and the
    index takes the *folder's* kind claim for a name that does not carry one -
    so a `10.1016_s1872.pdf` left in a registered folder enters the corpus as DOI
    `10.1016/s1872`, an identifier its own first page contradicts. The uncertain
    files are kept (a paper nobody has resolved is evidence, not debris), but kept
    in the sibling folder, which no index walk starts in and no rename plans.
    """
    moved = []
    for r in rows:
        if r['verdict'] == 'self-agrees':
            continue
        src = os.path.join(ROOT, r['file'].replace('/', os.sep))
        dst_dir = os.path.join(os.path.dirname(os.path.dirname(src)), UNCONFIRMED)
        try:
            os.makedirs(dst_dir, exist_ok=True)
            dst = os.path.join(dst_dir, os.path.basename(src))
            if os.path.exists(dst):
                r['quarantine'] = 'already there'
                continue
            shutil.move(src, dst)
            r['quarantine'] = os.path.relpath(dst, ROOT).replace(os.sep, '/')
            moved.append(r['quarantine'])
        except OSError as exc:
            r['quarantine'] = 'failed: %s' % exc
    return moved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', action='append', required=True,
                    help='a folder to interrogate; repeatable')
    ap.add_argument('--pages', type=int, default=2,
                    help='how many pages to read (a SI cover page states the DOI '
                         'on page 1, an Elsevier article may not until page 2)')
    ap.add_argument('--show', type=int, default=25)
    ap.add_argument('--identify', action='store_true',
                    help='the names say nothing; read the documents instead and '
                         'report what each one is')
    ap.add_argument('--date', default=datetime.date.today().strftime('%Y%m%d'))
    ap.add_argument('--out', default='')
    ap.add_argument('--quarantine', action='store_true',
                    help='move every document that is not `self-agrees` into the '
                         'sibling folder `unresolved`, so a registered intake '
                         'folder can only ever hold confirmed identities')
    ap.add_argument('--apply', dest='apply', action='store_true',
                    help='in --identify mode: write the install sheet for '
                         'browser_intake.py; without it, nothing is claimed')
    ap.add_argument('--offline', action='store_true',
                    help='answer the Crossref title check from the cache only')
    a = ap.parse_args()

    if a.identify:
        sys.exit(identify_mode(a))

    counts = collections.Counter()
    rows = []
    for d in a.dir:
        dd = os.path.abspath(d)
        if not os.path.isdir(dd):
            print('no such folder:', d)
            continue
        T.build(force=True)
        for fp in T._walk(dd):
            if not fp.lower().endswith(DOC_EXT):
                continue
            verdict, doi, got, note = inspect(fp, a.pages)
            counts[verdict] += 1
            rows.append({'file': os.path.relpath(fp, ROOT).replace(os.sep, '/'),
                         'doi': doi, 'verdict': verdict, 'printed': got[:4],
                         'note': note})

    order = ['self-agrees', 'name-wrong', 'not-a-doi', 'unproven', 'unreadable']
    print('intake identity: %d document(s) read over %d page(s) each'
          % (len(rows), a.pages))
    for k in order:
        if counts[k]:
            print('  %-12s %4d' % (k, counts[k]))
    for r in [x for x in rows if x['verdict'] != 'self-agrees'][:a.show]:
        print('  [%-11s] %s\n      name=%s printed=%s  %s'
              % (r['verdict'], r['file'], r['doi'], r['printed'], r['note']))
    if sum(counts[k] for k in order) > len(rows):
        print('  ... truncated, pass --show')
    bad = len(rows) - counts['self-agrees']
    moved = quarantine(rows) if a.quarantine else []
    if moved:
        print('  quarantined to the sibling `%s/`: %d' % (UNCONFIRMED, len(moved)))
    print('  verdict_intake_identity: %s' % ('yes' if rows and not bad else
                                             ('no (%d not confirmed)' % bad if rows
                                              else 'no (nothing read)')))
    print('  next: %s' % ('land it - repo_land.py --documents' if not bad else
                          'name-wrong -> fix_cache_doi.py, not-a-doi -> resolve the '
                          'DOI from the title before canonising, unproven -> --pages 5'))
    if a.out:
        out = os.path.abspath(a.out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump({'pages': a.pages, 'dirs': a.dir, 'counts': dict(counts),
                   'verdict_intake_identity': not bad,
                   'quarantined': moved, 'rows': rows},
                  open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', out)
    sys.exit(1 if bad or not rows else 0)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
