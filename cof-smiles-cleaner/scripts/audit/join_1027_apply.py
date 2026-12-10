# -*- coding: utf-8 -*-
"""Join traces_20261027 into the COF DB.

Default = dry run (prints planned changes, writes nothing).
python join_1027_apply.py --apply   -> makes a timestamped backup then writes.

Evidence quotes come from a PyMuPDF re-extraction of the article (the
`<doi>__main__mu.txt` cache, found through textindex.py) sliced between
verbatim markers, which avoids the two-column interleaving of the ghostscript
txtwrite output.
"""
import glob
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
TR = os.path.join(ROOT, '工作_si_main', 'traces_20261027')
APPLY = '--apply' in sys.argv
cli_help.answer_if_help(__doc__)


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


META = {
    '10.1038/nchem.695': ("Lewis acid-catalysed formation of two-dimensional phthalocyanine covalent organic frameworks", 'Nature Chemistry', 2010),
    '10.1039/c2ce26371h': ("Star-shaped two-dimensional covalent organic frameworks", 'CrystEngComm', 2013),
    '10.1039/c3sc52034j': ("Large pore donor-acceptor covalent organic frameworks", 'Chemical Science', 2013),
    '10.1039/c2ce26487k': ("Targeted synthesis of a mesoporous triptycene-derived covalent organic framework", 'CrystEngComm', 2013),
    '10.1039/c3ce41091a': ("Synthesis of a phthalocyanine 2D covalent organic framework", 'CrystEngComm', 2013),
    '10.1039/c4ce00369a': ("A novel azobenzene covalent organic framework", 'CrystEngComm', 2014),
    '10.1021/jacs.5b03553': ("Creation of Superheterojunction Polymers via Direct Polycondensation: Segregated and Bicontinuous Donor-Acceptor pi-Columnar Arrays in Covalent Organic Frameworks", 'Journal of the American Chemical Society', 2015),
    '10.1021/jacs.1c13012': ("Piperazine-Linked Covalent Organic Frameworks with High Electrical Conductivity", 'Journal of the American Chemical Society', 2022),
    '10.1038/s41467-018-04979-y': ("Topochemical conversion of an imine- into a thiazole-linked covalent organic framework", 'Nature Communications', 2018),
    '10.1002/adma.201201185': ("An Ambipolar Conducting Covalent Organic Framework with Self-Sorted and Periodic Electron Donor/Acceptor Ordering", 'Advanced Materials', 2012),
}

ATTACH = {
    '10.1002_adma.201201185': {'2D D-A COF': 36},
    '10.1021_jacs.5b03553': {'DCuPc-APyrDI-COF': 1004, 'DNiPc-APyrDI-COF': 1005,
                             'DCuPc-ANDI-COF': 1006, 'DNiPc-ANDI-COF': 1007,
                             'DCuPc-APDI-COF': 1008, 'DZnPc-APDI-COF': 1009},
    '10.1039_c2ce26371h': {'Star-COF-1': 1336, 'Star-COF-2': 1337, 'Star-COF-3': 1338},
    '10.1039_c2ce26487k': {'TDCOF-5': 1339},
    '10.1039_c3ce41091a': {'CoPc-BPDA COF': 1346},
    '10.1039_c3sc52034j': {'D_TP-A_NDI-COF': 1351, 'D_TP-A_PyrDI-COF': 1352},
    '10.1039_c4ce00369a': {'Azo-COF': 1361},
    '10.1038_nchem.695': {'Pc-PBBA COF': 1256},
    '10.1021_jacs.1c13012': {'NiPc-NH-CoPcF8 COF': 2938, 'NiPc-NH-CuPcF8 COF': 2939},
    '10.1038_s41467-018-04979-y': {'TTT-COF': 1294, 'PBT-COF': 1295},
}

# material whose SI sentence says "synthesized as previously described":
# the recipe belongs to the cited earlier paper, not to this one
NO_NEW_ROWS = {
    '10.1038_s41467-018-04979-y': 'TTI-COF and PBI-COF were only quoted as "synthesized as previously described"',
}

SKIP = {
    '10.1039_c7cc05172g': 'not a COF paper (Ni3N/NC, NiO/NC electrocatalyst)',
    '10.1039_d1nr05758h': 'no synthesis paragraph in body; procedures only in unavailable ESI',
    '10.1021_jacs.0c03691': 'body defers all conditions to SI; no verbatim synthesis paragraph',
}

