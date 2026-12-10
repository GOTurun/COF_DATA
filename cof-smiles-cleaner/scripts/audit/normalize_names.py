# -*- coding: utf-8 -*-
"""Rename a batch - or the whole corpus - to the one scheme in cofnames.py.

    python 工作_si_main/normalize_names.py                     # dry run: the plan
    python 工作_si_main/normalize_names.py --apply             # rename + manifest
    python 工作_si_main/normalize_names.py --dirs 工作_si_main/si_20261028 --as SI --apply
    python 工作_si_main/normalize_names.py --undo --manifest 数据文件/_renames_<stamp>.json

`--dirs` is the intake step of the pipeline: one freshly landed batch (browser
download folder, zip that was unpacked by hand), nothing else looked at. `--as`
says what that folder holds, which is the one thing a folder of bare `<doi>.pdf`
files cannot say about itself - without it the content rules below still run,
they just have less to go on. An intake run always writes its own dated
manifest; `_renames_20261028.json`, the record of the bulk rename, is never
overwritten, and --undo only reverts the manifest you name.

Rules, in order of authority:

1. the file name itself (`_SI`, `_SI1`, `_SM`, `_ESM`, `_suppl` -> SI);
2. the document's own first lines: a PDF or text cache that *opens* with
   "SUPPORTING INFORMATION" / "SUPPLEMENTARY INFORMATION" is the SI whatever
   folder it is standing in (added 20261028, after the regression found 94 DOIs
   whose `__main` cache is the SI's text - the folder said article, the file
   said otherwise, and nothing in the pipeline was listening to the file);
3. otherwise the directory it lives in (papers/ paper_text/ text_body/ hold the
   article; si/ si_text/ text_si/ SI_downloads/ hold the SI);
4. otherwise - a bare `<doi>.pdf` sitting in a mixed directory - compare bytes
   with the article copy of that DOI. Identical means it is the article again;
   different means it is the SI that was downloaded under the bare DOI, which is
   exactly the collision that made `<doi>_mu.txt` ambiguous for the matcher.

Files whose stem is not a DOI (reports, manifests, NODOI_* briefs) are left
alone and listed. Nothing is deleted: two legacy names mapping to the same
target get the next SI part number (`__SI-2`) and are listed as collisions
with a byte check, so the corpus stays loss-free and every decision is
reviewable in the manifest.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cofnames as C  # noqa: E402
import textindex as T  # noqa: E402
# the intake gate that asks a document which DOI it prints. Imported, not copied:
# two spellings of that question would drift, and the drift would show up as a
# file the renamer canonised and the checker had just refused to land.
import intake_identity as I  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.environ.get('RENAME_MANIFEST') or os.path.join(
    ROOT, '数据文件', '_renames_20261028.json')

MAIN, SI = C.MAIN, C.SI

# dir (relative to COF/) -> kind, or None when the directory mixes article and
# SI and the per-file rules have to decide
DIRS = [
    ('_repo/cof-smiles-cleaner/papers', MAIN),
    ('_repo/cof-smiles-cleaner/paper_text', MAIN),
    ('_repo/cof-smiles-cleaner/si', SI),
    ('_repo/cof-smiles-cleaner/si_text', SI),
    ('工作_si_main/pdf', None),
    ('工作_si_main/text_body', MAIN),
    ('工作_si_main/text', None),
    ('工作_si_main/text_si', SI),
    ('工作_si_main/si_20261027b/SI_downloads', SI),
    ('工作_1022_1/text', MAIN),
    ('工作_1022_1/si', SI),
]
DOI_STEM = re.compile(r'^\d{2,4}\.\d{3,5}_')
# how far into a document `gate_identity` reads to ask which DOI it prints -
# the same depth `intake_identity.py` measures a whole batch at by default
ID_PAGES = 2


def article_counterpart(stem, ext):
    """The same document in its unambiguous article location, if we hold it.

    Resolved through textindex rather than one f-string: on a checkout made
    before the rename it classifies by folder (a bare `<doi>_mu.txt` in
    text_body/ is the article), and after the rename it reads the `__main`
    token, so this planner stays re-runnable instead of only ever working once.
    """
    got = T.texts(stem, T.MAIN) if ext.lower() == '.txt' else T.pdfs(stem, T.MAIN)
    return got[0] if got else ''


MATCH_CUT = 0.30   # cofnames.overlap() cut for text caches (calibrated below)
PDF_CUT = 0.60     # same measure for a PDF's first pages against the article cache

# a document that *opens* with these words is the supporting information, and
# says so itself - no folder and no comparison needed. Found the hard way on
# 20261028: 94 DOIs whose `__main` cache turns out to be the SI, because the PDF
# sitting in papers/ begins "Supporting Information ..." and the folder rule was
# the only rule. Measured: nothing that opens this way is an article.
SI_HEAD = re.compile(r'^\s*(SUPPORTING|SUPPLEMENTARY)\s+INFORMATION\b', re.I)
# Science prints its banner below the PDF's own URL lines, so it is never at
# character 0: `www.sciencemag.org/cgi/content/full/316/5822/268/DC1` then
# "Supporting Online Material for <title>". Read past the URLs and require the
# "for <something>" tail, which a body sentence mentioning the phrase lacks.
SCI_BANNER = re.compile(r'(?:supporting\s+online\s+material|supplementary\s+'
                        r'materials?)\s+for\s+\S', re.I)
HEAD_WINDOW = 400      # how much of page 1 / of a cache the banner test may read


def header_kind(path):
    """SI when the document's own first lines say so, else None.

    Two spellings count, both at the top of the document: the anchored
    "Supporting Information" banner, and Science's "Supporting Online Material
    for <title>" / "Supplementary Materials for <title>", which sits after two
    URL lines and so needs `HEAD_WINDOW` characters rather than 120.
    """
    ext = os.path.splitext(path)[1].lower()
    head = ''
    if ext == '.txt':
        try:
            head = open(path, encoding='utf-8', errors='ignore').read(HEAD_WINDOW)
        except OSError:
            return None
    elif ext == '.pdf':
        try:
            import pymupdf
            doc = pymupdf.open(path)
            head = (doc[0].get_text() or '')[:HEAD_WINDOW]
            doc.close()
        except Exception:
            return None
    else:
        return None
    return SI if (SI_HEAD.match(head) or SCI_BANNER.search(head)) else None


def pdf_head_overlap(pdf_path, cache_path, pages=4):
    """How much of this PDF's opening pages is already in that text cache."""
    try:
        import pymupdf
    except ImportError:
        return None
    try:
        doc = pymupdf.open(pdf_path)
        text = ''.join(doc[i].get_text() for i in range(min(pages, doc.page_count)))
        doc.close()
    except Exception:
        return None
    return C.overlap_text(text, cache_path)


