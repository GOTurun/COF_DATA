#!/usr/bin/env python3
"""Move a cache from the DOI in its file name to the DOI the document proves.

File names are not evidence. Two batches ago the name was the only DOI a cache
had, so `si_probe.py` and `build_si_jobs.py` inherited it; on 2026-10-29 that
chain surfaced `10.1038_s41467-020-15918-1__SI__layout.txt`, whose own cover page
reads "Supporting Information for Crystalline and Stable Benzofuran-Linked Covalent
Organic Frameworks from Irreversible Cascade Reactions - Yan Su, Yuejuan Wan, Hong
Xu, Ken-ichi Otake, Xiaohui Tang, Liangbin Huang, Susumu Kitagawa, and Cheng Gu".
Crossref gives that title and exactly that author list to 10.1021/jacs.0c05970, and
10.1038/s41467-020-15918-1 to a different paper by a different group. The Nat.
Commun. DOI appears inside the file once, as the last element of a numbered
reference - which is why verify_job_doi_identity.py, after the 2026-10-29
hardening, calls it `cited-in-reference` and blocks it.

Leaving the name alone is the worse option: the corpus would keep claiming that
this DOI's SI is on hand, and the harvest queue would never re-request the real one.

The rule this script enforces, so a re-attribution can never be a guess:

  1. Crossref is asked for BOTH DOIs. `--to` must match the document's own head
     (title token fraction >= 0.75 and longest consecutive run >= 5, the same
     rule gate 2 uses); `--from` must NOT match it.
  2. Every file found under the old stem (text dumps, PDF, docx - all kinds) is
     renamed through `cofnames.build()` and re-checked with
     `cofnames.assert_canonical()`, and the moves go into a dated manifest that
     `--undo --manifest <that file>` reads back.
  3. The database is read but never written: the rows that cite the old DOI are
     listed so a human can decide about them separately (standing rule - a
     written DOI is only withdrawn by a person). A target name that already
     exists is reported as "one document, two names" and skipped, never
     overwritten.

  python 工作_si_main/fix_cache_doi.py --from 10.1038/s41467-020-15918-1 \
      --to 10.1021/jacs.0c05970 [--apply] [--out 数据文件/_reattribute.json]
  python 工作_si_main/fix_cache_doi.py --undo --manifest 数据文件/_reattribute.json
"""
import argparse
import datetime
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
from audit_body_candidates import clean  # noqa: E402
import cofnames as C  # noqa: E402
import textindex as T  # noqa: E402
from verify_job_doi_identity import squash, title_run, tokens  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
DATA = os.path.join(ROOT, '数据文件')
CROSSREF_CACHE = os.path.join(DATA, '_crossref_titles.json')
TEXT_EXT = ('.txt',)          # everything textindex can read a title out of
TODAY = datetime.datetime.now().strftime('%Y%m%d')


def crossref_title(doi):
    """Crossref's title for a DOI, from a dated local cache when we have one.

    Cached so the same re-attribution can be re-checked offline later, and so the
    reviewer can see the exact string the decision was taken against.
    """
    cache = {}
    if os.path.exists(CROSSREF_CACHE):
        try:
            cache = json.load(open(CROSSREF_CACHE, encoding='utf-8'))
        except (OSError, ValueError):
            cache = {}
    if doi in cache:
        return cache[doi], 'cached'
    url = 'https://api.crossref.org/works/' + urllib.parse.quote(doi, safe='')
    title = ''
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            title = (json.load(r).get('message', {}).get('title') or [''])[0]
    except Exception as e:                                    # noqa: BLE001
        return f'!crossref failed: {e}', 'error'
    cache[doi] = title
    os.makedirs(DATA, exist_ok=True)
    with open(CROSSREF_CACHE, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=1, sort_keys=True)
    return title, 'fetched'


def match_against(head_text, title):
    """(fraction, longest run) of `title`'s words found in a document's own head."""
    return title_run(tokens(title), tokens(head_text))[:2]