# (safe, material) -> (corpus, start marker, end marker); corpus body|si
SLICE = {
    ('10.1039_c2ce26371h', 'Star-COF-1'): ('body', 'The polycondensation reaction of HPCT', 'heated at 120 uC for 7 days.'),
    ('10.1039_c2ce26371h', 'Star-COF-2'): ('body', 'The polycondensation reaction of HPCT', 'heated at 120 uC for 7 days.'),
    ('10.1039_c2ce26371h', 'Star-COF-3'): ('body', 'The polycondensation reaction of HPCT', 'heated at 120 uC for 7 days.'),
    ('10.1039_c3ce41091a', 'CoPc-BPDA COF'): ('body', 'The CoPc-BPDA COF was synthesized', 'at 120 uC for 72 h'),
    ('10.1039_c3sc52034j', 'D_TP-A_NDI-COF'): ('body', 'In a typical protocol, a mixture of monomers', 'with the highest crystallinity'),
    ('10.1039_c3sc52034j', 'D_TP-A_PyrDI-COF'): ('body', 'In a typical protocol, a mixture of monomers', 'DMAc/o-DCB (1 : 1 by volume)'),
    ('10.1038_s41467-018-04979-y', 'TTT-COF'): ('body', 'Triazine triphenyl thiazole COF (TTT-COF)', 'at 150 °C under high vacuum.'),
    ('10.1038_s41467-018-04979-y', 'PBT-COF'): ('body', 'Triazine triphenyl thiazole COF (TTT-COF)', 'at 150 °C under high vacuum.'),
    ('10.1021_jacs.5b03553', 'DCuPc-APyrDI-COF'): ('body', 'A typical protocol is as follows', 'kept at 120 °C for 3 or 7 days.'),
    ('10.1021_jacs.5b03553', 'DNiPc-APyrDI-COF'): ('body', 'A typical protocol is as follows', 'kept at 120 °C for 3 or 7 days.'),
    ('10.1021_jacs.5b03553', 'DCuPc-ANDI-COF'): ('body', 'A typical protocol is as follows', 'kept at 120 °C for 3 or 7 days.'),
    ('10.1021_jacs.5b03553', 'DNiPc-ANDI-COF'): ('body', 'A typical protocol is as follows', 'kept at 120 °C for 3 or 7 days.'),
    ('10.1021_jacs.5b03553', 'DCuPc-APDI-COF'): ('body', 'A typical protocol is as follows', 'kept at 120 °C for 3 or 7 days.'),
    ('10.1021_jacs.5b03553', 'DZnPc-APDI-COF'): ('body', 'A typical protocol is as follows', 'kept at 120 °C for 3 or 7 days.'),
    ('10.1038_nchem.695', 'Pc-PBBA COF'): ('body', 'Pc-PBBA COF. Phthalocyanine acetonide 4', 'again recovered by'),
    ('10.1039_c2ce26487k', 'TDCOF-5'): ('body', 'The synthesis of TDCOF-5 was performed', 'for 5 days at 120 uC'),
    ('10.1039_c4ce00369a', 'Azo-COF'): ('body', 'The typical experi-', 'in 64.5% yield.'),
    ('10.1021_jacs.1c13012', 'NiPc-NH-CoPcF8 COF'): ('si', 'Synthesis of NiPc-NH-CoPcF', 'heated in an oven at 120 °C for 5 days'),
    ('10.1021_jacs.1c13012', 'NiPc-NH-CuPcF8 COF'): ('si', 'Synthesis of NiPc-NH-CuPcF', 'as monomer with a yield of 81%'),
    ('10.1002_adma.201201185', '2D D-A COF'): ('si', '2D D-A COF.', '92% yield'),
}

SECTION = {
    '10.1039_c2ce26371h': 'Main text, synthesis paragraph ("A typical protocol is shown as follows")',
    '10.1039_c3ce41091a': 'Main text, paragraph describing the solvothermal polycondensation',
    '10.1039_c3sc52034j': 'Results and discussion, "COF synthesis and characterization" (typical protocol + solvent screening)',
    '10.1038_s41467-018-04979-y': 'Methods, "Synthesis" (imine-to-thiazole conversion)',
    '10.1021_jacs.5b03553': 'Body text, "A typical protocol is as follows" (Section 2.1)',
    '10.1038_nchem.695': "Methods, paragraph 'Pc-PBBA COF'",
    '10.1039_c2ce26487k': 'Main text, opening synthesis paragraph',
    '10.1039_c4ce00369a': 'Main text, "The typical experimental procedure is as follows"',
}

# corrections to numbers already in the DB that contradict the verbatim paragraph
FIX = [
    (1346, 'time', {'value': 72, 'unit': 'h'},
     '库中原为 74 h，正文 Methods 段逐字为 "at 120 uC for 72 h"，改为 72 h'),
]

# stale conflict reports that only recorded formatting differences
DROP_REPORTS = [1336, 1338]

