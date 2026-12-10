# -*- coding: utf-8 -*-
"""Gate 2 of the three pre-write checks: does the document a quote came from
actually belong to the DOI the job claims?

Why this exists: a job's `doi` comes from the *file name* of the PDF the cache
was extracted from, and file names have been wrong before (a zip entry called
`10.1007/s40843-025-3950-x` turned out to be `...-026-4165-1`). apply_body_audit
proves the quote is verbatim and in the right kind of document; it does not prove
the document is the paper the row cites. This script does, from two independent
signals inside the cache text itself:

  doi mark   - the DOI string (or its registration agency suffix) printed in the
               document, which SI headers and page footers carry;
  title mark - the row's `paper_title` present in the document.

A DOI string inside a document says nothing by itself: every paper cites other
papers, and a reference list is full of DOIs. On 2026-10-29 the file named
`10.1038_s41467-020-15918-1__SI__layout.txt` was called `verified` for that DOI
because the string was in it once - as the last element of a numbered reference,
"…proton super flow. Nat. Commun. 2020, 11, DOI:10.1038/s41467-020-15918-1. S9" -
while its own cover page reads "Supporting Information for Crystalline and Stable
Benzofuran-Linked Covalent Organic Frameworks…" (10.1021/jacs.0c05970). So a DOI
occurrence is only a mark when it is not a citation: occurrences at or after the
document's References heading, or in a window that ends with a journal-year-volume
citation pattern, are labelled `cited-in-reference` and dropped. What is left can
be a publisher DOI line, an ACS download watermark, or nothing.

The title test is deliberately NOT a contiguous substring match. ACS SI cover
pages retype the title, so the same paper reads "…Specific Surface Area and Gas
Storage Capacity" in the SI where Crossref says "…Surface Areas and Gas Storage
Capacities", "sp2" where the DOI record prints "sp 2", "Interlayer-Shifting"
where it prints "Interlayer Shifting". A substring rule called nine of the
twenty-four DOIs in the acs_20261028 batch unverifiable when their cover page
names the paper in front of the authors. So a title mark means: the fraction of
the title's significant words that appear in the first 800 characters is high
(>= 0.75) AND those words are not scattered - the longest consecutive run is at
least five words. Both conditions are reported per DOI, with the words that did
not match, so a human can see what the rule saw.

A row is `verified` when either signal is present, `strong` when both are, and
`no_identity_mark` when neither is: that document must not be written on until a
human has read its first page. A `paper_title` the DB holds in another script
(e.g. Chinese) yields no Latin tokens, so the title signal reports `title-unusable`
rather than pretending to fail - the verdict then rests on the DOI mark alone,
which is the stricter of the two.

Signal 3, consulted only when both in-file signals fail: Crossref's title for the
claimed DOI, matched against the first 1200 characters of the cache on the same
fraction/run rule (`crossref.py`, answers kept in `数据文件/_crossref_titles.json`).
Without it, a document that names neither its DOI nor an English title can never
be verified - which is how the 2026-10-29 re-attribution of
`10.1021/jacs.0c05970`'s SI would have had to stay a hand call. DOIs whose verdict
rests on it are listed in `verified_by_crossref`, because an external lookup is a
weaker claim than the publisher's own watermark and a reviewer should see how many
rows depend on it. `CROSSREF=off` skips the lookup entirely.

  AUDIT_JOBS=<jobs.json> [AUDIT_SRC=si] python 工作_si_main/verify_job_doi_identity.py [--out f.json]


Exit code 1 if any DOI in the batch has no identity mark.
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
from audit_body_candidates import clean  # noqa: E402
import crossref as X  # noqa: E402
import textindex as T  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
JOBS = os.environ.get('AUDIT_JOBS') or os.path.join(ROOT, '数据文件', '_audit_body_apply.json')
OUT = ''

WORD = re.compile(r"[A-Za-z][A-Za-z'’-]+")

REF_HEADING_RE = re.compile(
    r'(?:^|[\s.])(references(?:\s+(?:and|to)\s+notes)?|notes\s+and\s+references'
    r'|bibliography|literature\s+cited)\s*[:.\s]', re.I)

# the 60 characters right before a DOI, read as a citation: `<journal abbrev>
# 2020, 11, DOI:` or `Chem. Mater. (2019) 31, 1234`. A publisher's own DOI line
# sits under the title on the cover page and does not read like that.
CITED_JUST_BEFORE_RE = re.compile(
    r'(?:\b(?:1[5-9]|20)\d{2}\b[\s,()]{0,3}(?:vol\.?\s*)?[a-z0-9]{1,10}'
    r'(?:[,.]\s*(?:[a-z]{1,5}\.?\s*)?[\d.ivx]{1,8})*[,.]?\s*)'
    r'(?:doi[:\s=]*|https?://doi\.org/)?\s*$', re.I)


def _occurrences(haystack, needle):
    i = haystack.find(needle)
    while i >= 0:
        yield i
        i = haystack.find(needle, i + 1)


def squash(s):
    return re.sub(r'\s+', ' ', s or '').strip()


STOP = {'a', 'an', 'the', 'and', 'of', 'in', 'for', 'to', 'via', 'by', 'on', 'with',
        'from', 'at', 'its', 'their'}


def tokens(s):
    """Significant lowercase words, with `sp2`/`sp 2` and hyphens folded away."""
    s = re.sub(r'(?<=[a-z])\s+(?=\d)', '', (s or '').lower())
    s = s.replace('-', ' ').replace('\u2013', ' ')
    return [w for w in WORD.findall(s) if w not in STOP and len(w) > 1]


def title_run(title_words, head_words):
    """Fraction of the title's words present in the head, and longest consecutive run."""
    if not title_words:
        return 0.0, 0, []
    head = set(head_words)
    hit = [w for w in title_words if w in head]
    best = cur = 0
    seq = []
    cur_seq = []
    for w in title_words:
        if w in head:
            cur += 1
            cur_seq.append(w)
            if cur > best:
                best, seq = cur, list(cur_seq)
        else:
            cur = 0
            cur_seq = []
    return len(hit) / len(title_words), best, [w for w in title_words if w not in head]