def decide(path, name, dir_kind, siblings):
    """-> (kind, part, tool, why), or None when the stem is not a DOI.

    `path` is the real location of the file (COF-relative, sub-folders
    included); `siblings` are the other file names living in that folder.

    A file whose name does not say what it is gets settled by content, not by
    luck, because the folders themselves cannot be trusted - this corpus holds
    both directions of the mistake: an SI downloaded as `<doi>.pdf` in a
    working folder, and twelve copies of the ARTICLE sitting in `si/`.

    * text caches: bytes are useless (a layout dump and a PyMuPDF dump of ONE
      document never match byte for byte), so the word-shingle overlap against
      the article's own cache decides. Measured spread: 0.38-0.97 for the
      article, 0.01-0.06 against anything else.
    * documents: byte identity with the article copy first, then the PDF's own
      opening pages against the article cache (0.73-0.95 for the twelve bare
      article PDFs in si/ and pdf/, 0.00-0.53 for a real SI).
    """
    p = C.parse_name(name)
    stem, ext = p['doi'], p['ext']
    # DOI_STEM asks "is this DOI-shaped"; plausible_doi asks "is this a DOI".
    # The second one is the gate: an accepted-manuscript template named
    # `10.1002_adma._please_lock_this_for_me.pdf` passes the first and, once
    # canonised, would enter the index as an identifier that resolves nowhere.
    if not DOI_STEM.match(stem) or not C.plausible_doi(stem):
        return None
    kind, part, why = p['kind'], p['part'], 'kind from name token'
    if kind is None:
        full = os.path.join(ROOT, path)
        hk = header_kind(full)
        if hk:
            # the document says what it is, in its own first lines
            return hk, part, p['tool'], ('the document opens with '
                                         '"SUPPORTING/SUPPLEMENTARY INFORMATION"')
        cp = article_counterpart(stem, ext)
        if os.path.normcase(os.path.abspath(full)) == os.path.normcase(os.path.abspath(cp)):
            cp = ''            # the "counterpart" is this very file; comparing
            #                    with itself would fake a 100% match
        art_txt = (T.texts(stem, T.MAIN) or [''])[0]
        sis = [os.path.join(os.path.dirname(full), s) for s in siblings
               if C.parse_name(s)['doi'] == stem and C.parse_name(s)['kind'] == SI]
        if ext.lower() == '.txt':
            ov = C.overlap(full, cp) if os.path.exists(cp) else None
            bo = max([C.overlap(full, s) for s in sis], default=None)
            if ov is not None and ov >= MATCH_CUT:
                kind, why = MAIN, f'text matches the article cache ({ov:.2f})'
            elif bo is not None and bo >= MATCH_CUT:
                kind, why = SI, f"text matches this DOI's SI cache ({bo:.2f})"
            elif dir_kind:
                kind, why = dir_kind, f'no cache match to argue with; directory says {dir_kind}'
            elif ov is not None:
                kind, why = MAIN, (f'weakest match is the article cache ({ov:.2f}),'
                                   ' still the article - a different document'
                                   ' would sit near 0')
            else:
                kind, why = MAIN, ('nothing to compare with (no article or SI'
                                   ' cache for this DOI) -> article')
        elif os.path.exists(cp) and C.same_bytes(full, cp):
            kind, why = MAIN, 'byte-identical to the article copy'
        elif ext == '.pdf' and os.path.exists(art_txt) and dir_kind != MAIN:
            # never run the check inside papers/ - the folder already says
            # article and 686 PDF extractions would buy nothing
            ov = pdf_head_overlap(full, art_txt)
            if ov is not None and ov >= PDF_CUT:
                kind, why = MAIN, f'its own text is in the article cache ({ov:.2f})'
            elif ov is not None:
                kind, why = (dir_kind or SI), (f'first pages overlap the article cache'
                                               f' only {ov:.2f}' +
                                               (f'; directory says {dir_kind}' if dir_kind
                                                else ' -> SI'))
            elif dir_kind:
                kind, why = dir_kind, f'unreadable PDF; directory says {dir_kind}'
            else:
                kind, why = SI, 'unreadable PDF next to an article copy -> SI'
        elif dir_kind:
            kind, why = dir_kind, f'no kind token -> directory says {dir_kind}'
        elif os.path.exists(cp):
            kind, why = SI, 'differs from the article copy'
        else:
            kind, why = MAIN, ('no article copy to compare with; bare name in a mixed'
                               ' folder defaults to the article')
    tool = p['tool']
    if ext.lower() == '.txt' and not tool:
        tool = 'layout'
        why += ' + layout text dump'
    return kind, part, tool, why