# caveats attached to rows whose numbers need a word of explanation
NOTES = {
    1294: '正文 Methods 为两段升温：155 °C 保持 3 h 后升至 350 °C 保持 3 h；此处 temperature/time 记的是成环段 350 °C/3 h',
    1295: '正文 Methods 为两段升温：155 °C 保持 3 h 后升至 350 °C 保持 3 h；此处 temperature/time 记的是成环段 350 °C/3 h',
    1351: '溶剂取正文筛选结论：DMF/mesitylene (1/1) 结晶度最高；正文典型步骤只写 "monomers and solvent"，投料量在 ESI',
    1352: '溶剂取正文筛选结论：DMAc/o-DCB (1/1) 结晶度最高；正文典型步骤只写 "monomers and solvent"，投料量在 ESI',
}


def read(p):
    if not os.path.exists(p):
        return ''
    return open(p, encoding='utf-8', errors='ignore').read()


def slice_quote(safe, name, clean_body, clean_si):
    spec = SLICE.get((safe, name))
    if not spec:
        return None, None
    corpus, a, b = spec
    text = clean_body if corpus == 'body' else clean_si
    if not text:
        return None, None
    # markers often span line breaks in the layout extraction
    flat = re.sub(r'\s+', ' ', text)
    a, b = re.sub(r'\s+', ' ', a), re.sub(r'\s+', ' ', b)
    i = flat.find(a)
    if i < 0:
        return None, None
    j = flat.find(b, i + len(a))
    if j < 0:
        return None, None
    return flat[i:j + len(b)].strip(), ('body' if corpus == 'body' else 'SI')


rows = json.load(open(DB, encoding='utf-8'))
changes = []
new_rows = []

for p in sorted(glob.glob(os.path.join(TR, '*', 'extract.json'))):
    d = json.load(open(p, encoding='utf-8'))
    safe, doi = d['safe'], d['doi']

    if safe in SKIP:
        print(f"SKIP PAPER {safe}: {SKIP[safe]}")
        continue

    clean_body = T.read_texts(doi, T.MAIN, tool=('mu', 'docx'))
    clean_si = '\n' + T.read_texts(doi, T.SI, tool=('mu', 'docx'))
    raw_body = T.read_texts(doi, T.MAIN, tool='layout')
    raw_si = '\n' + T.read_texts(doi, T.SI, tool='layout')

    title, journal, year = META.get(doi, (None, None, None))
    for m in d['materials']:
        if m.get('status') != 'SYNTHESIZED':
            continue
        name = m['material_name_in_paper']
        # trace names carry a parenthetical reading note; the DB key is the bare name
        key = name.split(' (')[0].strip()
        q, csrc = slice_quote(safe, key, clean_body, clean_si)
        if q is None:
            q = m.get('evidence_quote') or ''
            csrc = None
        cb = max(coverage(q, clean_body), coverage(q, raw_body))
        cs = max(coverage(q, clean_si), coverage(q, raw_si))
        cov, src = (cb, 'body') if cb >= cs else (cs, 'SI')
        if cov < 0.8:
            print(f"  !! LOW COVERAGE {safe} / {name} {cov:.2f} — skipped")
            continue
        cond = m.get('conditions') or {}
        has_t = bool((cond.get('temperature') or {}).get('value'))
        has_s = bool(cond.get('solvents'))
        has_time = bool((cond.get('time') or {}).get('value'))
        idx = m.get('db_idx')
        if idx is None:
            idx = ATTACH.get(safe, {}).get(key)
        if idx is not None:
            r = rows[idx]
            delta = []
            if (r.get('paper_doi') or '') != doi:
                delta.append(f"doi {r.get('paper_doi')} -> {doi}")
                if r.get('paper_doi'):
                    r.setdefault('paper_reports', []).append({
                        'paper_doi': r.get('paper_doi'),
                        'paper_title': r.get('paper_title'),
                        'paper_year': r.get('paper_year'),
                        'paper_journal': r.get('paper_journal'),
                        'relation': 'prior-attribution',
                        'note_zh': '原挂 DOI 移到此处，主归属改为报道该材料制备的文章',
                    })
                r['paper_doi'] = doi
                r['paper_title'] = title
                r['paper_year'] = year
                r['paper_journal'] = journal
            r['paper_match'] = 'synthesis-verified'
            r['paper_source'] = 'pdf-si' if src == 'SI' else 'pdf'
            r['paper_evidence'] = {'quote': q, 'source': src,
                                   'coverage': round(cov, 3),
                                   'section': SECTION.get(safe, m.get('evidence_section')),
                                   'round': 'traces_20261027'}
            sc = r.setdefault('synthesis_conditions', {})
            if not sc.get('solvents') and has_s:
                sc['solvents'] = cond['solvents']; delta.append('fill solvents')
            if not (sc.get('temperature') or {}).get('value') and has_t:
                sc['temperature'] = cond['temperature']; delta.append('fill T')
            if not (sc.get('time') or {}).get('value') and has_time:
                sc['time'] = cond['time']; delta.append('fill t')
            if not sc.get('catalyst') and cond.get('catalyst'):
                sc['catalyst'] = cond['catalyst']; delta.append('fill catalyst')
            if not sc.get('method') and cond.get('method'):
                sc['method'] = cond['method']; delta.append('fill method')
            changes.append((idx, r.get('cof_name'), safe, delta))
        else:
            why = NO_NEW_ROWS.get(safe)
            if why:
                print(f"  -- no new row for {name} ({safe}): {why}")
                continue
            if not (has_s and has_t and has_time):
                print(f"  -- NEW but under-specified, skipped: {name} ({safe})")
                continue
            new_rows.append({
                'cof_name': key,
                'ligands': [{'name': x.get('name'), 'amount': x.get('amount'),
                             'molar_ratio': x.get('molar_ratio'), 'smiles': None}
                            for x in (m.get('monomers') or [])],
                'synthesis_conditions': {
                    'solvents': cond.get('solvents') or [],
                    'temperature': cond.get('temperature'),
                    'time': cond.get('time'),
                    'catalyst': cond.get('catalyst'),
                    'method': cond.get('method'),
                },
                'pxrd_data': {},
                'paper_doi': doi, 'paper_title': title,
                'paper_year': year, 'paper_journal': journal,
                'paper_match': 'synthesis-verified',
                'paper_source': 'pdf-si' if src == 'SI' else 'pdf',
                'paper_evidence': {'quote': q, 'source': src, 'coverage': round(cov, 3),
                                   'section': SECTION.get(safe, m.get('evidence_section')),
                                   'round': 'traces_20261027'},
            })

