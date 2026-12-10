# -*- coding: utf-8 -*-
"""Which `synthesis-verified` rows store no verbatim quote at all?

The 2026-10-22 batches labelled rows `synthesis-verified` while leaving their
evidence in the per-paper trace, so `paper_evidence` stayed empty. Such a label
cannot be re-opened by a reviewer, which makes it a debt, not a result. This
lists the debt deterministically and groups it by DOI, and - because the whole
point is to find out whether re-running the audit is possible without a download
- it says for each DOI whether `textindex` can already see its article and/or SI
text.

The row definition is *not* invented here: it is `verify_evidence.py`'s. A row
counts as quote-less when neither its own `paper_evidence` nor the batch traces
for its DOI hand out a quote (`verify_evidence.quote_of`), which is exactly the
`status == 'no quote stored'` case of the audit report, so the two agree by
construction rather than by hope. Pass `--quote-source db` for the stricter
reading (nothing in `paper_evidence`, trace or not); the two counts are printed
side by side, because the difference between them is itself a finding.

Read-only: this never opens the DB for writing and refuses `--apply`.

    python 工作_si_main/noquote_rows.py --out 数据文件/_noquote_rows_20261029.json
    python 工作_si_main/noquote_rows.py --report 数据文件/_evidence_verify_20261029.json
"""
import argparse
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import textindex as T  # noqa: E402
# quote_of / trace_quotes are verify_evidence's own definitions; importing them
# is what keeps this list and the verify report counting the same rows.
from verify_evidence import quote_of, trace_quotes  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')


def load_rows(db_path):
    data = json.load(open(db_path, encoding='utf-8'))
    return data['data'] if isinstance(data, dict) and 'data' in data else data


def db_quote(row):
    """Only what the row itself stores - the trace fallback is left out."""
    ev = row.get('paper_evidence')
    if isinstance(ev, dict):
        return bool((ev.get('quote') or '').strip())
    return bool((ev or '').strip()) and len(ev) > 40


