#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Turn a recipe hunt into fine-pass pairs, without judging anything itself.

`condition_mismatch.py --rows N --hunt K` (no candidate DOI) ranks the corpus by
how many of a no-DOI row's *recipe* values each cached document prints. On
2026-11-07 that found the source of row 1096 (`TFPB-NBPDA COF nanocrystals`,
8/8 values in `10.1021/jacs.7b07457`'s SI) and then 25 of 25 sampled rows of the
297 the API tier cannot even ask about. A ranked list of numbers is not evidence:
two papers share `120 °C, 30 min`, and a row with one stored value matches
anything. So this tool does exactly two things and no more:

  * selects the hits worth reading, by a stated rule - a document must print at
    least `--min-share` of at least `--min-values` recipe values. The defaults
    (0.8 of 4) are what dropped the smoke's `1/1` and `2/2` coincidences;
  * writes them in the shape `noquote_evidence.py` already reads, so the project's
    canonical matcher (name + synthesis verb + this row's temperature and time in
    one span, with the caption/post-synthetic vetoes) decides, not this file.

Distinct DOI hits above the line are kept in hunt order, including ties within
`--max-per-row`; duplicate main/SI hits are omitted before applying that cap.
Tie counts describe only the hunt's returned top-list, not full-corpus or unlimited
ties. Nothing here writes to the database or re-ranks the hunt. The flat `--pairs`
output remains available; use `--rank-prefix` for separate fine-pass inputs with
at most one candidate per row, avoiding the matcher's idx-keyed overwrites.

Usage:
  python 工作_si_main/hunt_leads.py --hunt 数据文件/_cond_hunt_nokey297_20261107.json
  python 工作_si_main/hunt_leads.py --hunt <report> --min-values 5 --min-share 0.9
  python 工作_si_main/hunt_leads.py --hunt <report> --max-per-row 5 --rank-prefix <prefix>
"""
import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
sys.stdout.reconfigure(encoding='utf-8')


def select_hits(hits, min_share, min_values, max_per_row):
    """Keep the first qualifying hit per DOI in hunt order, then cap the list."""
    if max_per_row < 1:
        raise ValueError('max_per_row must be positive')
    selected, seen, duplicates = [], set(), 0
    for hit in hits:
        if hit['of'] < min_values or hit['found'] < min_share * hit['of']:
            continue
        doi = hit['doi_stem'].replace('_', '/', 1)
        if doi in seen:
            duplicates += 1
            continue
        seen.add(doi)
        selected.append(hit)
    return selected[:max_per_row], duplicates


def rank_pairs(entries):
    """Transpose selected pairs in hunt order into validated, idx-unique ranks."""
    by_idx = collections.defaultdict(list)
    for entry in entries:
        by_idx[entry['idx']].append(entry)
    ranks = [
        {'rows': [row[n] for row in by_idx.values() if n < len(row)]}
        for n in range(max(map(len, by_idx.values()), default=0))
    ]
    actual = []
    for rank in ranks:
        rows = rank['rows']
        if len({row['idx'] for row in rows}) != len(rows):
            raise ValueError('an idx occurs twice in a rank')
        actual.extend((row['idx'], row['doi']) for row in rows)
    expected = {(row['idx'], row['doi']) for row in entries}
    if (len(expected) != len(entries) or len(actual) != len(entries)
            or set(actual) != expected):
        raise ValueError('rank union must equal the selected distinct row/DOI pairs')
    return ranks


def summarize_fine(reports, entries):
    expected = {(e['idx'], e['doi']) for e in entries}
    results = {}
    for filename, report in reports:
        for rec in report['rows'].values():
            key = (rec['idx'], rec['doi'])
            if key in results:
                raise ValueError('fine reports repeat row/DOI pair %s' % (key,))
            results[key] = {'idx': rec['idx'], 'doi': rec['doi'], 'status': rec['status'],
                            'has_quote': bool(rec.get('quote')),
                            'name_anywhere': rec.get('name_anywhere'),
                            'report': os.path.basename(filename)}
    if set(results) != expected:
        raise ValueError('fine report union differs from selected pairs: missing %d, extra %d' %
                         (len(expected - set(results)), len(set(results) - expected)))
    values = list(results.values())
    return {'pairs_scored': len(values),
            'status_counts': dict(collections.Counter(r['status'] for r in values)),
            'rows_scored': len({r['idx'] for r in values}),
            'rows_with_any_auto': sorted({r['idx'] for r in values if r['status'] == 'auto'}),
            'pairs_with_quote': sum(r['has_quote'] for r in values),
            'results': values, 'database_writes': 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hunt', required=True, help='a condition_mismatch.py --hunt report')
    ap.add_argument('--min-share', type=float, default=0.8)
    ap.add_argument('--min-values', type=int, default=4,
                    help='a document must print at least this many recipe values; '
                         'below it, one shared temperature is a coincidence')
    ap.add_argument('--max-per-row', type=int, default=3,
                    help='cap distinct DOIs per row after main/SI deduplication')
    ap.add_argument('--pairs', default='', help='legacy flat pairs output')
    ap.add_argument('--rank-prefix', default='',
                    help='also write <prefix>_r1.json, _r2.json, ...; one DOI per idx per file')
    ap.add_argument('--fine-report', action='append', default=[],
                    help='summarize completed ranks; their union must equal all selected pairs')
    ap.add_argument('--table', default='')
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    if a.max_per_row < 1:
        ap.error('--max-per-row must be positive')

    recs = json.load(open(a.hunt, encoding='utf-8'))
    base = os.path.splitext(os.path.basename(a.hunt))[0].lstrip('_')
    pairs = a.pairs or os.path.join(DATA, '_%s_leads_r1.json' % base)
    table = a.table or os.path.join(DATA, '_%s_leads.md' % base)
    report = a.json or os.path.join(DATA, '_%s_leads.json' % base)

    entries, kept, dropped = [], [], collections.Counter()
    duplicates = 0
    for r in recs:
        hits = r.get('corpus_top') or []
        if not hits:
            dropped['no-document-prints-a-value'] += 1
            continue
        good, omitted = select_hits(hits, a.min_share, a.min_values, a.max_per_row)
        duplicates += omitted
        if not good:
            best = hits[0]
            if best['of'] < a.min_values:
                dropped['row-stores-only-%d-recipe-values' % best['of']] += 1
            else:
                dropped['best-prints-%d-of-%d-below-share' % (best['found'], best['of'])] += 1
            continue
        for h in good:
            # `10.1021_jacs.7b07457` -> `10.1021/jacs.7b07457`: only the first
            # underscore is the DOI's slash, the rest belong to the suffix
            entries.append({'idx': r['idx'], 'doi': h['doi_stem'].replace('_', '/', 1),
                            'cof_name': r.get('cof_name') or '', 'source': 'recipe-hunt',
                            'score': h['found'], 'tiers': ['recipe-hunt']})
            ties = len({hit['doi_stem'] for hit in hits if hit['found'] == h['found']})
            kept.append({'idx': r['idx'], 'cof_name': r.get('cof_name'),
                         'doi_stem': h['doi_stem'], 'kind': h['kind'],
                         'found': h['found'], 'of': h['of'], 'ties': ties,
                         'cited': bool(h.get('cited'))})

    ranks = rank_pairs(entries)
    fine = None
    if a.fine_report:
        reports = []
        for filename in a.fine_report:
            with open(filename, encoding='utf-8') as f:
                reports.append((filename, json.load(f)))
        fine = summarize_fine(reports, entries)
    rank_files = ['%s_r%d.json' % (a.rank_prefix, n)
                  for n in range(1, len(ranks) + 1)] if a.rank_prefix else []
    outputs = [pairs, table, report] + rank_files
    if len({os.path.normcase(os.path.abspath(p)) for p in outputs}) != len(outputs):
        ap.error('output filenames overlap; choose distinct --pairs and --rank-prefix paths')
    for filename, rank in zip(rank_files, ranks):
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(rank, f, indent=1, ensure_ascii=False)
    json.dump({'rows': entries}, open(pairs, 'w', encoding='utf-8'), indent=1,
              ensure_ascii=False)
    ties_scope = ('distinct DOIs printing the same count within the hunt\'s returned '
                  'top-list only, not full-corpus or unlimited ties')
    json.dump({'hunt': os.path.basename(a.hunt), 'rows_in_report': len(recs),
               'min_share': a.min_share, 'min_values': a.min_values,
               'max_per_row': a.max_per_row,
               'rows_with_a_lead': len({k['idx'] for k in kept}),
               'pairs': len(entries), 'distinct_row_doi_pairs': len(entries),
               'duplicate_document_half_hits_omitted': duplicates,
               'rank_files': rank_files, 'ties_scope': ties_scope,
               'dropped': dict(dropped), 'leads': kept, 'fine': fine},
              open(report, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

    L = ['# Recipe-hunt leads from `%s`' % os.path.basename(a.hunt), '',
         'Rule: a document must print >= %.0f%% of >= %d recipe values. '
         'Distinct DOI hits above the line are kept in hunt order (up to %d per row '
         'after main/SI deduplication, including ties within that cap); the fine pass '
         '(`noquote_evidence.py`) decides, not this list.'
         % (a.min_share * 100, a.min_values, a.max_per_row), '',
         '- rows in the hunt report: %d' % len(recs),
         '- rows with a lead: **%d** | distinct row/DOI pairs emitted: **%d**'
         % (len({k['idx'] for k in kept}), len(entries)),
         '- duplicate document-half hits omitted (qualifying returned hits, before cap): %d'
         % duplicates,
         '- distinct documents named: %d' % len({k['doi_stem'] for k in kept}),
         '- rank files: %s' % (', '.join('`%s`' % p for p in rank_files) or 'not requested'),
         '- ties: %s' % ties_scope,
         '', '| idx | material | document | half | prints | returned-top-list ties |',
         '|---|---|---|---|---|---|']
    for k in kept:
        L.append('| %d | %s | `%s` | %s | %d/%d | %d |'
                 % (k['idx'], (k['cof_name'] or '')[:40], k['doi_stem'], k['kind'],
                    k['found'], k['of'], k['ties']))
    L += ['', 'Dropped, by what the best document printed:', '']
    for why, c in sorted(dropped.items(), key=lambda kv: -kv[1]):
        L.append('- `%s`: %d rows' % (why, c))
    L += ['', '`ties` counts distinct DOIs in that row\'s returned top-list printing',
          'exactly that many values, not full-corpus or unlimited ties. A tie above 1',
          'means the numbers do not identify one paper on their own. Nothing here is',
          'a write: gate 1 still wants the row\'s name verbatim in a synthesis sentence,',
          'gate 2 wants the DOI proved from inside the document, gate 3 wants the user.', '']
    if fine is not None:
        summary = ('Fine pass: %d/%d selected pairs scored across %d rows; statuses %s; '
                   'pairs with quote %d; rows with any auto %s; database writes 0.' %
                   (fine['pairs_scored'], len(entries), fine['rows_scored'],
                    json.dumps(fine['status_counts'], sort_keys=True),
                    fine['pairs_with_quote'], fine['rows_with_any_auto']))
        L += ['## Fine-pass union', '', summary, '']
        print(summary)
    open(table, 'w', encoding='utf-8').write('\n'.join(L))

    print('recipe-hunt leads: %d rows in, %d with a lead, %d distinct row/DOI pairs -> %s'
          % (len(recs), len({k['idx'] for k in kept}), len(entries), pairs))
    print('  rule: >= %.0f%% of >= %d recipe values | ties kept within cap %d'
          % (a.min_share * 100, a.min_values, a.max_per_row))
    print('  duplicate document-half hits omitted: %d (qualifying returned hits, before cap)'
          % duplicates)
    print('  ties: %s' % ties_scope)
    print('  rank union equals selected distinct pairs; unique idx per rank: validated')
    for filename in rank_files:
        print('wrote rank %s' % filename)
    for why, c in sorted(dropped.items(), key=lambda kv: -kv[1])[:8]:
        print('  dropped %-34s %d rows' % (why, c))
    print('wrote %s' % table)
    print('wrote %s' % report)
    print('  verdict_leads: %s' % ('yes' if entries else 'no'))
    return 0 if entries else 1


if __name__ == '__main__':
    sys.exit(main())