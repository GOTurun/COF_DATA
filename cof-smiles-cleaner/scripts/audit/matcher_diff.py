# -*- coding: utf-8 -*-
"""What did changing the evidence matcher do to the rows it had already scored?

A matcher fix is a change of judgement applied retroactively to every row in the
population, so it cannot be merged on the strength of the one row that motivated
it. On 2026-10-30 three defects were found while filling in two rows of
10.1021/acsami.0c04957: `VERB` had no noun form, so the standard SI shape
"Synthesis of X. <amounts>" could never match; the header pass anchored against
the header but sliced the window from the name, so one row took a neighbouring
material's recipe; and `focused_start` only knew the full stop as a boundary, so
ACS's guest-download stamp became the first words of the evidence. Each fix moves
verdicts across all 403 quote-less rows, in both directions.

This compares two `noquote_evidence.py` reports by row index and separates the
two things that can make a verdict move:

  * the matcher changed - same caches were tried, the answer differs;
  * the corpus changed  - `n_caches_tried` or `text_file` differs, so a different
    document was read. A download landing between the two runs is not a matcher
    result and must not be counted as one.

Nothing here writes to the database and neither input is modified.

Usage:
  python 工作_si_main/matcher_diff.py \
      --before 数据文件/_noquote_candidates_20261029.json \
      --after  数据文件/_noquote_candidates_20261030.json \
      [--out 数据文件/_matcher_diff_<date>.txt] [--show 12]
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

# the same ladder noquote_evidence.py uses to pick a winner; kept here so "did it
# get better or worse" is one rule in the repo and not a second one invented here
RANK = {'auto': 5, 'review': 4, 'fix': 3, 'conflict': 2, 'defer': 1, 'none': 0,
        'no text': -1}
STATUSES = ('auto', 'review', 'fix', 'conflict', 'defer', 'none', 'no text')


def rows_of(path):
    d = json.load(open(path, encoding='utf-8'))
    body = d['rows'] if isinstance(d, dict) and 'rows' in d else d
    return {str(k): v for k, v in body.items()}, d


def cache_set(v):
    """Which documents this row was scored against, as a comparable value.

    Names, not counts and not paths. `n_caches_tried` counts what `textindex`
    handed over, and that number moves when a working folder is cleaned up or a
    reparse point is added - neither of which changes the evidence. A basename is
    the identity of a cache (`<doi>__main|__SI[-n]__<tool>.txt`), so the same
    document reached through two folders is one entry here and a genuinely new
    extraction is a new one.
    """
    return tuple(sorted({(x.get('src'), x.get('text_file'))
                         for x in v.get('attempts') or []}))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--before', required=True)
    ap.add_argument('--after', required=True)
    ap.add_argument('--show', type=int, default=12)
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    before, bmeta = rows_of(a.before)
    after, ameta = rows_of(a.after)
    both = sorted(set(before) & set(after), key=int)
    only_b = sorted(set(before) - set(after), key=int)
    only_a = sorted(set(after) - set(before), key=int)

    trans = Counter()
    up, down, same = [], [], []
    quote_changed, corpus_changed, matcher_only = [], [], []
    for i in both:
        b, x = before[i], after[i]
        sb, sx = b.get('status', 'none'), x.get('status', 'none')
        trans[(sb, sx)] += 1
        rb, rx = RANK.get(sb, 0), RANK.get(sx, 0)
        if rx > rb:
            up.append(i)
        elif rx < rb:
            down.append(i)
        else:
            same.append(i)
        if (b.get('quote') or '') != (x.get('quote') or ''):
            quote_changed.append(i)
        if cache_set(b) != cache_set(x):
            corpus_changed.append(i)
        elif (b.get('quote') or '') != (x.get('quote') or '') or sb != sx:
            matcher_only.append(i)

    lines = ['matcher diff: did the judgement change, and was it the matcher or the corpus?',
             f'  before : {os.path.basename(a.before)}  rows {len(before)}'
             + (f"  statuses {bmeta.get('status_counts')}" if bmeta.get('status_counts') else ''),
             f'  after  : {os.path.basename(a.after)}  rows {len(after)}'
             + (f"  statuses {ameta.get('status_counts')}" if ameta.get('status_counts') else ''),
             f'  rows in both      : {len(both)}',
             f'  only in before    : {len(only_b)}',
             f'  only in after     : {len(only_a)}',
             f'  verdict improved  : {len(up)}',
             f'  verdict worsened  : {len(down)}',
             f'  verdict unchanged : {len(same)}',
             f'  quote text changed: {len(quote_changed)}',
             f'  cache set changed : {len(corpus_changed)} (corpus drift, not matcher)',
             f'  matcher-only moves: {len(matcher_only)}',
             '  transitions:']
    for sb in STATUSES:
        row = [(sx, n) for (s0, sx), n in sorted(trans.items()) if s0 == sb and n]
        if row:
            lines.append(f'    {sb:>8} -> ' + ', '.join(f'{sx} {n}' for sx, n in row))

    fail = []
    # a demotion is not an error - a matcher that stops handing one material's
    # recipe to another *should* demote those rows - but it has to be looked at,
    # because the alternative explanation is that the fix broke a case that used
    # to work. Reported, never silently absorbed.
    if down:
        fail.append(f'{len(down)} row(s) scored worse after the change - read them before applying')
    for i in down[:a.show]:
        b, x = before[i], after[i]
        lines.append(f'    DOWN  [{i}] {x.get("cof_name")} | {x.get("doi")} | '
                     f'{b.get("status")} -> {x.get("status")}'
                     + ('  (cache set also changed)' if cache_set(b) != cache_set(x) else ''))
    if len(down) > a.show:
        lines.append(f'    ... {len(down) - a.show} more demotions')
    for i in up[:a.show]:
        b, x = before[i], after[i]
        lines.append(f'    UP    [{i}] {x.get("cof_name")} | {x.get("doi")} | '
                     f'{b.get("status")} -> {x.get("status")}')
    if len(up) > a.show:
        lines.append(f'    ... {len(up) - a.show} more promotions')
    for i in matcher_only[:a.show]:
        x = after[i]
        lines.append(f'    MATCHER [{i}] {x.get("cof_name")} | {x.get("doi")} | '
                     f'{before[i].get("status")} -> {x.get("status")}')
    if len(matcher_only) > a.show:
        lines.append(f'    ... {len(matcher_only) - a.show} more matcher-only moves')

    # The headline number: how many rows now hold a quote they did not hold
    # before. That is the gain the change has to justify itself by.
    gained = [i for i in both if not before[i].get('quote') and after[i].get('quote')]
    lost = [i for i in both if before[i].get('quote') and not after[i].get('quote')]
    lines.append(f'  rows that gained a quote: {len(gained)}')
    lines.append(f'  rows that lost a quote  : {len(lost)}')
    lines.append(f'  auto before / after     : '
                 f'{sum(1 for i in both if before[i].get("status") == "auto")} / '
                 f'{sum(1 for i in both if after[i].get("status") == "auto")}')
    if lost:
        fail.append(f'{len(lost)} row(s) lost the quote they had - a regression until explained')
    lines.append('  verdict_matcher_delta_explained: ' + ('no' if fail else 'yes'))
    for f in fail:
        lines.append('    CHECK ' + f)

    text = '\n'.join(lines)
    print(text)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
        open(a.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', a.out)


if __name__ == '__main__':
    main()
