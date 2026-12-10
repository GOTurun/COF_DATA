#!/usr/bin/env python3
"""Measure how many *already written* rows store a quote with a figure caption in it.

Why this exists: on 2026-10-31 `cut_si_jobs.py` learned to stop a quote where a
caption begins, and `noquote_jobs.py` learned to scrub a windowed quote before it is
packaged. Those rules protect rows written from now on. They say nothing about the
rows already in `cof_data_smiles_dois.json`, which were packaged by the older cutter
and by `build_nodoi_jobs.py` / `build_si_jobs.py` before either rule existed. If some
of those quotes are captions, the honest statement about the corpus is not "858
synthesis-verified rows" but "858 rows, N of which carry a witness that a reviewer
would have to re-cut" - and only a scan over the database can tell which.

The test is the cutter's own, imported not restated: `first_caption()` finds a
`Figure 1.` / `(a)` block *inside* the quote, `CAPTION_TAIL` finds a leader stranded
at the end. A leak is not automatically a wrong provenance - the recipe is usually
still the first part of the string, and trimming to that part keeps the quote a
verbatim substring of the same cache - so each leaked row is also measured the way
gate 1 measures it: does the trimmed head still sit verbatim in the cache the row
names? Those rows go into a re-cut queue (`--emit-recut`) that `apply_body_audit.py`
can be pointed at; the rest wait for a person, because the fix would be a different
cut, not a shorter one.

Usage:
    python 工作_si_main/caption_leak_scan.py
    python 工作_si_main/caption_leak_scan.py --show 20 --out 数据文件/_caption_leak_<date>.json
    python 工作_si_main/caption_leak_scan.py --emit-recut 数据文件/_recut_caption_<date>.json

Exit code 1 when a written row stores a caption block *inside* its quote. A trailing
`(Scheme 1).` pointer is counted and named separately: it is the authors' own in-text
reference, not a leaked caption, and gating on it would hide the rows that matter.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import rowshape as RS                                             # noqa: E402
import textindex as T                                             # noqa: E402
from verify_evidence import clean, named_text, squash             # noqa: E402
from cut_si_jobs import (CAPTION_TAIL, MIN_QUOTE, first_caption,  # noqa: E402
                         trim_caption_leak)


def classify(quote):
    """'inside' (a caption block mid-quote) / 'tail' (leader stranded at the end) / ''.

    The two are not the same finding. `(Scheme 1).` at the end of a procedure is a
    pointer the authors wrote inside their own sentence - trimming it is a cosmetic
    cleanup, and calling it a leak would bury the five rows that really do carry a
    panel caption where the recipe should end.
    """
    _at, cap = first_caption(quote)
    if cap:
        return 'inside', cap
    m = CAPTION_TAIL.search(quote)
    if m and m.group(0).strip():
        return 'tail', m.group(0).strip()
    return '', ''


def locate(doi, src, tf, needle):
    """Where this string actually sits: ('named'|'by-doi'|'no'|'no-cache', file).

    Four in 5 leaked rows turned out to store no `text_file` at all - they were
    written before the queue carried one - so the named-cache lookup alone called
    them uncheckable while their DOI's caches sit on disk a folder away. A row that
    can be re-read from any cache of its own DOI is re-cuttable, and saying which
    file answered is what lets a reviewer open it.
    """
    body, path = named_text(doi, src, tf) if tf else ('', '')
    if path and squash(clean(needle)) in body:
        return 'named', path
    stem = doi.replace('/', '_')
    for kind in (T.SI, T.MAIN):
        for f in T.texts(stem, kind):
            if squash(clean(needle)) in squash(clean(open(f, encoding='utf-8',
                                                          errors='ignore').read())):
                return 'by-doi', f
    if not tf:
        return 'no-text-file', ''
    return 'no', path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(ROOT, '数据文件',
                                                 'cof_data_smiles_dois.json'))
    ap.add_argument('--out', default='')
    ap.add_argument('--emit-recut', default='', metavar='PATH',
                    help='write the rows whose trimmed head is still verbatim, in the '
                         'shape apply_body_audit.py reads')
    ap.add_argument('--show', type=int, default=10, metavar='N')
    a = ap.parse_args()
    # without the index a cache that is on disk reads as `no-cache`, and the scan
    # would report three rows as uncheckable that it could in fact re-cut today
    T.build(force=True)

    rows = json.load(open(a.db, encoding='utf-8'))
    DAY = time.strftime('%Y%m%d')
    counts, recut, stuck, listed = {}, [], [], 0
    for i, r in enumerate(rows):
        if not RS.stores_quote(r):
            continue
        ev = RS.evidence(r)
        quote = (ev.get('quote') or '').strip()
        if not quote:
            # a prose note is not a quote and cannot leak a caption; it is its own
            # problem, already counted by spotcheck_rows.py
            continue
        kind, cap = classify(quote)
        if not kind:
            continue
        head, leaked = trim_caption_leak(quote)
        doi = (r.get('paper_doi') or '').strip()
        # four states, not two: a row that stores no `text_file`, and a row whose
        # named cache has left the corpus, are different human tasks - the first
        # still has its DOI's own caches to re-read, the second has none
        where, seen_in = (locate(doi, r.get('paper_source') or '',
                                 ev.get('text_file') or '', head)
                          if doi else ('no-doi', ''))
        fits = len(head) >= MIN_QUOTE
        key = (kind, 'no-doi' if not doi else (r.get('paper_match') or 'other'))
        counts[key] = counts.get(key, 0) + 1
        # `head != quote` matters: when the caption opens before MIN_QUOTE characters
        # of recipe, trim_caption_leak hands the text back unchanged, and shipping
        # that as a "re-cut" would be a no-op written up as progress
        if kind == 'inside' and fits and head != quote and where in ('named', 'by-doi'):
            recut.append({'idx': i, 'doi': doi, 'src': 'si' if (
                r.get('paper_source') or '').endswith('si') else 'body',
                'cof_name': r.get('cof_name'), 'quote': head,
                'quote_len_before': len(quote), 'quote_len_after': len(head),
                'caption': cap[:120], 'text_file': ev.get('text_file') or '',
                'found_in': os.path.basename(seen_in)})
        elif kind == 'inside':
            stuck.append({'idx': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                          'head_len': len(head), 'quote_len': len(quote),
                          'head_found': where, 'caption': cap[:120]})
        if listed < a.show:
            listed += 1
            print(f'  [{i}] {r.get("cof_name")} | {doi or "-"} | {kind} | '
                  f'head {len(head)}/{len(quote)} chars | fits={fits} '
                  f'head_found={where}\n      {cap[:110]!r}')

    inside = sum(v for k, v in counts.items() if k[0] == 'inside')
    tail = sum(v for k, v in counts.items() if k[0] == 'tail')
    n_quotes = sum(1 for r in rows if RS.stores_quote(r)
                   and (RS.evidence(r).get('quote') or '').strip())
    print('caption-leak scan over written quotes')
    print(f'  rows storing a quote {n_quotes} | caption block inside {inside} | '
          f'trailing pointer {tail} (cosmetic) | clean '
          f'{n_quotes - inside - tail}')
    for k in sorted(counts, key=lambda k: -counts[k]):
        print(f'    {k[0]:6s} {k[1]:20s} {counts[k]}')
    print(f'  re-cuttable now (head >= {MIN_QUOTE} chars, and the head still sits '
          f'verbatim in a cache of that DOI): {len(recut)}')
    print(f'  needs a different cut, not a shorter one: {len(stuck)} '
          f'{[s["idx"] for s in stuck]}')
    out = a.out or os.path.join(ROOT, '数据文件', f'_caption_leak_scan_{DAY}.json')
    json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'db': os.path.basename(a.db),
               'rows_storing_quote': n_quotes, 'leaked_inside': inside,
               'tail_pointer': tail, 'counts': {f'{k[0]}/{k[1]}': v
                                                for k, v in counts.items()},
               'recut_rows': recut, 'stuck_rows': stuck},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote', out)
    if a.emit_recut:
        json.dump(recut, open(a.emit_recut, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('recut queue ->', a.emit_recut)
    print('  verdict_caption_leak: %s' % (
        'clean - no written quote carries a caption block' if not inside
        else f'{inside} row(s) store a caption inside the recipe, '
             f'{len(recut)} of them re-cuttable without a person'))
    return 1 if inside else 0


if __name__ == '__main__':
    raise SystemExit(main())