def unique(stem, kind, part, tool, ext, claimed, path):
    """A target name that no other file in the same folder already claims.

    A clash means two legacy names describe the same document (the usual case:
    `<doi>.txt` and `<doi>_SI.txt` are two dumps of one SI). The second copy
    keeps a part number rather than a junk suffix, so every name in the corpus
    still parses: `<doi>__SI-2__layout.txt`.
    """
    base = C.build(stem, kind, part=part, tool=tool, ext=ext)
    if base not in claimed:
        claimed[base] = path
        return base, False
    n = 2 if not part else int(part) + 1
    while True:
        cand = C.build(stem, kind, part=str(n), tool=tool, ext=ext)
        if cand not in claimed:
            claimed[cand] = path
            return cand, True
        n += 1


def gate_identity(plan):
    """Drop from an intake plan any file whose own pages contradict its new name.

    Intake mode only. The corpus is already named, and re-opening 3111 documents
    to confirm what the index already asserts would cost minutes for no new fact;
    a fresh batch is where a wrong identifier has no record anywhere else yet, and
    where the rename is the act that creates one.

    `name-wrong` is the only disqualifying verdict. `unproven` - no DOI in the
    first pages - is not: an ACS stamp can sit on page three, and a check that
    blocked on absence of evidence would freeze honest files while the same check
    in `intake_identity.py` still reports them for a human to look at. A
    contradiction, though, stops the batch: `10.1016_s1872.pdf` is a stem that is
    perfectly DOI-shaped and whose first page prints the full
    `10.1016/S1872-2067(22)64205-0`, so renaming it as it stands would file a
    body under an identifier that resolves nowhere.
    """
    keep, contested = [], []
    for job in plan:
        verdict, doi, printed, why = I.inspect(os.path.join(ROOT, job['old']), ID_PAGES)
        if verdict == 'name-wrong':
            contested.append({'old': job['old'], 'would_be': job['new_name'],
                              'name_doi': doi, 'printed': printed, 'why': why})
            continue
        keep.append(job)
    return keep, contested


