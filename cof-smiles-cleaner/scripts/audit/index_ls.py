# -*- coding: utf-8 -*-
"""What does the index actually hold for this DOI?

Two questions that come up every time a batch lands - is there a document, and
is there a text cache for it - used to be answered by an ad-hoc snippet that
guessed at paths. This is the same lookup, through `textindex` only, with the
size and folder of every hit printed so an empty or missing cache is visible
rather than assumed.

It is also how a reviewer confirms the intake rule: a document with no cache has
nothing to score, and a cache whose file is 0 bytes is a scanned-image volume,
not evidence.

Usage:
  python 工作_si_main/index_ls.py --doi 10.1038/s41467-024-48862-5
  python 工作_si_main/index_ls.py --stem 10.1038_s41467-024-48862-5 [--folder 工作_si_main/pdf]
  python 工作_si_main/index_ls.py --since 2026-10-31 --emit 数据文件/_fresh_si.txt
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import textindex as T                                    # noqa: E402
import cofnames as C                                     # noqa: E402


def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, '/')


def since(a):
    """Which text caches landed on or after a date - the batch a round must score.

    After a browser leg the question is always the same - *what is new, so that
    `si_probe` can be pointed only at it* - and on 2026-10-31 the ad-hoc answer was
    built from full paths and `split('__')[0]`, so the stems it handed to
    `SI_DOIS` carried the folder in front of them and the probe reported 0 rows for
    a shelf that held 75 fresh caches. Asking the index instead means the stems are
    the ones the naming contract uses, and a cache the index cannot name is missing
    from the list, which is the honest answer rather than a wrong one.
    """
    import datetime
    import time
    day = datetime.datetime.strptime(a.since, '%Y-%m-%d').timetuple()[:3]
    want = {'SI': T.SI, 'main': T.MAIN, 'both': None}[a.since_kind]
    groups = {}
    for stem, kind, fp in T.all_paths(want):
        if not fp.lower().endswith('.txt'):
            continue
        if time.localtime(os.path.getmtime(fp))[:3] < day:
            continue
        groups.setdefault((stem, kind), []).append(fp)
    print('caches written on or after %s (kind=%s): %d document(s)'
          % (a.since, a.since_kind, len(groups)))
    for (stem, kind), fps in sorted(groups.items()):
        print('  %-42s %-4s %d cache(s)  %s'
              % (stem, kind, len(fps),
                 ', '.join(os.path.basename(p).split('__', 1)[-1] for p in fps)))
    sis = sorted({stem.replace('_', '/', 1).lower() for (stem, kind) in groups
                  if kind == T.SI})
    mains = sorted({stem.replace('_', '/', 1).lower() for (stem, kind) in groups
                    if kind == T.MAIN})
    print('  verdict_fresh_si_dois: %s' % (len(sis)))
    print('  verdict_fresh_main_dois: %s' % (len(mains)))
    if a.json:
        json.dump({'since': a.since, 'kind': a.since_kind,
                   'documents': [{'stem': s, 'kind': k,
                                  'caches': [rel(p) for p in v]}
                                 for (s, k), v in sorted(groups.items())],
                   'si_dois': sis, 'main_dois': mains},
                  open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('  wrote', a.json)
    if a.emit:
        with open(a.emit, 'w', encoding='utf-8') as f:
            f.write(','.join(sis if a.since_kind != 'main' else mains))
        print('  wrote doi list %s (%d)' % (a.emit, len(sis if a.since_kind != 'main'
                                                            else mains)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doi', action='append', default=[], help='a DOI or a __-stem, repeatable')
    ap.add_argument('--stem', action='append', default=[])
    ap.add_argument('--summary', action='store_true', help='just the corpus totals')
    ap.add_argument('--since', default='', metavar='YYYY-MM-DD',
                    help='list every text cache written on or after this date, by '
                         'DOI and kind, and print the DOI list for SI_DOIS')
    ap.add_argument('--since-kind', default='SI', choices=['SI', 'main', 'both'])
    ap.add_argument('--emit', default='', help='with --since: write the DOI list, '
                                               'comma-separated, for SI_DOIS=...')
    ap.add_argument('--json', default='', help='write the answer as JSON here')
    args = ap.parse_args()

    T.build(force=True)
    if args.since:
        return since(args)
    out = {'corpus': T.summary()}
    if args.summary:
        print(json.dumps(out['corpus'], ensure_ascii=False, indent=1))
        return

    wanted = list(args.doi) + list(args.stem)
    if not wanted:
        raise SystemExit('give --doi/--stem at least once, or --summary')

    rep = []
    for w in wanted:
        stem = C.doi_stem(w) if '/' in w else w
        row = {'query': w, 'stem': stem, 'kinds': {}}
        for kind in (T.MAIN, T.SI):
            caches, docs = [], []
            for p in T.texts(stem, kind):
                st = os.path.getsize(p)
                caches.append({'file': os.path.basename(p), 'path': rel(p),
                               'bytes': st, 'empty': st == 0,
                               'part': C.parse_name(os.path.basename(p)).get('part')})
            for p in T.documents(stem, kind):
                docs.append({'file': os.path.basename(p), 'path': rel(p),
                             'bytes': os.path.getsize(p),
                             'part': C.parse_name(os.path.basename(p)).get('part')})
            row['kinds'][kind] = {'caches': caches, 'documents': docs}
            # parts are per (kind, part): a two-part SI that only produced one
            # cache is a real gap, and counting files alone hides it
            seen = {c.get('part') for c in caches}
            missing = sorted({d.get('part') for d in docs} - seen, key=lambda x: (x is None, x))
            print(f'{stem} [{kind}] caches={len(caches)} documents={len(docs)} '
                  f'documents without a cache of the same part={len(missing)}')
            for c in caches:
                print(f'   {"!! 0-byte, delete it" if c["empty"] else "  "} '
                      f'{c["bytes"]:>9} {c["path"]}')
            for d in docs:
                flag = '  <- no cache for this part' if d.get('part') in missing else ''
                if flag:
                    print(f'      {d["bytes"]:>9} {d["path"]}{flag}')
            if not caches and docs:
                print('      documents without a cache: run extract_new.py --write')
            if caches and not docs:
                print('      caches whose document is not in a registered folder')
        rep.append(row)
    out['dois'] = rep
    if args.json:
        json.dump(out, open(args.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('wrote', args.json)


if __name__ == '__main__':
    main()
