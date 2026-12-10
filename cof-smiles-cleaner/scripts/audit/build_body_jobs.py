# -*- coding: utf-8 -*-
"""Turn the body audit's auto rows into write jobs for apply_body_audit.py.

Only `auto` (the row's own name plus two or more of its conditions witnessed in
the same paragraph, temperature and time in one sentence) is packaged. `review`
and `fix` stay on the human list in 数据文件/_audit_body_candidates.json — the
candidate record does not carry a DOI, so it is read back off the DB row.

    python 工作_si_main/build_body_jobs.py
    AUDIT_CANDS=... AUDIT_JOBS_OUT=... python 工作_si_main/build_body_jobs.py
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANDS = os.environ.get('AUDIT_CANDS') or os.path.join(
    ROOT, '数据文件', '_audit_body_candidates.json')
OUT = os.environ.get('AUDIT_JOBS_OUT') or os.path.join(
    ROOT, '数据文件', '_audit_body_apply.json')
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
STATUSES = tuple(os.environ.get('AUDIT_STATUSES', 'auto').split(','))

cands = json.load(open(CANDS, encoding='utf-8'))
rows = json.load(open(DB, encoding='utf-8'))
rows = rows['data'] if isinstance(rows, dict) and 'data' in rows else rows

jobs, skipped = [], []
for idx, rec in sorted(cands.items(), key=lambda kv: int(kv[0])):
    if rec.get('status') not in STATUSES or not rec.get('quote'):
        continue
    i = int(idx)
    doi = (rows[i].get('paper_doi') or '').strip()
    if not doi:
        skipped.append((i, rows[i].get('cof_name'), 'row has no DOI to attach'))
        continue
    jobs.append({'idx': i, 'doi': doi, 'src': 'body', 'quote': rec['quote'],
                 'section': rec.get('section') or 'Experimental section'})
json.dump(jobs, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'{STATUSES} jobs: {len(jobs)} -> {OUT}')
for s in skipped:
    print('  skipped', s)