def build_plan(dirs=None):
    """Plan the rename for `dirs` (default: the whole corpus table).

    `dirs` is a list of (COF-relative folder, kind for names that do not say),
    the same shape as DIRS; --dirs uses it to take one freshly landed batch
    without touching anything else.
    """
    plan, skipped, collisions = [], [], []
    for rel, dir_kind in (dirs if dirs is not None else DIRS):
        d = os.path.join(ROOT, rel)
        if not os.path.isdir(d):
            continue
        folders = [d] + [os.path.join(d, x) for x in sorted(os.listdir(d))
                         if os.path.isdir(os.path.join(d, x))]
        for folder in folders:
            sub = os.path.relpath(folder, d).replace('\\', '/')
            sub = '' if sub == '.' else sub
            names = [f for f in sorted(os.listdir(folder))
                     if os.path.isfile(os.path.join(folder, f))]
            claimed = {f: '/'.join(x for x in (rel, sub, f) if x) for f in names}
            for f in names:
                path = '/'.join(x for x in (rel, sub, f) if x)
                got = decide(path, f, dir_kind, names)
                if not got:
                    skipped.append(path)
                    continue
                kind, part, tool, why = got
                p = C.parse_name(f)
                if p['canonical']:
                    continue
                new, dup = unique(p['doi'], kind, part, tool, p['ext'], claimed, path)
                if dup:
                    # say whether the folder held two copies of one document or
                    # genuinely two SI parts - the reader of the manifest should
                    # not have to guess which `__SI-2` is which
                    first = claimed.get(C.build(p['doi'], kind, part=part,
                                                tool=tool, ext=p['ext']))
                    same = bool(first and C.same_bytes(os.path.join(ROOT, first),
                                                       os.path.join(ROOT, path)))
                    collisions.append({'old': path, 'new': new, 'why': why,
                                       'first_claim': first,
                                       'byte_identical_to_first_claim': same})
                plan.append({'old': path, 'new_name': new, 'why': why})
    contested = []
    if dirs is not None:
        plan, contested = gate_identity(plan)
    return plan, skipped, collisions, contested


def apply_renames(plan):
    moved = []
    for job in plan:
        src = os.path.join(ROOT, job['old'])
        dst = os.path.join(os.path.dirname(src), job['new_name'])
        if not os.path.exists(src) or os.path.exists(dst):
            continue
        os.rename(src, dst)
        moved.append({'old': job['old'],
                      'new': os.path.relpath(dst, ROOT).replace('\\', '/'),
                      'why': job['why']})
    return moved


