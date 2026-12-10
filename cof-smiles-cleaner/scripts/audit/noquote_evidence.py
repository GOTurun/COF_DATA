# -*- coding: utf-8 -*-
"""Re-score the quote-less `synthesis-verified` rows against every cached text
their DOI has - article and SI both.

`audit_body_candidates.py` does the actual work: its `audit_row()` is the
canonical evidence matcher (name + synthesis verb + this row's own temperature
and time in one span, with the caption / catalysis / post-synthetic / defer
vetoes and the `binds_ok` name-collision rule). Nothing about the judgement is
re-implemented here; what this adds is the *population* - the rows the 10-22
batches labelled verified without ever storing a quote - and the *reach*: the
stock scorer reads one DOI's best article cache, while a quote-less row may have
its recipe in the SI, or in a second SI part, so every cache `textindex` lists
for that DOI is tried and the rank of the cache that answered is recorded.

That rank matters: gate 1 (`apply_body_audit.load_body_file`) matches a quote
against the best-ranked cache of its kind, so evidence taken from a lower-ranked
copy is flagged `not_best_cache` and a reviewer can see why it may be rejected.

Read-only: no DB write, no `--apply`, and it refuses both.

    python 工作_si_main/noquote_evidence.py --rows 数据文件/_noquote_rows_20261029.json \
        --out 数据文件/_noquote_candidates_20261029.json
    python 工作_si_main/noquote_evidence.py --only-doi 10.1021/jacs.0c05970
"""
import argparse
import json
import os
import sys
import time
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import textindex as T  # noqa: E402
from audit_body_candidates import (audit_row, flat, name_patterns,
                                   CAPTION)  # noqa: E402
# the cutter's own idea of a procedure heading, reused so "is this a heading or a
# caption" is one rule in the repo and not a second one invented here
from cut_si_jobs import HEADING as PROC_HEAD  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
# best status wins; none is only "nothing usable found"
RANK = {'auto': 5, 'review': 4, 'fix': 3, 'conflict': 2, 'defer': 1, 'none': 0,
        'no text': -1}


def load_rows(db_path):
    data = json.load(open(db_path, encoding='utf-8'))
    return data['data'] if isinstance(data, dict) and 'data' in data else data


def caches(doi):
    """[(src, rank, path)] for one DOI: article first, then SI, best extraction first."""
    stem = (doi or '').replace('/', '_')
    out = []
    for src, kind in (('body', T.MAIN), ('si', T.SI)):
        for n, p in enumerate(T.texts(stem, kind)):
            out.append((src, n, p))
    return out


def require_unique_rows(entries):
    seen = set()
    for entry in entries:
        if entry['idx'] in seen:
            raise ValueError('duplicate idx %s: split candidates into rank files; '
                             'results are keyed by idx, not DOI' % entry['idx'])
        seen.add(entry['idx'])


