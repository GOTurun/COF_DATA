# -*- coding: utf-8 -*-
"""Read back rows the pipeline just wrote, and re-open their evidence.

After a write the question is never "did the file change" (gate 3 answers that)
but "is what landed actually checkable": does this row's `paper_evidence.quote`
still sit verbatim in the cache its own `text_file` names, does that cache still
exist, and is the round stamp the one this batch used? Doing it in a throwaway
snippet is how a number once reached a document without a reproducible source,
so it is a tool.

Reads through `verify_evidence.named_text`, i.e. through `textindex`, so the file
it opens is the file the index resolves - not a hand-spelled path.

Usage:
  python 工作_si_main/spotcheck_rows.py --rows 34,1466,2477 [--round nodoi_corpus_20261029]
  python 工作_si_main/spotcheck_rows.py --queue 数据文件/_nodoi_jobs_20261029b.json
  python 工作_si_main/spotcheck_rows.py --round nodoi_corpus_20261029   # every row of that batch
  python 工作_si_main/spotcheck_rows.py --all                          # every row that stores a quote

`--round` on its own is a selector, not only an expectation: a batch is identified
by its stamp, and the rows carrying it are the ones to read back. Checking nothing
is never a pass - the tool exits 2 when no row is selected, because a verdict that
survives an empty set is the kind of verdict that gets a wrong number into a
document.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import textindex as T                                            # noqa: E402
# squash/clean come from the verifier itself, so the normalisation used here is
# the one a written quote was matched against - not a second spelling of it
from verify_evidence import DB, clean, named_text, squash         # noqa: E402


def ev_of(r):
    ev = r.get('paper_evidence')
    return ev if isinstance(ev, dict) else {'quote': ev or ''}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--rows', default='', help='comma-separated row indices')
    ap.add_argument('--queue', default='', help='a gate-1 job file: check every idx in it')
    ap.add_argument('--round', default='', help='check every row whose paper_evidence.round is this (and require it on rows given by hand)')
    ap.add_argument('--all', action='store_true', help='check every row that stores a quote')
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    rows = json.load(open(args.db, encoding='utf-8'))
    idxs = [int(x) for x in args.rows.split(',') if x.strip()]
    if args.queue:
        idxs += [j['idx'] for j in json.load(open(args.queue, encoding='utf-8'))]
    selected_by = 'rows/queue' if idxs else ''
    if args.round and not idxs:
        idxs = [i for i, r in enumerate(rows) if ev_of(r).get('round') == args.round]
        selected_by = 'round'
    if args.all:
        idxs = [i for i, r in enumerate(rows) if (ev_of(r).get('quote') or '').strip()]
        selected_by = 'all'
    idxs = sorted(set(idxs))
    if not idxs:
        print('spot-check selected 0 rows - refusing to call that a pass.\n'
              'pass --rows, --queue, --round <stamp> or --all.')
        sys.exit(2)
    T.build(force=True)

    lines = [f'spot-check {len(idxs)} rows against {os.path.basename(args.db)}'
             f' (selected by --{selected_by})']
    bad = unwritten = ok_n = 0
    for i in idxs:
        r = rows[i]
        ev = ev_of(r)
        quote = (ev.get('quote') or '').strip()
        tf = ev.get('text_file') or ''
        body, path = named_text(r.get('paper_doi') or '', r.get('paper_source') or '', tf)
        hits = [k for k in (T.MAIN, T.SI) if T.texts(r.get('paper_doi') or '', k)]
        ok = bool(quote) and bool(path) and squash(clean(quote)) in body
        flags = []
        # a row the queue never got approved for is not a failure: it is the
        # rehearsal state, and reporting it as broken would hide the real ones
        if not (r.get('paper_doi') or '').strip():
            unwritten += 1
            flags.append('unwritten')
        else:
            if not quote:
                flags.append('NO QUOTE')
            if tf and not path:
                flags.append('text_file NOT ON DISK')
            if quote and path and not ok:
                flags.append('QUOTE NOT VERBATIM IN THE NAMED CACHE')
        if args.round and ev.get('round') and ev.get('round') != args.round:
            flags.append(f"round is {ev.get('round')}")
        if [f for f in flags if f != 'unwritten']:
            bad += 1
        elif not flags:
            ok_n += 1
        lines.append(f"  [{'OK  ' if not flags else 'FAIL'}] [{i}] {r.get('cof_name')}"
                     f" | doi={r.get('paper_doi')} | match={r.get('paper_match')}"
                     f" | src={r.get('paper_source')} | cov={ev.get('coverage')}"
                     f" | round={ev.get('round')}")
        lines.append(f'        text_file={tf or "-"}'
                     + (f' -> {os.path.relpath(path, ROOT).replace(os.sep, "/")}' if path else '')
                     + (f' | corpus for this DOI: {"/".join(hits)}' if hits else ''))
        lines.append('        quote: ' + (quote[:220].replace('\n', ' ') or '(none)'))
        if flags:
            lines.append('        ' + '; '.join(flags))
    n_doi = sum(1 for r in rows if (r.get('paper_doi') or '').strip())
    has_q = lambda r: bool((r.get('paper_evidence') or {}).get('quote')
                           if isinstance(r.get('paper_evidence'), dict) else r.get('paper_evidence'))
    lines.append(f'  totals: rows={len(rows)} with a DOI={n_doi} without={len(rows) - n_doi} '
                 f'storing a quote={sum(1 for r in rows if has_q(r))} '
                 f'synthesis-verified={sum(1 for r in rows if r.get("paper_match") == "synthesis-verified")}')
    lines.append('  verdict_spotcheck: '
                 + ('pass' if not bad else f'{bad} row(s) failed')
                 + f' | {ok_n}/{len(idxs)} clean, {unwritten} deliberately unwritten (rehearsal)')

    text = '\n'.join(lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', args.out)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