def undo(manifest):
    """Rename everything back, exactly as one manifest recorded it.

    The manifest is required. `--undo` without it used to fall back to the bulk
    `_renames_20261028.json`, which means one missed argument reverted 4012 files
    across the repo and every working folder - tested on 20261028 and it works
    exactly as well as it is dangerous. A revert is a deliberate act on a
    deliberate record, so the record has to be named.
    """
    if not manifest:
        have = [os.path.basename(p) for p in sorted(
            glob.glob(os.path.join(ROOT, '数据文件', '_renames_*.json')))]
        sys.exit('--undo needs --manifest PATH (which run do you mean to revert?); '
                 f'available: {have}')
    path = manifest if os.path.isabs(manifest) else os.path.join(ROOT, manifest)
    if not os.path.exists(path):
        sys.exit(f'no manifest at {path}')
    m = json.load(open(path, encoding='utf-8'))
    n = 0
    for e in reversed(m['moved']):
        src, dst = os.path.join(ROOT, e['new']), os.path.join(ROOT, e['old'])
        if os.path.exists(src) and not os.path.exists(dst):
            os.rename(src, dst)
            n += 1
    print(f'reverted {n} of {len(m["moved"])} renames; manifest kept at {path}')
    if n:
        print('the corpus is back under its legacy names: re-run '
              'normalize_names.py --apply to go forward, and expect it to write a '
              'new dated manifest (the shipped one is never overwritten)')


def validate(plan):
    """Assert the plan is machine-safe before anything is renamed."""
    bad, dupes, multi_main = [], [], []
    seen = {}
    per_folder_main = {}
    for job in plan:
        folder = os.path.dirname(job['old'])
        target = os.path.join(folder, job['new_name'])
        p = C.parse_name(job['new_name'])
        if not p['canonical'] or not p['kind']:
            bad.append(job['new_name'])
        if target in seen:
            dupes.append(target)
        seen[target] = job['old']
        if p['kind'] == MAIN and not p['tool']:
            # only the documents themselves must be one-per-folder; two caches
            # of one article (layout + mu) are exactly what the tool tokens are for
            key = (folder, p['doi'], p['ext'])
            per_folder_main[key] = per_folder_main.get(key, 0) + 1
            if per_folder_main[key] > 1:
                multi_main.append(key)
    print(f'validate: {len(plan)} targets | unparseable {len(bad)} | '
          f'duplicate targets {len(dupes)} | folders with 2+ __main {len(multi_main)}')
    for b in bad[:10]:
        print('   unparseable:', b)
    for t in dupes[:10]:
        print('   duplicate target:', t, '<-', seen[t])
    for f, d, e in multi_main[:10]:
        print('   two mains:', f, d, e)
    return not (bad or dupes or multi_main)


def manifest_path(intake=False, given=None):
    """Where this run's manifest goes - a run never overwrites an earlier one.

    `_renames_20261028.json` is the record of the bulk rename and part of the
    shipped evidence, so if the default target already exists the plan is
    written under a dated name instead of on top of it.
    """
    if given:
        return given if os.path.isabs(given) else os.path.join(ROOT, given)
    if os.environ.get('RENAME_MANIFEST'):
        return os.environ['RENAME_MANIFEST']
    if not intake and not os.path.exists(MANIFEST):
        return MANIFEST
    stamp = time.strftime('%Y%m%d_%H%M%S')
    return os.path.join(ROOT, '数据文件',
                        f'_renames_{stamp}{"_intake" if intake else "_bulk"}.json')


