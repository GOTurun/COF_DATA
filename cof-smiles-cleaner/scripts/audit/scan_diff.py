# -*- coding: utf-8 -*-
"""Measure what a newly landed batch did to the reverse scan.

A download is allowed to produce nothing, and the only way to know is to
re-scan and compare. On 2026-09-29 the Nature SI that twenty rows' citations
pointed at landed, and this comparison is what proved the honest answer: the
corpus grew by six documents and **zero** row records changed. Reporting that
as "no gain" needs the before/after diff, not a guess, so it is a tool.

Compares two `scan_nodoi_corpus.py` reports: every top-level counter, then the
per-row detail keyed by `idx` (the stored timestamp is ignored - it differs
between any two runs and means nothing).

Usage:
  python 工作_si_main/scan_diff.py \
      --before 数据文件/_nodoi_scan_20261029b.json \
      --after  数据文件/_nodoi_scan_20261029c.json \
      [--out 数据文件/_nodoi_scan_diff_20261029.txt] [--show 8]
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def record_of(d):
    """The part of a detail row that means something.

    `at` is the run timestamp; two runs of the same corpus differ in it alone.
    """
    return json.dumps({k: v for k, v in d.items() if k != 'at'}, sort_keys=True,
                      ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--before', required=True)
    ap.add_argument('--after', required=True)
    ap.add_argument('--out', default='')
    ap.add_argument('--show', type=int, default=8, help='how many changed rows to print')
    args = ap.parse_args()

    a = json.load(open(args.before, encoding='utf-8'))
    b = json.load(open(args.after, encoding='utf-8'))
    lines = ['scan diff (before -> after)',
             '  before ' + os.path.basename(args.before),
             '  after  ' + os.path.basename(args.after)]

    counters = []
    for k in sorted(set(a) | set(b)):
        if k in ('detail', 'at', 'db', 'rule'):
            continue
        if a.get(k) != b.get(k):
            counters.append((k, a.get(k), b.get(k)))
    lines.append('  counters that moved: ' + str(len(counters)))
    for k, x, y in counters:
        lines.append(f'    {k}: {x} -> {y}')

    da = {d['idx']: d for d in a.get('detail', [])}
    db = {d['idx']: d for d in b.get('detail', [])}
    added = sorted(set(db) - set(da))
    gone = sorted(set(da) - set(db))
    moved = [i for i in sorted(set(da) & set(db)) if record_of(da[i]) != record_of(db[i])]
    lines.append(f'  detail rows: before={len(da)} after={len(db)}')
    lines.append(f'  rows appearing in the new report: {len(added)} {added[:args.show]}')
    lines.append(f'  rows dropping out of it: {len(gone)} {gone[:args.show]}')
    lines.append(f'  rows whose record changed: {len(moved)}')
    for i in moved[:args.show]:
        lines.append(f'    [{i}] {db[i].get("cof_name")}')
        lines.append('      before ' + record_of(da[i])[:300])
        lines.append('      after  ' + record_of(db[i])[:300])
    # a row that was absent before and only appears now is the gain a fetch is
    # supposed to buy; the new documents themselves show up as mention/made stems
    new_stems = sorted({s for i in moved for s in
                        (list(x.get('stem', '') for x in (db[i].get('made_in') or [])) +
                         list(x.get('stem', '') for x in (db[i].get('mentioned_in') or [])))} -
                       {s for i in moved for s in
                        (list(x.get('stem', '') for x in (da[i].get('made_in') or [])) +
                         list(x.get('stem', '') for x in (da[i].get('mentioned_in') or [])))})
    lines.append(f'  documents that only the new report cites: {len(new_stems)} {new_stems[:args.show]}')
    lines.append('  verdict_gain: ' + ('yes' if (added or moved or new_stems) else
                                       'no - the batch changed no row record'))

    text = '\n'.join(lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', args.out)
    sys.exit(0)


if __name__ == '__main__':
    main()
