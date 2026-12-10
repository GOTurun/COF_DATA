#!/usr/bin/env python3
"""Re-check every stored piece of synthesis evidence against the text cache.

A row is only labelled "synthesis-verified" when a verbatim paragraph in the
paper (or its SI) names the COF and gives the recipe. That claim is only worth
anything if the sentence can still be found later, so this walks every verified
row, pulls its quote from

  1. paper_evidence in the DB (dict, or the legacy bare string), or
  2. the batch traces whose materials[].evidence_quote produced the row,

and searches the paper text with the *same* loader and normalisation the writer
used (apply_body_audit.load_body_file + matcher clean()). Nothing is modified.

A row written since the naming contract took effect also carries
`paper_evidence.text_file`, the cache its quote was matched in; that file is
opened first (`textindex.cache_file`), so the check follows the provenance the
row states instead of re-guessing which copy of the DOI to read. Older rows
have no such field and take the search path, which is why the totals below did
not move when this was added.

Not every verified row has a quote, and `quote_account` reconciles the numbers:
`rowdiff_backup.py` counts every row carrying paper_evidence, this walk only
opens rows claiming synthesis-verified, and some of those are matched from a
batch trace while storing nothing themselves. Read separately, those figures
look like lost quotes.

    python 工作_si_main/verify_evidence.py
    VERIFY_OUT=path python 工作_si_main/verify_evidence.py
"""
import glob
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import textindex as T  # noqa: E402
import cofnames as C  # noqa: E402
from apply_body_audit import (load_body_file, squash, coverage,
                              # one spelling of "is this quote in this text", shared
                              # with the writer so a re-check cannot disagree with
                              # the gate that accepted the row
                              match_norm)
from audit_body_candidates import clean  # noqa: E402  same typographic fixups
import cli_help  # noqa: E402  (--help answers, never jobs)

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
# Each working trace folder has a committed twin; a clone only has the twins,
# and the point of REPRODUCING.md is that a clone prints the same numbers.
# `work_1022/traces/traces_join*` is deliberately NOT in this pool: those 168
# per-paper outputs were never the source of a stored quote on this machine, and
# widening the pool to them re-attributes rows by "longest quote for the DOI"
# (their materials carry no cof_name), which turns 275 rows into
# "quote not in cached text" for reasons that have nothing to do with the row
# being wrong. Revisit only together with per-material attribution.
TRACES = [os.path.join(ROOT, d) for d in (
    '工作_1022_1/traces',
    '工作_si_main/traces_20261027',
    '_repo/cof-smiles-cleaner/work_1022/traces/judge_1022',
    '_repo/cof-smiles-cleaner/work_1027/traces/traces_20261027')]
# Dated by default: on 2026-10-29 a post-write re-check overwrote the 20261028 report
# because the name was a literal constant, which deleted the record of the state the
# write started from. A verify report is evidence, so each run gets its own day.
OUT = os.environ.get('VERIFY_OUT') or os.path.join(
    ROOT, '数据文件', time.strftime('_evidence_verify_%Y%m%d.json'))
MIN_COVERAGE = 0.8


def trace_quotes():
    """doi -> [(cof_name, squashed quote)] harvested from the batch traces."""
    q = {}
    for d in TRACES:
        for f in glob.glob(os.path.join(d, '*', '*.json')):
            try:
                t = json.load(open(f, encoding='utf-8'))
            except Exception:
                continue
            doi = t.get('doi') or ''
            if not doi:
                continue
            for m in t.get('materials') or []:
                s = match_norm(m.get('evidence_quote') or '')
                if len(s) >= 40:
                    q.setdefault(doi, []).append((m.get('cof_name'), s))
    return q


def quote_of(row, tq):
    ev = row.get('paper_evidence')
    if isinstance(ev, dict) and ev.get('quote'):
        return match_norm(ev['quote']), 'db'
    if isinstance(ev, str) and len(ev) > 40:
        return match_norm(ev), 'db'
    cands = [q for _n, q in tq.get(row.get('paper_doi') or '', ())]
    if cands:
        return max(cands, key=len), 'trace'
    return '', ''