fixes = []
for idx, key, val, note in FIX:
    r = rows[idx]
    sc = r.setdefault('synthesis_conditions', {})
    old = sc.get(key)
    if old == val:
        continue
    sc[key] = val
    notes = r.setdefault('audit_notes', '')
    r['audit_notes'] = (notes + '；' if notes else '') + f'2026-10-27 {note}'
    fixes.append((idx, r.get('cof_name'), key, old, val))

dropped = []
for idx in DROP_REPORTS:
    r = rows[idx]
    keep = [x for x in (r.get('paper_reports') or [])
            if not (x.get('paper_doi') == '10.1039/c2ce26371h'
                    and x.get('relation') == 'recipe-conflict')]
    if keep != (r.get('paper_reports') or []):
        r['paper_reports'] = keep
        notes = r.get('audit_notes') or ''
        r['audit_notes'] = (notes + '；' if notes else '') + \
            '2026-10-27 原 recipe-conflict 记录经核对只是溶剂写法差异（分列 vs 合写），已撤销'
        dropped.append(idx)

noted = []
for idx, note in NOTES.items():
    r = rows[idx]
    old = r.get('audit_notes') or ''
    if '2026-10-27 ' + note in old:
        continue
    r['audit_notes'] = (old + '；' if old else '') + '2026-10-27 ' + note
    noted.append(idx)

print('\n===== UPDATES =====')
for c in changes:
    print(f"  [{c[0]}] {c[1]}  <- {c[2]}  {', '.join(c[3]) if c[3] else '(evidence only)'}")
if '--show-quotes' in sys.argv:
    print('\n===== QUOTES =====')
    for c in changes:
        ev = rows[c[0]]['paper_evidence']
        print(f"  [{c[0]}] {c[1]}  cov={ev['coverage']} src={ev['source']}")
        print('    ' + ev['quote'][:600].replace('\n', ' '))
print('\n===== FIXES =====')
for f in fixes:
    print(f"  [{f[0]}] {f[1]}  {f[2]}: {f[3]} -> {f[4]}")
print('\n===== DROPPED STALE REPORTS =====')
for i in dropped:
    print(f"  [{i}] {rows[i].get('cof_name')}")
print('\n===== NEW ROWS =====')
for n in new_rows:
    print(f"  {n['cof_name']}  <- {n['paper_doi']}  ligands={len(n['ligands'])}")

print(f"\ntotals: updates={len(changes)} fixes={len(fixes)} new={len(new_rows)} "
      f"rows_before={len(rows)} rows_after={len(rows) + len(new_rows)}")

if APPLY:
    stamp = time.strftime('%Y%m%d_%H%M%S')
    bak = DB + f'.bak_{stamp}'
    shutil.copy2(DB, bak)
    rows.extend(new_rows)
    with open(DB, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print('BACKUP', bak)
    print('WROTE', DB)
else:
    print('(dry run — nothing written)')