def ref_section_start(t):
    """Where the document starts listing *other* documents, or None.

    A DOI past that point is a citation, not an identity mark. The heading only
    counts from 40% of the way in: an SI cover page prints a section list that can
    contain the word "References", and so can a title.
    """
    for m in REF_HEADING_RE.finditer(t):
        if m.start() >= 0.4 * len(t):
            return m.start()
    return None


def cited_instead_of_printed(t, i, ref_start):
    """True when the DOI occurrence at i is a reference-list entry, not a mark."""
    if ref_start is not None and i >= ref_start:
        return True
    if i < 0.6 * len(t):
        # a cover-page / header DOI line sits early; only late hits need the
        # citation-signature test
        return False
    return bool(CITED_JUST_BEFORE_RE.search(t[max(0, i - 60):i]))


def marks(text, doi, title):
    """(doi_signal, title_signal, detail) for one cache against one claimed DOI."""
    t = squash(clean(text)).lower()
    stem = doi.replace('/', '_').lower()
    suffix = doi.split('/', 1)[1].lower() if '/' in doi else doi.lower()
    needles = [doi.lower(), stem] + ([suffix] if len(suffix) > 6 else [])
    ref_start = ref_section_start(t)
    hits = sorted({j for n in needles for j in _occurrences(t, n)})
    clean_text = clean(text)
    head = tokens(squash(clean_text[:800]))
    title_words = tokens(title)
    frac, run, missing = title_run(title_words, head)
    title_hit = frac >= 0.75 and run >= 5
    detail = ('title-unusable' if not title_words else
              f'title words {frac:.2f}, longest run {run}')
    if missing:
        detail += f', absent {missing[:6]}'
    doi_hit = False
    for i in hits:
        window = t[max(0, i - 90):i + 90]
        if 'article-supplement' in window or '_si_001' in window:
            # the ACS download watermark is ACS's own assertion of which article
            # the file is, stamped on the page; it is never a reference entry
            doi_hit = True
            detail = f'acs-download-watermark: ' + window + ' | ' + detail
            break
        if cited_instead_of_printed(t, i, ref_start):
            # keep looking - one printed occurrence is enough - but record what
            # was thrown away, because "the DOI is in the file" is exactly what a
            # reviewer would otherwise conclude from a bare pass
            detail = (f'cited-in-reference (thrown away): ' + window + ' | ' + detail)
            continue
        doi_hit = True
        kind = 'doi-printed' if '10.' in window else 'manuscript-id-only'
        if ref_start is not None:
            kind += f', before the reference list at {ref_start}/{len(t)}'
        detail = f'{kind}: ' + window + ' | ' + detail
        break
    if not doi_hit:
        # The watermark above is only reachable when a DOI needle occurs in the
        # text, and on an ACS SI none does: ACS stamps its own *manuscript ID*,
        # `<journal code><last DOI segment>_si_001`, and the code is an
        # abbreviation that appears nowhere in the DOI (`jacs` -> `ja`,
        # `acs.chemmater` -> `cm`). Anchoring on the DOI's last segment keeps it
        # falsifiable in the useful direction - a footer whose ID does not contain
        # that segment is a different article's SI. No reference-list veto here:
        # the stamp sits in the page footer, so it lands after the references, and
        # `_si_<n>` is a string no citation ever contains. Measured 2026-10-31 by
        # acs_si_watermark.py: 189 of 607 SI DOIs carry one, 0 contradict their
        # filename, and 80 no-DOI rows have such a candidate.
        seg = suffix.rsplit('.', 1)[-1]
        if len(seg) >= 6:
            m = re.search(r'[a-z]{2,6}' + re.escape(seg) + r'_si_\d+', t)
            if m:
                i = m.start()
                doi_hit = True
                detail = ('acs-manuscript-id-watermark: '
                          + t[max(0, i - 90):i + 90] + ' | ' + detail)
    if not doi_hit and not detail.startswith('cited-in-reference'):
        detail = ('no-doi-string' if not hits else 'doi-only-in-references') + ' | ' + detail
    return doi_hit, title_hit, detail