def main():
    ap = argparse.ArgumentParser(
        description='rename a batch (or the whole corpus) to the __main/__SI scheme')
    ap.add_argument('--dirs', default='',
                    help='comma-separated COF-relative folders: intake mode, this '
                         'freshly landed batch only, nothing else is touched')
    ap.add_argument('--as', dest='as_kind', choices=[MAIN, SI], default=None,
                    help='what those folders hold, for a name that does not say '
                         '(a bare <doi>.pdf in a download folder)')
    ap.add_argument('--apply', action='store_true', help='rename, then write the manifest')
    ap.add_argument('--undo', action='store_true', help='revert one manifest')
    ap.add_argument('--manifest', default='', help='manifest to write, or to revert')
    a = ap.parse_args()
    if a.undo:
        undo(a.manifest)
        return
    dirs = None
    if a.dirs:
        dirs = []
        for d in a.dirs.split(','):
            rel = (d or '').strip().replace('\\', '/').rstrip('/')
            if not rel:
                continue
            if not os.path.isdir(os.path.join(ROOT, rel)):
                sys.exit(f'no such folder (COF-relative): {rel}')
            dirs.append((rel, a.as_kind))
        if not dirs:
            sys.exit('--dirs given but empty')
    plan, skipped, collisions, contested = build_plan(dirs)
    kinds = collections.Counter(C.parse_name(j['new_name'])['kind'] for j in plan)
    tools = collections.Counter(str(C.parse_name(j['new_name'])['tool']) for j in plan)
    why = collections.Counter(re.sub(r'\s*\([\d.]+\)$', '',
                                     j['why'].split(' +')[0]) for j in plan)
    scope = ', '.join(r for r, _k in dirs) if dirs else 'the whole corpus'
    print(f'scope: {scope}')
    print(f'{len(plan)} files to rename | kinds {dict(kinds)} | tools {dict(tools)}')
    print('decided by:', dict(why))
    dup_bytes = sum(1 for c in collisions if c['byte_identical_to_first_claim'])
    print(f'collisions (second copy takes the next SI part number): {len(collisions)}'
          f' | byte-identical to the first claim: {dup_bytes}')
    for c in collisions[:15]:
        print('   ', c['old'], '->', c['new'],
              '(same bytes)' if c['byte_identical_to_first_claim'] else '')
    print(f'left alone, not DOI-addressable: {len(skipped)}')
    if contested:
        print(f'held back, the document prints a different DOI: {len(contested)}')
        for c in contested:
            print('   ', c['old'], 'would be', c['would_be'])
            print('        name says %s | pages say %s'
                  % (c['name_doi'], ', '.join(c['printed']) or 'nothing'))
    # the two kinds of "left alone" need opposite follow-up: a name that never
    # tried to be a DOI is fine where it is, a name that tried and failed is a
    # paper waiting for its identifier, so show those first.
    junk = [s for s in skipped
            if DOI_STEM.match(C.parse_name(os.path.basename(s))['doi'])]
    if junk:
        print('   %d of them are DOI-shaped but not a DOI (an unfilled publisher '
              'template, or a sentence): resolve it from the title before renaming'
              % len(junk))
    for s in (junk or skipped)[:20]:
        print('   keep:', s)
    ok = validate(plan)
    if not a.apply:
        print('\nsample:')
        for j in plan[:30]:
            print(f"   {j['old']:56} -> {j['new_name']}")
        print('(dry run - nothing renamed)')
        return
    if not ok:
        print('PLAN REJECTED - fix the targets above before renaming anything')
        sys.exit(1)
    moved = apply_renames(plan)
    out = manifest_path(intake=dirs is not None, given=a.manifest)
    json.dump({'scheme': '<doi>__main|__SI[-n][__mu|layout|docx].<ext>',
               'at': time.strftime('%Y-%m-%d %H:%M:%S'),
               'scope': [{'dir': r, 'dir_kind': k} for r, k in dirs] if dirs
                        else 'whole corpus',
               'as': a.as_kind,
               'renamed': len(moved), 'moved': moved,
               'kept_as_is': skipped, 'collisions': collisions,
               'held_back_identity': contested},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'renamed {len(moved)} files; manifest -> {out}')
    if dirs is not None:
        print(f'next: python 工作_si_main/extract_new.py'
              f'  (SRC_DIRS={a.dirs.replace(",", ":")} --write)')


if __name__ == '__main__':
    main()
