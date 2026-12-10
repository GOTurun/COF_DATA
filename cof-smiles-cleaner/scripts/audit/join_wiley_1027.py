# -*- coding: utf-8 -*-
"""Attach the two Wiley SIs (anie.201906890, chem.202000552) to the DB.

Si-only evidence: the article bodies stay paywalled, the SI does not.
Default = dry run; --apply makes a timestamped backup then writes.
"""
import json
import os
import re
import shutil
import sys
import time
import cli_help  # noqa: E402  (--help answers, never jobs)

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF'
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import textindex as T  # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
TXT = os.path.join(ROOT, '工作_si_main', 'text')
APPLY = '--apply' in sys.argv
cli_help.answer_if_help(__doc__)

PAPERS = {
    '10.1002/anie.201906890': (
        "Rational Design of Crystalline Covalent Organic Frameworks for Efficient CO2 Photoreduction with H2O",
        'Angewandte Chemie International Edition', 2019,
        '10.1002_anie.201906890_SI'),
    '10.1002/chem.202000552': (
        "Docking Site Modulation of Isostructural Covalent Organic Frameworks for CO2 Fixation",
        'Chemistry - A European Journal', 2020,
        '10.1002_chem.202000552_SI'),
}

# db_idx -> (doi, start marker, end marker)
JOBS = {
    127: ('10.1002/anie.201906890', 'Synthesis of TTCOF-Zn: A Pyrex tube', '81% based on TAPP-Zn.'),
    128: ('10.1002/anie.201906890', 'Synthesis of TTCOF-2H/Ni/Cu:', 'TAPP-Cu (14.8 mg, 0.02 mmol).'),
    129: ('10.1002/anie.201906890', 'Synthesis of TTCOF-2H/Ni/Cu:', 'TAPP-Cu (14.8 mg, 0.02 mmol).'),
    130: ('10.1002/anie.201906890', 'Synthesis of TTCOF-2H/Ni/Cu:', 'TAPP-Cu (14.8 mg, 0.02 mmol).'),
    385: ('10.1002/chem.202000552', 'Synthesis of OMe-TPBP-COF:', '86% yield).'),
    386: ('10.1002/chem.202000552', 'Synthesis of OMe-OH-TPBP-COF:', '84% yield).'),
    387: ('10.1002/chem.202000552', 'Synthesis of OH-TPBP-COF:', '80% yield).'),
}


def squash(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def coverage(q, hay):
    q, hay = squash(q), squash(hay)
    if not q or not hay:
        return 0.0
    k = 60
    hit = tot = 0
    for i in range(0, max(1, len(q) - k + 1), k // 2):
        tot += 1
        if q[i:i + k] in hay:
            hit += 1
    return hit / tot if tot else 0.0


rows = json.load(open(DB, encoding='utf-8'))
plan = []

for idx, (doi, a, b) in sorted(JOBS.items()):
    title, journal, year, safe = PAPERS[doi]
    flat = re.sub(r'\s+', ' ', T.read_texts(safe, T.SI, tool=('mu', 'docx')))
    i = flat.find(a)
    j = flat.find(b, i + len(a)) if i >= 0 else -1
    if i < 0 or j < 0:
        print(f"  !! marker not found for [{idx}] {rows[idx].get('cof_name')} (a={i}, b={j})")
        continue
    q = flat[i:j + len(b)].strip()
    cov = coverage(q, flat)
    r = rows[idx]
    delta = []
    if (r.get('paper_doi') or '') != doi:
        delta.append(f"doi {r.get('paper_doi')} -> {doi}")
        if r.get('paper_doi'):
            r.setdefault('paper_reports', []).append({
                'paper_doi': r.get('paper_doi'), 'paper_title': r.get('paper_title'),
                'paper_year': r.get('paper_year'), 'paper_journal': r.get('paper_journal'),
                'relation': 'prior-attribution',
                'note_zh': '原挂 DOI 移到此处，主归属改为报道该材料制备的文章',
            })
        r['paper_doi'] = doi
        r['paper_title'] = title
        r['paper_year'] = year
        r['paper_journal'] = journal
    if r.get('paper_match') != 'synthesis-verified':
        delta.append(f"match {r.get('paper_match')} -> synthesis-verified")
    r['paper_match'] = 'synthesis-verified'
    r['paper_source'] = 'pdf-si'
    r['paper_evidence'] = {'quote': q, 'source': 'SI', 'coverage': round(cov, 3),
                           'section': 'Supporting Information, Section 1.2 "Synthesis of COFs"',
                           'round': 'si_wiley_20261027'}
    plan.append((idx, r.get('cof_name'), doi, round(cov, 3), delta))

print('\n===== UPDATES =====')
for p in plan:
    print(f"  [{p[0]}] {p[1]}  <- {p[2]}  cov={p[3]}  {', '.join(p[4]) if p[4] else '(evidence only)'}")
print(f"\ntotals: updates={len(plan)} rows={len(rows)}")

if '--show-quotes' in sys.argv:
    print('\n===== QUOTES =====')
    for p in plan:
        print(f"  [{p[0]}] {p[1]}")
        print('    ' + rows[p[0]]['paper_evidence']['quote'][:700])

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