def crossref_mark(text, xref_title):
    """Signal 3: does the document's own head name the title Crossref gives the DOI?

    Only consulted when the two in-file signals both failed, and it only fires on
    the same rule the title signal uses (fraction >= 0.75 of the title's words,
    longest run >= 5), so a document that merely shares a few words with the
    claimed paper stays blocked. This is what makes a re-attribution auditable
    without a human in the loop: the DB's `paper_title` is often a translation,
    which yields no Latin tokens at all, and an SI cover page does not have to
    print its own DOI.
    """
    if not xref_title:
        return False, ''
    head = tokens(squash(clean(text))[:1200])
    frac, run, missing = title_run(tokens(xref_title), head)
    ok = frac >= 0.75 and run >= 5
    return ok, (f'crossref-title frac={frac:.2f} run={run} {xref_title[:70]!r}'
                if ok else
                f'crossref-title NO ({frac:.2f}/{run}) {xref_title[:70]!r}'
                + (f', absent {missing[:6]}' if missing else ''))


def main():
    # a local, not the module default: assigning to `OUT` in here made it local to
    # the whole function, so a run without `--out` died with UnboundLocalError on
    # the write at the bottom instead of simply not writing
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else OUT
    rows = json.load(open(DB, encoding='utf-8'))
    jobs = json.load(open(JOBS, encoding='utf-8'))
    T.build(force=True)

    per_doi, seen, xrefs = {}, {}, {}
    for job in jobs:
        doi = job.get('doi') or ''
        src = job.get('src', 'body')
        if not doi:
            continue
        key = (doi, src)
        if key not in seen:
            cands = T.texts(doi.replace('/', '_'), T.SI if src == 'si' else T.MAIN)
            seen[key] = (open(cands[0], encoding='utf-8', errors='ignore').read(),
                         os.path.basename(cands[0])) if cands else ('', '')
        text, fname = seen[key]
        title = (rows[job['idx']].get('paper_title') or '').replace('&amp;', '&')
        if not text:
            e = per_doi.setdefault(doi, {'src': src, 'verdict': 'no_cache',
                                         'files': [], 'rows': []})
            if job['idx'] not in e['rows']:
                e['rows'].append(job['idx'])
            continue

        doi_hit, title_hit, detail = marks(text, doi, title)
        xref_hit = False
        if not doi_hit and not title_hit and os.environ.get('CROSSREF', 'on') != 'off':
            if doi not in xrefs:
                xrefs[doi] = X.title(doi, offline=os.environ.get('OFFLINE') == '1')
            xref, how = xrefs[doi]
            if how == 'error':
                # say *why* the external check could not be made: a 429 means the
                # row is unjudged, not that its document is nameless, and only the
                # first of those is worth re-running
                # 60 characters used to cut the string in half exactly where the
                # second door's reason starts: a row blocked on 2026-10-31 read
                # `crossref failed: HTTP Error 429: Too Many Requests (resolver`,
                # which does not say whether the resolver 429'd too or returned
                # something else. The reason for a block has to be complete.
                detail = f'crossref-unavailable({xref[:200]}) | {detail}'
            else:
                xref_hit, why = crossref_mark(text, xref)
                detail = f'{why} | {detail}'
        signals = sum([doi_hit, title_hit, xref_hit])
        verdict = ('strong' if signals >= 2 else 'verified' if signals == 1
                   else 'no_identity_mark')
        e = per_doi.setdefault(doi, {'src': src, 'cache': fname, 'verdict': verdict,
                                     'doi_mark': doi_hit, 'title_mark': title_hit,
                                     'crossref_mark': xref_hit,
                                     'context': detail,
                                     'cover_page': squash(clean(text))[:200],
                                     'rows': []})
        # one bad document out of several rows is enough to block the DOI
        rank = {'no_identity_mark': 0, 'no_cache': 0, 'verified': 1, 'strong': 2}
        if rank[verdict] < rank.get(e['verdict'], 0):
            e.update({'verdict': verdict, 'doi_mark': doi_hit,
                      'title_mark': title_hit, 'crossref_mark': xref_hit,
                      'context': detail})
        e['rows'].append(job['idx'])

    counts = {}
    for e in per_doi.values():
        counts[e['verdict']] = counts.get(e['verdict'], 0) + 1
    bad = sorted(d for d, e in per_doi.items() if e['verdict'] in ('no_identity_mark', 'no_cache'))
    by_crossref = sorted(d for d, e in per_doi.items() if e.get('crossref_mark'))
    # A blocked DOI is not always a wrong DOI. Signal 2 reads the row's stored
    # `paper_title`, and `corpus_rows_with_translated_title` below counts how many
    # DOI-carrying rows hold that title with no Latin tokens at all - a Chinese
    # rendering, so the in-file title mark is unreachable for them by construction,
    # whatever the document says (434 rows carry any CJK in the title; of those,
    # the ones that also spell an English title or a Latin acronym still have a
    # usable signal, which is why the tool counts tokens, not scripts). Say which
    # of the blocked rows are in that class, or the operator reads "no identity
    # mark" as "this is not the paper" when it means "our title field is in
    # another script, and only the printed DOI or Crossref can settle it".
    blocked_rows = {int(i) for d in bad for i in per_doi[d].get('rows') or []}
    translated = sorted(i for i in blocked_rows
                        if not tokens(rows[i].get('paper_title') or ''))

    print(f'jobs {len(jobs)} | DOIs {len(per_doi)} | ' +
          ' '.join(f'{k}={v}' for k, v in sorted(counts.items())))
    print(f'rows covered {sum(len(e["rows"]) for e in per_doi.values())}')
    print(f'resting on Crossref: {len(by_crossref)} ' + ', '.join(by_crossref))
    for doi, e in sorted(per_doi.items(), key=lambda kv: (kv[1]['verdict'], kv[0])):
        print(f"  {e['verdict']:17s} {doi}  rows={e['rows']}  {e.get('context','')}")
    for doi in bad:
        e = per_doi[doi]
        print(f'  NO MARK  {doi}  cache={e.get("cache")!r}  rows={e["rows"]}')
    if bad:
        print('block these DOIs until a human reads the first page of that cache')
    if translated:
        print(f'  of the blocked rows, {len(translated)} store a paper_title with no '
              f'Latin tokens (a translation): {translated}')
        print('  for those, signal 2 cannot fire - only a printed DOI or Crossref '
              'can name the paper, so a block here is not a verdict that the '
              'document is the wrong paper')
    rep = {'jobs': JOBS, 'verdicts': counts, 'no_mark_dois': bad,
           'verified_by_crossref': by_crossref,
           'blocked_rows_with_translated_title': translated,
           'corpus_rows_with_translated_title': sum(
               1 for r in rows if r.get('paper_doi')
               and not tokens(r.get('paper_title') or '')),
           'per_doi': per_doi,
           'title_rule': '>=0.75 of the title words present in the first 800 chars, '
                         'and the longest consecutive run >= 5 words',
           'doi_rule': 'a DOI occurrence at or after the reference heading, or in a '
                       'journal-year-volume citation, is `cited-in-reference` and '
                       'is not an identity mark',
           'crossref_rule': 'signal 3, only when both in-file signals fail: the DOI\'s '
                            'Crossref title matched against the first 1200 chars of the '
                            'cache on the same fraction/run rule'}
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        print('wrote', out)
    return 1 if bad else 0



if __name__ == '__main__':
    # this module has no argparse: `--help` was parsed as "no flags", so probing the
    # interface silently re-ran the default queue and its Crossref lookups.
    if any(a in ('-h', '--help') for a in sys.argv[1:]):
        sys.stdout.write(__doc__.rstrip() + '\n')
        sys.exit(0)
    sys.exit(main())