def named_text(doi, src, filename):
    """The cache a row names for itself, read the way the writer read it.

    -> (squashed text, path); ('', '') when the row names nothing or the file is
    no longer on disk - the second case is worth reporting, because an evidence
    row whose text cache is gone is one that cannot be re-checked by anyone.
    """
    if not (doi and filename):
        return '', ''
    # the name itself says which kind it is; try the kind the row claims first,
    # then the other, so a mislabelled `source` cannot lose a real cache
    fp = ''
    for kind in ((T.SI, T.MAIN) if src == 'pdf-si' else (T.MAIN, T.SI)):
        fp = T.cache_file(doi, kind, filename)
        if fp:
            break
    if not fp:
        return '', ''
    try:
        with open(fp, encoding='utf-8', errors='ignore') as fh:
            return match_norm(fh.read()), fp
    except OSError:
        return '', ''


def main():
    cli_help.answer_if_help(__doc__)
    tq = trace_quotes()
    data = json.load(open(DB, encoding='utf-8'))
    rows = data['data'] if isinstance(data, dict) and 'data' in data else data
    cache, counts, exceptions = {}, {}, []
    results, nq_cached = [], {}
    for i, r in enumerate(rows):
        if r.get('paper_match') != 'synthesis-verified':
            continue
        src = r.get('paper_source') or 'none'
        doi = r.get('paper_doi') or ''
        quote, origin = quote_of(r, tq)
        named = (r.get('paper_evidence') or {}).get('text_file') \
            if isinstance(r.get('paper_evidence'), dict) else ''
        # A pdf-si row was written from the SI; a plain 'pdf' row from the 1022
        # batch may have been read out of either, so search the likely kind
        # first and the other one before giving up.
        kinds = (['si', 'body'] if src == 'pdf-si' else ['body', 'si'])
        body = ''
        found_in = ''
        matched_file = ''
        # 1. the cache this row says it was cut from, if it names one
        if quote and named:
            t, _fp = named_text(doi, src, named)
            if t and (quote in t or quote[:1500] in t):
                body, found_in = t, kinds[0]
        # 2. otherwise every cached copy of that DOI, best extraction first
        if not found_in:
            for k in kinds:
                key = (doi, k, quote[:200])
                if key not in cache:
                    # load_body_file walks every cached copy of that text and
                    # prefers the one that actually contains the quote, because
                    # the same file was extracted with different tools across
                    # rounds
                    cache[key] = load_body_file(doi, k,
                                                must_contain=quote[:200]) if doi \
                        else ('', '')
                t, matched = cache[key]
                if quote and t and (quote in t or quote[:1500] in t):
                    body, found_in = t, k
                    matched_file = matched
                    break
        else:
            matched_file = named
        if not found_in:
            body = cache.get((doi, kinds[0], quote[:200]), ('', ''))[0]
        cov = coverage(quote, body) if quote and body else 0.0
        entry = {'idx': i, 'doi': doi, 'cof_name': r.get('cof_name'), 'source': src,
                 'quote_from': origin, 'quote_len': len(quote),
                 'text_cached': bool(body), 'found_in': found_in,
                 'text_file': named or '', 'matched_file': matched_file,
                 'coverage': round(cov, 3)}
        if not quote:
            entry['status'] = 'no quote stored'
        elif not body:
            entry['status'] = 'paper text not on disk'
        elif found_in:
            entry['status'] = 'verbatim found'
        elif cov >= MIN_COVERAGE:
            # the paragraph is there but the stored string was cut or retyped,
            # e.g. the legacy 300-char traces quotes
            entry['status'] = 'partial match (coverage >= 0.8)'
        else:
            entry['status'] = 'quote not in cached text'
        counts.setdefault(src, {})
        counts[src][entry['status']] = counts[src].get(entry['status'], 0) + 1
        results.append(entry)
        if entry['status'] != 'verbatim found':
            entry['quote_head'] = quote[:180]
            exceptions.append(entry)
    found = sum(c.get('verbatim found', 0) for c in counts.values())
    partial = sum(c.get('partial match (coverage >= 0.8)', 0) for c in counts.values())
    # how much of the corpus states its own evidence file, and whether that file
    # is still where the index can find it - the naming contract made this
    # answerable per row instead of per guess
    where = {}
    for e in results:
        if e['status'] == 'verbatim found':
            where[e['found_in']] = where.get(e['found_in'], 0) + 1
        if e['status'] == 'no quote stored':
            # one DOI may back many rows; we only need to know whether re-running
            # the audit on it is even possible with the text we hold
            nq_cached[e['doi']] = nq_cached.get(e['doi'], False) or e['text_cached']
    named = [e for e in results if e['text_file']]
    provenance = {
        'rows_storing_text_file': len(named),
        'of_those_found_in_that_file': sum(1 for e in named if e['matched_file']),
        'matched_file_canonical': sum(1 for e in results if e['matched_file']
                                      and C.is_canonical(e['matched_file'])),
        'matched_total': sum(1 for e in results if e['matched_file']),
    }
    # Two tools both answer "how many rows store a quote" and disagree by design:
    # `rowdiff_backup.py` counts every row with a non-empty paper_evidence,
    # whatever its paper_match says, while this walk only opens the rows that
    # claim synthesis-verified - and a verified row can be matched from a batch
    # trace while storing nothing itself. Read separately, those two numbers look
    # like four lost quotes, so the arithmetic is stated here instead of being
    # re-derived by whoever notices the diff.
    qf = {}
    qf_ok = {}
    for e in results:
        k = e['quote_from'] or 'none'
        qf[k] = qf.get(k, 0) + 1
        if e['status'] == 'verbatim found':
            qf_ok[k] = qf_ok.get(k, 0) + 1
    quote_account = {
        'db_rows_storing_paper_evidence': sum(1 for r in rows if r.get('paper_evidence')),
        'verified_rows_quotable_from_db': qf.get('db', 0),
        'verified_rows_quotable_from_trace_only': qf.get('trace', 0),
        'verified_rows_with_no_quote_anywhere': qf.get('none', 0),
        'verbatim_found_of_db_quotes': qf_ok.get('db', 0),
        'verbatim_found_of_trace_quotes': qf_ok.get('trace', 0),
    }
    out = {'db': os.path.basename(DB),
           # the date the re-check RAN, not the date the checker was written: a
           # report that always says 2026-10-28 cannot tell a fresh verdict from a
           # copy of an old one, which is the exact failure `naming_regression.py`
           # was given a dated default path to prevent
           'checked_at': time.strftime('%Y-%m-%d %H:%M:%S'),
           'found_in': where, 'evidence_provenance': provenance,
           'quote_account': quote_account,
           'no_quote_dois': {'total': len(nq_cached),
                             'with_cached_text': sum(1 for v in nq_cached.values() if v)},
           'verified_rows': sum(sum(c.values()) for c in counts.values()),
           'verbatim_found': found, 'partial_match': partial,
           'by_source_status': counts, 'rows': results, 'exceptions': exceptions,
           # naming-aware view of the corpus: how many DOIs the loader can see
           # as article / SI text, from the names in cofnames.py
           'caches': T.summary() | {
               'paper_text_work': len(glob.glob(os.path.join(
                   ROOT, '工作_si_main', 'text_body', '*.txt'))),
               'si_text_work': len(glob.glob(os.path.join(
                   ROOT, '工作_si_main', 'text_si', '*.txt'))),
               'repo_layout_txt': len(glob.glob(os.path.join(
                   ROOT, '_repo', 'cof-smiles-cleaner', 'papers', '*.txt'))),
               'repo_si_text': len(glob.glob(os.path.join(
                   ROOT, '_repo', 'cof-smiles-cleaner', 'si_text', '*', '*.txt')))}}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f'verified rows {out["verified_rows"]} | verbatim {found} | partial {partial}')
    print('  evidence provenance', provenance)
    print('  quote account', quote_account)
    print('  matched in', where, '| no-quote DOIs', out['no_quote_dois'])
    for s in sorted(counts):
        print(f'  {s:10} {sum(counts[s].values()):4}  ' + '  '.join(
            f'{k}={v}' for k, v in sorted(counts[s].items())))
    print(f'wrote {OUT}')


if __name__ == '__main__':
    main()