def main():
    if '--apply' in sys.argv:
        sys.exit('noquote_evidence.py only scores; writing is apply_body_audit.py '
                 'and --apply is not accepted here')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--rows', default=os.path.join(
        ROOT, '数据文件', '_noquote_rows_20261029.json'))
    ap.add_argument('--db', default=DB)
    ap.add_argument('--out', default=os.path.join(
        ROOT, '数据文件', '_noquote_candidates_20261029.json'))
    ap.add_argument('--only-doi', default='', help='restrict to these DOIs (comma list)')
    ap.add_argument('--limit', type=int, default=0, help='stop after N DOIs (smoke test)')
    ap.add_argument('--cands-out', default='',
                    help='also write the ledger view (`{"rows": {idx: {idx, doi, status}}}`) '
                         'that nodoi_backlog.py reads as `_nodoi_cands_*.json`. It used to be '
                         'retyped from this report by hand, so the fine pass and the ledger '
                         'could disagree and nothing would notice.')
    ap.add_argument('--trace', action='store_true',
                    help='print every window the matcher considered for each row '
                         '(which of its three passes offered it, the span, the raw '
                         'score) - the only way to see why a row got a recipe that '
                         'belongs to a neighbouring material')
    a = ap.parse_args()

    if a.trace:
        import audit_body_candidates as ABC

    rl = json.load(open(a.rows, encoding='utf-8'))
    rows = load_rows(a.db)
    want = {d.strip() for d in a.only_doi.split(',') if d.strip()}

    # group the quote-less rows by DOI, keeping the flag that says whether the
    # DOI has any cache at all - a row without text is a download problem, not an
    # audit problem, and belongs on the human list untouched
    by_doi = {}
    for e in rl['rows']:
        by_doi.setdefault(e['doi'], []).append(e)
    if want:
        by_doi = {d: v for d, v in by_doi.items() if d in want}
    if a.limit:
        by_doi = dict(list(by_doi.items())[:a.limit])
    try:
        require_unique_rows(e for entries in by_doi.values() for e in entries)
    except ValueError as exc:
        ap.error(str(exc))

    results, doi_stats = {}, {}
    for doi in sorted(by_doi, key=lambda d: (-len(by_doi[d]), d)):
        entries = by_doi[doi]
        cs = caches(doi)
        texts = []
        for src, n, path in cs:
            try:
                texts.append((src, n, os.path.basename(path), flat(open(
                    path, encoding='utf-8', errors='ignore').read())))
            except OSError as exc:
                print(f'  read fail {path}: {exc}')
        by_key = {(src, n): t for src, n, _name, t in texts}
        stats = Counter()
        for e in entries:
            i = e['idx']
            pats, _core = name_patterns(rows[i].get('cof_name') or '')
            attempts = []
            for src, n, name, text in texts:
                if not text:
                    continue
                if a.trace:
                    ABC.TRACE = []
                hit = audit_row(rows[i], text) or {}
                if a.trace:
                    print(f'--- trace row {i} {e["cof_name"]} on {name}')
                    for t in ABC.TRACE:
                        print('    %(pass)-16s a=%(a)-6d b=%(b)-6d scored=%(scored)-5s '
                              'score=%(score)s hits=%(hits)s lig=%(lig)s '
                              'mismatch=%(mismatch)s\n        %(head)s' % t)
                    ABC.TRACE = None
                st = hit.get('status', 'none')
                attempts.append({
                    'src': src, 'cache_rank': n, 'text_file': name, 'status': st,
                    'chars': len(text),
                    'name_in_text': any(p.search(text) for p in pats),
                    'score': hit.get('score'), 'reason': hit.get('reason'),
                    'quote': (hit.get('quote') or '')[:1200],
                    'cond_hits': hit.get('cond_hits'),
                    'ligand_hits': hit.get('ligand_hits'),
                    'section': hit.get('section'),
                    'defer_internal': hit.get('defer_internal'),
                    'row_temp': hit.get('row_temp'), 'row_time_h': hit.get('row_time_h'),
                    'quote_temps': hit.get('quote_temps'),
                    'quote_times': hit.get('quote_times')})
            stats[('none' if not attempts else max(
                (a2['status'] for a2 in attempts), key=lambda s: RANK.get(s, 0)))] += 1
            if not attempts:
                results[str(i)] = {'idx': i, 'doi': doi, 'cof_name': e['cof_name'],
                                   'status': 'no text',
                                   'reason': 'no cached text for this DOI',
                                   'attempts': []}
                continue
            best = max(attempts, key=lambda x: (RANK.get(x['status'], 0),
                                                -x['cache_rank'], x['score'] or 0))
            # Where does the chosen quote actually sit? `audit_row` vetoes a
            # caption it can see, but its window start is pulled to the sentence
            # that names the COF, so a "Figure 3." label can end up outside the
            # window and a caption can be scored as a recipe (row 666 on
            # 2026-10-29: "Topographic AFM images showing the PI-NT COF film
            # [... synthesized ... at 200 °C for 3 days]"). Record the 60 characters
            # in front of it, and whether the quote opens with a procedure
            # heading of its own - a heading is a real procedure sitting after a
            # figure caption, which is a different thing and must not be vetoed
            # together with it.
            text_of_best = by_key.get((best['src'], best['cache_rank']), '')
            pos = text_of_best.find((best['quote'] or '')[:60]) if best['quote'] else -1
            before = text_of_best[max(0, pos - 60):pos] if pos > 0 else ''
            marks = [m.group(0) for m in CAPTION.finditer(before)]
            results[str(i)] = {'idx': i, 'doi': doi, 'cof_name': e['cof_name'],
                               'source_in_db': e['source'], 'status': best['status'],
                               'src': best['src'], 'cache_rank': best['cache_rank'],
                               'text_file': best['text_file'], 'score': best['score'],
                               'quote': best['quote'], 'cond_hits': best['cond_hits'],
                               'ligand_hits': best['ligand_hits'],
                               'section': best['section'],
                               'defer_internal': best['defer_internal'],
                               'context_caption': marks[-1] if marks else '',
                               'quote_is_procedure_heading': bool(
                                   PROC_HEAD.match(best['quote'] or '')),
                               'max_chars': max(x['chars'] for x in attempts),
                               'name_anywhere': any(x['name_in_text'] for x in attempts),
                               'not_best_cache': best['cache_rank'] > 0,
                               'n_caches_tried': len(attempts),
                               'attempts': [{k: v for k, v in x.items() if k != 'quote'}
                                            for x in attempts]}
        doi_stats[doi] = {'rows': len(entries), 'caches': len(texts),
                          'statuses': dict(stats)}
        print(f'  {doi}: rows {len(entries)}, caches {len(texts)}, {dict(stats)}')

    st = Counter(v['status'] for v in results.values())
    with_quote = sum(1 for v in results.values() if v.get('quote'))
    auto_rows = sorted(int(k) for k, v in results.items() if v['status'] == 'auto')
    none_rows = [v for v in results.values() if v['status'] == 'none']
    tiny = [v for v in none_rows if v.get('max_chars', 0) < 5000]
    absent = [v for v in none_rows if v.get('name_anywhere') is False]
    rep = {'rows_file': os.path.basename(a.rows), 'db': os.path.basename(a.db),
           'scored_rows': len(results), 'status_counts': dict(st),
           'rows_with_quote': with_quote,
           'rows_without_text': sum(1 for v in results.values()
                                    if v['status'] == 'no text'),
           'none_rows_smallest_cache_under_5000_chars': len(tiny),
           'none_rows_name_never_in_text': len(absent),
           'auto_rows': auto_rows, 'dois': doi_stats, 'rows': results}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(rep, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'verdict_noquote_scored_rows: {len(results)}')
    print('  statuses', dict(st))
    print(f'verdict_noquote_with_quote: {with_quote}')
    print(f'verdict_noquote_auto: {len(auto_rows)}')
    print(f'verdict_noquote_no_text_rows: {rep["rows_without_text"]}')
    print(f'verdict_noquote_none_name_absent: {len(absent)}')
    print(f'verdict_noquote_none_tiny_cache: {len(tiny)}')
    print('  auto rows', auto_rows)
    print('wrote', a.out)

    if a.cands_out:
        if not os.path.basename(a.cands_out).startswith('_nodoi_cands_'):
            print('  NOTE the ledger only globs `_nodoi_cands_*.json`; this name will '
                  'be invisible to `nodoi_backlog.py`')
        json.dump({'rows': {k: {'idx': v.get('idx'), 'doi': v.get('doi'),
                                'cof_name': v.get('cof_name'), 'status': v.get('status'),
                                'name_anywhere': v.get('name_anywhere')}
                            for k, v in results.items()},
                   'at': time.strftime('%Y-%m-%d %H:%M')},
                  open(a.cands_out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('verdict_noquote_ledger_rows: %d -> %s' % (len(results), a.cands_out))


if __name__ == '__main__':
    main()
