# -*- coding: utf-8 -*-
"""Apply body-derived audit evidence to the DB.

Input: 数据文件/_audit_body_apply.json
    [{"idx": 12, "doi": "10.1039/...", "quote": "...", "section": "Experimental, Synthesis of X"}, ...]

Every quote must be found verbatim in the paper's own text (whitespace
squashed), reach coverage >= 0.8 and contain the row's COF name; otherwise the
row is rejected and reported. Default = dry run; --apply backs up then writes.

What gets written carries the name of the text cache the quote was matched in
(`paper_evidence.text_file`, always `<doi>__main|__SI[-n]__<tool>.txt`), so a
row states its own evidence chain: DOI -> article or SI -> extractor -> quote.
verify_evidence.py opens that file first.
"""
import json
import os
import re
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
from audit_body_candidates import clean  # same typographic normalisation as the matcher
import cli_help  # noqa: E402  (--help answers, never jobs)
import textindex as T  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
JOBS = os.environ.get('AUDIT_JOBS') or os.path.join(ROOT, '数据文件', '_audit_body_apply.json')
APPLY = '--apply' in sys.argv
ROUND = os.environ.get('AUDIT_ROUND', 'body_audit_20261027')


def squash(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def match_norm(s):
    """The one normalisation a quote is tested under: clean() then squash().

    Gate 1 and `verify_evidence.py` have to run the same function, or a stored
    quote that the writer accepted reads as `quote not in cached text` a week
    later. Ligatures are why this exists: `10.1039/c2cc33929c`'s cached text
    prints `esteriﬁcation` with U+FB01 and the writer folds it, so a checker
    that only squashed whitespace called 3 honest rows unverifiable.
    """
    return squash(clean(s or ''))


def coverage(q, hay):
    q, hay = squash(q).lower(), squash(hay).lower()
    if not q or not hay:
        return 0.0
    k = 60
    hit = tot = 0
    for i in range(0, max(1, len(q) - k + 1), k // 2):
        tot += 1
        if q[i:i + k] in hay:
            hit += 1
    return hit / tot if tot else 0.0


def body_candidates(stem, kind):
    """Cached text for one document, best extraction first (see textindex)."""
    return T.texts(stem, kind)


def load_body_file(doi, src='body', must_contain=''):
    """Same as load_body, but also says *which file* the text came from.

    Returns (squashed text, basename). The name is the point: a stored quote is
    only checkable later if the reader knows the exact cache it was cut from,
    and since 2026-10-28 that name carries the `__main` / `__SI` token, so the
    provenance of a quote is legible from the DB row alone.
    """
    stem = doi.replace('/', '_')
    cands = body_candidates(stem, T.SI if src == 'si' else T.MAIN)
    first = first_name = ''
    for p in cands:
        t = match_norm(open(p, encoding='utf-8', errors='ignore').read())
        if not first:
            first, first_name = t, os.path.basename(p)
        if not must_contain or must_contain in t:
            return t, os.path.basename(p)
    return first, first_name


def load_body(doi, src='body', must_contain=''):
    """Squashed text of one paper. With must_contain, return the first cache
    copy that actually holds that string (several rounds cached the same file
    with different extractors); without it, behaviour is unchanged.

    Which copy is the article and which is the SI is read off the name
    (`__main` / `__SI`), never off the folder or a bare `<doi>_mu.txt`.
    """
    return load_body_file(doi, src, must_contain)[0]


def main():
    cli_help.answer_if_help(__doc__)
    rows = json.load(open(DB, encoding='utf-8'))
    jobs = json.load(open(JOBS, encoding='utf-8'))
    plan, rejected = [], []
    cache = {}

    for job in jobs:
        idx = job['idx']
        r = rows[idx]
        doi = job.get('doi') or r.get('paper_doi') or ''
        src = job.get('src', 'body')
        key = (doi, src)
        if key not in cache:
            cache[key] = load_body_file(doi, src)
        body, text_file = cache[key]
        q = match_norm(job['quote'])
        name = (r.get('cof_name') or '').split(' (')[0].strip()
        if not body:
            rejected.append((idx, r.get('cof_name'), f'{src} text not found'))
            continue
        if len(q) < 80:
            rejected.append((idx, r.get('cof_name'), f'quote too short ({len(q)})'))
            continue
        if q not in body:
            rejected.append((idx, r.get('cof_name'), f'quote not verbatim in {src}'))
            continue
        if name and name.lower() not in q.lower():
            rejected.append((idx, r.get('cof_name'), 'COF name absent from quote'))
            continue
        cov = coverage(q, body)
        if cov < 0.8:
            rejected.append((idx, r.get('cof_name'), f'coverage {cov:.2f}'))
            continue
        delta = []
        if r.get('paper_doi') != doi:
            delta.append(f"doi {r.get('paper_doi')} -> {doi}")
            r['paper_doi'] = doi
        if r.get('paper_match') != 'synthesis-verified':
            delta.append(f"match {r.get('paper_match')} -> synthesis-verified")
        r['paper_match'] = 'synthesis-verified'
        r['paper_source'] = 'pdf-si' if src == 'si' else 'pdf-body'
        r['paper_evidence'] = {'quote': q, 'source': src, 'coverage': round(cov, 3),
                               'section': job.get('section', ''), 'round': ROUND,
                               # which text cache the quote was found verbatim in;
                               # the name itself says article or SI, so a reviewer
                               # needs nothing but this row to re-open the evidence
                               'text_file': text_file}
        if job.get('note'):
            notes = r.get('audit_notes') or ''
            r['audit_notes'] = (notes + '；' if notes else '') + job['note']
        plan.append((idx, r.get('cof_name'), doi, round(cov, 3), delta))

    print('\n===== UPDATES =====')
    for p in plan:
        print(f"  [{p[0]}] {p[1]}  <- {p[2]}  cov={p[3]}  {', '.join(p[4]) if p[4] else '(evidence only)'}")
    print(f"\ntotals: accepted={len(plan)} rejected={len(rejected)} rows={len(rows)}")

    if rejected:
        print('\n===== REJECTED =====')
        for idx, name, why in rejected:
            print(f'  [{idx}] {name}: {why}')

    if '--show-quotes' in sys.argv:
        print('\n===== QUOTES =====')
        for p in plan:
            print(f"  [{p[0]}] {p[1]}")
            print('    ' + rows[p[0]]['paper_evidence']['quote'][:600])

    if APPLY:
        stamp = time.strftime('%Y%m%d_%H%M%S')
        bak = DB + f'.bak_{stamp}'
        shutil.copy2(DB, bak)
        with open(DB, 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        print('BACKUP', bak)
        print('WROTE', DB)
    else:
        print('(dry run — nothing written)')


if __name__ == '__main__':
    main()
