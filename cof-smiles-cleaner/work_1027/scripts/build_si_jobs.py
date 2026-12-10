# -*- coding: utf-8 -*-
"""Turn the SI probe's auto rows into write jobs for apply_body_audit.py.

Only `auto` (two or more of the row's own conditions witnessed in the same
sentence as its name, plus a ligand or an amount) is packaged; `review` and
`fix` stay on the human list in 数据文件/_si_probe_20261028.json.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.environ.get('SI_PROBE') or os.path.join(ROOT, '数据文件', '_si_probe_20261028.json')
OUT = os.environ.get('SI_JOBS') or os.path.join(ROOT, '数据文件', '_audit_si_apply.json')

probe = json.load(open(PROBE, encoding='utf-8'))
jobs = []
for idx, rec in sorted(probe.items(), key=lambda kv: int(kv[0])):
    if rec.get('si_status') != 'auto' or not rec.get('quote'):
        continue
    jobs.append({'idx': int(idx), 'doi': rec['doi'], 'src': 'si',
                 'quote': rec['quote'], 'section': rec.get('section') or 'Supporting Information'})
json.dump(jobs, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('si jobs', len(jobs), '->', OUT)
