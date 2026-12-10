# -*- coding: utf-8 -*-
"""Dry-run join of traces_20261027 -> DB. No writes."""
import glob
import json
import os
import re

ROOT = r'C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF'
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
TXT = os.path.join(ROOT, '工作_si_main', 'text')
TR = os.path.join(ROOT, '工作_si_main', 'traces_20261027')

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import textindex as T  # noqa: E402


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


def norm_name(s):
    s = (s or '').lower()
    s = re.sub(r'[^a-z0-9]', '', s)
    return s


rows = json.load(open(DB, encoding='utf-8'))

for p in sorted(glob.glob(os.path.join(TR, '*', 'extract.json'))):
    d = json.load(open(p, encoding='utf-8'))
    safe, doi = d['safe'], d.get('doi') or d['safe']
    # the layout dumps this round was built on, found by name instead of by
    # string-concatenating an extension onto the DOI
    body = T.read_texts(doi, T.MAIN, tool='layout')
    si = T.read_texts(doi, T.SI)
    print('=' * 70)
    print(safe, '| body', len(body), '| si', len(si))
    for m in d['materials']:
        q = m.get('evidence_quote') or ''
        cb, cs = coverage(q, body), coverage(q, si)
        best = max(cb, cs)
        src = 'body' if cb >= cs else 'SI'
        nn = norm_name(m['material_name_in_paper'])
        dups = [i for i, r in enumerate(rows)
                if norm_name(r.get('cof_name')) and
                (norm_name(r.get('cof_name')) == nn or
                 (len(nn) > 6 and nn in norm_name(r.get('cof_name'))))]
        print(f"  {m.get('status'):12s} {str(m['material_name_in_paper'])[:38]:38s} "
              f"cov={best:.2f}({src}) dup={dups[:3]}")