def main():
    if '--apply' in sys.argv:
        sys.exit('noquote_rows.py is read-only; --apply is not a valid option')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--db', default=DB)
    ap.add_argument('--out', default=os.path.join(
        ROOT, '数据文件', '_noquote_rows_20261029.json'))
    ap.add_argument('--report', default='',
                    help='a verify_evidence.py report to cross-check against')
    ap.add_argument('--quote-source', choices=('trace', 'db'), default='trace',
                    help="trace = verify_evidence's definition (DB quote or a "
                         "batch-trace quote); db = paper_evidence only")
    ap.add_argument('--include-bad-quote', action='store_true',
                    help="also queue rows whose stored quote no cache of their DOI "
                         "contains (needs --report): a quote nobody can re-open is "
                         "the same debt as no quote at all")
    a = ap.parse_args()

    rows = load_rows(a.db)
    tq = trace_quotes()
    T.build(force=True)

    strict = [i for i, r in enumerate(rows)
              if r.get('paper_match') == 'synthesis-verified' and not db_quote(r)]

    out = []
    for i in strict:
        r = rows[i]
        doi = r.get('paper_doi') or ''
        _q, origin = quote_of(r, tq)
        if a.quote_source == 'trace' and _q:
            continue
        out.append({'idx': i, 'cof_name': r.get('cof_name'), 'doi': doi,
                    'source': r.get('paper_source'), 'quote_from_trace': bool(_q),
                    'title': (r.get('paper_title') or '')[:160],
                    'has_main': bool(T.texts(doi, T.MAIN)) if doi else False,
                    'has_si': bool(T.texts(doi, T.SI)) if doi else False})

    # The other half of the debt: a row that DOES store a quote which no cache of
    # its DOI contains. Re-openability, not the presence of a string, is what the
    # audit owes a reader, so verify_evidence's verdict defines the population.
    bad_added = []
    if a.include_bad_quote:
        if not a.report:
            sys.exit('--include-bad-quote needs --report <verify_evidence json>')
        rv = json.load(open(a.report, encoding='utf-8'))
        have = {e['idx'] for e in out}
        for e in rv.get('rows', []):
            if e.get('status') != 'quote not in cached text' or e['idx'] in have:
                continue
            r = rows[e['idx']]
            doi = r.get('paper_doi') or ''
            out.append({'idx': e['idx'], 'cof_name': r.get('cof_name'), 'doi': doi,
                        'source': r.get('paper_source'), 'quote_from_trace': False,
                        'title': (r.get('paper_title') or '')[:160],
                        'has_main': bool(T.texts(doi, T.MAIN)) if doi else False,
                        'has_si': bool(T.texts(doi, T.SI)) if doi else False,
                        'prior_quote_unverifiable': True})
            bad_added.append(e['idx'])

    by_doi = {}
    for e in out:
        g = by_doi.setdefault(e['doi'] or '(no doi)',
                              {'rows': [], 'has_main': False, 'has_si': False})
        g['rows'].append(e['idx'])
        g['has_main'] |= e['has_main']
        g['has_si'] |= e['has_si']

    verified = sum(1 for r in rows if r.get('paper_match') == 'synthesis-verified')
    scored = {k: v for k, v in by_doi.items() if k != '(no doi)'}
    with_text = sorted(k for k, v in scored.items() if v['has_main'] or v['has_si'])
    without_text = sorted(k for k, v in scored.items()
                          if not (v['has_main'] or v['has_si']))
    n_with_text_rows = sum(len(scored[k]['rows']) for k in with_text)

    rep = {'db': os.path.basename(a.db), 'definition': a.quote_source,
           'rows_total': len(rows), 'synthesis_verified': verified,
           'no_db_quote': len(strict),
           'no_quote_rows': len(out), 'rows': out,
           'prior_quote_unverifiable_added': sorted(bad_added),
           'by_doi': {k: {'rows': sorted(v['rows']), 'n': len(v['rows']),
                          'has_main': v['has_main'], 'has_si': v['has_si']}
                      for k, v in sorted(by_doi.items())},
           'dois': len(scored), 'dois_with_text': len(with_text),
           'dois_without_text': without_text,
           'rows_on_doi_with_text': n_with_text_rows}

    # cross-check: the verify report is the reference for this population
    if a.report:
        rv = json.load(open(a.report, encoding='utf-8'))
        rrows = sorted(e['idx'] for e in rv.get('rows', [])
                       if e.get('status') == 'no quote stored')
        mine = sorted(e['idx'] for e in out)
        rep['cross_check'] = {
            'report': os.path.basename(a.report), 'report_rows': len(rrows),
            'this_rows': len(mine), 'identical': rrows == mine,
            'only_in_report': [i for i in rrows if i not in set(mine)][:20],
            'only_here': [i for i in mine if i not in set(rrows)][:20]}

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(rep, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'rows total {len(rows)} | synthesis-verified {verified}')
    print(f'verdict_noquote_rows: {len(out)}  (definition: {a.quote_source})')
    if bad_added:
        print(f'  of which stored-but-unverifiable quote: {len(bad_added)}  '
              f'rows {sorted(bad_added)}')
    print(f'verdict_noquote_rows_strict_db: {len(strict)}')
    print(f'verdict_noquote_dois: {len(scored)}')
    print(f'verdict_noquote_dois_with_text: {len(with_text)}')
    print(f'verdict_noquote_rows_on_doi_with_text: {n_with_text_rows}')
    if without_text:
        print('  no text cached for ' + ', '.join(without_text))
    if a.report:
        print('  cross-check vs', os.path.basename(a.report),
              rep['cross_check']['report_rows'], 'rows | identical:',
              rep['cross_check']['identical'],
              '| only_in_report', rep['cross_check']['only_in_report'],
              '| only_here', rep['cross_check']['only_here'])
    print('wrote', a.out)


if __name__ == '__main__':
    main()