def main():
    ap = argparse.ArgumentParser()
    # not required= : `--undo --manifest f.json` needs neither DOI, and making
    # them required meant the revert could not even be typed (2026-10-29)
    ap.add_argument('--from', dest='old', default='')
    ap.add_argument('--to', dest='new', default='')
    ap.add_argument('--head-chars', type=int, default=1200,
                    help='how far into the document a title may be found (default 1200)')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    ap.add_argument('--out', default=os.path.join(DATA, f'_reattribute_{TODAY}.json'))
    a = ap.parse_args()

    if not a.undo and not (a.old and a.new):
        sys.exit('needs --from <doi> --to <doi>, or --undo --manifest <that file>')
    if a.undo and a.old and a.new and a.old != a.new:
        sys.exit('--undo takes a manifest, not a direction; the manifest says which')

    if a.undo:
        if not a.manifest:
            sys.exit('--undo needs --manifest')
        plan = json.load(open(a.manifest, encoding='utf-8'))
        moved = failed = 0
        for m in plan['moves']:
            src = os.path.join(ROOT, m['new'])
            dst = os.path.join(ROOT, m['old'])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                os.replace(src, dst)
                moved += 1
            except OSError as e:
                failed += 1
                print(f'  UNDO FAILED {m["new"]}: {e}')
        print(f'undid {moved} of {len(plan["moves"])} moves, failed {failed}')
        return 0 if not failed else 1

    T.build(force=True)
    rows = json.load(open(DB, encoding='utf-8'))
    old_stem, new_stem = C.doi_stem(a.old), C.doi_stem(a.new)

    # every file under the old stem, whichever kind or tool made it
    found = []
    for kind in (C.MAIN, C.SI):
        for e in T.entries(a.old, kind):
            p = e[-1]
            if p not in [f for f, _ in found]:
                found.append((p, kind))
    if not found:
        sys.exit(f'no cache found for {a.old}')

    texts = [(p, k) for p, k in found if os.path.splitext(p)[1] in TEXT_EXT]
    if not texts:
        sys.exit(f'{a.old}: no text dump to read the title from - a PDF-only '
                 're-attribution needs a human to read the cover page')
    body = squash(clean(open(texts[0][0], encoding='utf-8', errors='ignore').read()))
    head = body[:a.head_chars]

    t_new, s_new = crossref_title(a.new)
    t_old, s_old = crossref_title(a.old)
    if s_new == 'error' or s_old == 'error':
        print('CROSSREF UNAVAILABLE - a re-judgement needs external corroboration, '
              'so nothing is renamed:')
        print('  ', t_new if s_new == 'error' else '', t_old if s_old == 'error' else '')
        return 2
    f_new, r_new = match_against(head, t_new)
    f_old, r_old = match_against(head, t_old)
    print(f'document head   : {head[:170]}')
    print(f'--to   {a.new}: {t_new!r}  match frac={f_new:.2f} run={r_new}  ({s_new})')
    print(f'--from {a.old}: {t_old!r}  match frac={f_old:.2f} run={r_old}  ({s_old})')
    ok = (f_new >= 0.75 and r_new >= 5) and not (f_old >= 0.75 and r_old >= 5)
    if not ok:
        print('REFUSED: the document does not name the DOI it is being moved to, '
              'or it still names the one it is leaving.')
        return 2

    cited_old = [i for i, r in enumerate(rows) if r.get('paper_doi') == a.old]
    cited_new = [i for i, r in enumerate(rows) if r.get('paper_doi') == a.new]
    print(f'database        : {len(cited_old)} rows cite --from {cited_old[:8]}, '
          f'{len(cited_new)} rows cite --to {cited_new[:8]}')

    taken = {}
    moves = []
    skipped = []
    for p, kind in found:
        ext = os.path.splitext(p)[1].lstrip('.')
        part = C.parse_name(os.path.basename(p)).get('part') or 1
        tool = C.parse_name(os.path.basename(p)).get('tool')
        new_name = C.build(a.new, kind, part=str(part) if int(part) > 1 else None,
                           tool=tool, ext=ext)
        target = os.path.join(os.path.dirname(p), new_name)
        rel_old, rel_new = os.path.relpath(p, ROOT), os.path.relpath(target, ROOT)
        try:
            C.assert_canonical(new_name)
        except C.BadName as e:
            print(f'  SKIP (bad name) {rel_old}: {e}')
            continue
        if os.path.exists(target) and os.path.normcase(target) != os.path.normcase(p):
            same = C.same_bytes(p, target) if ext == '.pdf' else C.overlap(p, target) >= .90
            print(f'  TARGET EXISTS   {rel_new}  {"same document" if same else "DIFFERENT"}')
            # never overwrite. Two names for one document is a real finding, but
            # deleting a cache is not this script's mandate - it leaves the file
            # where it is and the reviewer decides.
            skipped.append({'old': rel_old.replace(os.sep, '/'),
                            'new': rel_new.replace(os.sep, '/'), 'kind': kind,
                            'why': 'the target already holds ' +
                                   ('this same document' if same else 'a different document')})
            continue
        moves.append({'old': rel_old.replace(os.sep, '/'),
                      'new': rel_new.replace(os.sep, '/'), 'kind': kind})
        taken[ext] = taken.get(ext, 0) + 1

    print(f'\nplan: {len(moves)} move(s), skipped {len(skipped)}')
    for m in moves:
        print(f"  {m['kind']:4s} {m['old']}  ->  {m['new']}")

    rep = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
           'direction': 'reattribute',
           'from': a.old, 'to': a.new,
           'crossref': {a.old: t_old, a.new: t_new},
           'title_match': {'to': [round(f_new, 3), r_new], 'from': [round(f_old, 3), r_old]},
           'rows_citing_from': cited_old, 'rows_citing_to': cited_new,
           'moves': moves, 'skipped': skipped, 'applied': False}
    if a.apply:
        failed = []
        for m in moves:
            src, dst = os.path.join(ROOT, m['old']), os.path.join(ROOT, m['new'])
            try:
                os.replace(src, dst)
            except OSError as e:
                failed.append({'move': m, 'error': str(e)})
        rep['moves'] = [m for m in moves if m not in [f['move'] for f in failed]]
        rep['failed'] = failed
        rep['applied'] = not failed
        rep['manifest_of'] = a.out
        print(f'renamed {len(rep["moves"])} failed {len(failed)}')
    else:
        print('(dry run - nothing renamed; add --apply)')
    os.makedirs(DATA, exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print('wrote', os.path.relpath(a.out, ROOT).replace(os.sep, '/'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
