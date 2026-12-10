# -*- coding: utf-8 -*-
"""Self-check for batch B (5 safes). Verifies json load, verbatim evidence quotes,
new_records ligand counts / single-ligand exemption, SMILES whitelist, status enum."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SAFES = [
    '10.1021_acs.chemmater.9b02718',
    '10.1021_jacs.9b07644',
    '10.1039_c7fd00051k',
    '10.1039_c5sc00894h',
    '10.1021_jacs.6b08377',
]
STATUS = {'SYNTHESIZED', 'CITED_ONLY', 'NOT_IN_PAPER'}


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


errors = []
rows = []
for safe in SAFES:
    bp = os.path.join(ROOT, 'briefs', safe + '.json')
    ep = os.path.join(ROOT, 'traces_SIM', safe, 'extract.json')
    brief = json.load(open(bp, encoding='utf-8'))
    ex = json.load(open(ep, encoding='utf-8'))          # 1) json loadable
    pe = norm(brief['paper_excerpt'])
    white = set(brief['known_monomers_from_figures'])

    # top level
    for k in ('doi', 'safe', 'paper_title_zh', 'review_paper', 'materials', 'revision_zh'):
        if k not in ex:
            errors.append('%s: missing top-level %s' % (safe, k))
    if ex.get('safe') != safe:
        errors.append('%s: safe mismatch' % safe)

    nsyn = 0
    nrec = 0
    for m in ex['materials']:
        name = m['material_name_in_paper']
        if m['status'] not in STATUS:
            errors.append('%s/%s: bad status' % (safe, name))
        if m['status'] == 'SYNTHESIZED':
            nsyn += 1

        # 2) verbatim quote (normalized whitespace substring)
        q = norm(m['evidence_quote'])
        if q not in pe:
            errors.append('%s/%s: evidence_quote NOT substring' % (safe, name))
        if not (120 <= len(q) <= 700):
            errors.append('%s/%s: quote length %d out of 120-700' % (safe, name, len(q)))

        # 4) smiles whitelist
        for mo in m['monomers']:
            if mo['smiles'] is not None and mo['smiles'] not in white:
                errors.append('%s/%s: monomer smiles not in whitelist (%s)' % (safe, name, mo['name']))

        # 5) new_records
        if m['status'] != 'SYNTHESIZED' and m['new_records']:
            errors.append('%s/%s: new_records on non-SYNTHESIZED' % (safe, name))
        if len(m['new_records']) > 1:
            errors.append('%s/%s: more than 1 new_record' % (safe, name))
        for r in m['new_records']:
            nrec += 1
            for k in ('name', 'ligands', 'conditions', 'evidence_quote', 'confidence', 'notes_zh'):
                if k not in r:
                    errors.append('%s/%s: new_record missing %s' % (safe, name, k))
            lig = r.get('ligands', [])
            distinct = {l.get('smiles') or l.get('name') for l in lig}
            exempt = ('single-ligand' in (m.get('notes_zh') or '')) or ('single-ligand' in (r.get('notes_zh') or ''))
            if len(lig) < 2 or len(distinct) < 2:
                if not exempt:
                    errors.append('%s/%s: new_record ligands<2 without single-ligand exemption' % (safe, name))
            for l in lig:
                if l.get('smiles') is not None and l['smiles'] not in white:
                    errors.append('%s/%s: ligand smiles not in whitelist (%s)' % (safe, name, l.get('name')))
            rq = norm(r['evidence_quote'])
            if rq not in pe:
                errors.append('%s/%s: new_record quote NOT substring' % (safe, name))

        # 6) amount placeholder consistency
        for mo in m['monomers']:
            if mo['amount'] is None:
                errors.append('%s/%s: monomer amount None (use "NA")' % (safe, name))

    rows.append((safe, len(ex['materials']), nsyn, nrec))

print('%-34s %6s %13s %11s' % ('safe', 'mats', 'SYNTHESIZED', 'new_records'))
total = [0, 0, 0]
for s, a, b_, c in rows:
    print('%-34s %6d %13d %11d' % (s, a, b_, c))
    total[0] += a; total[1] += b_; total[2] += c
print('%-34s %6d %13d %11d' % ('TOTAL', *total))
print()
if errors:
    print('FAIL (%d):' % len(errors))
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('PASS: json load OK; all evidence_quote verbatim substrings of paper_excerpt (120-700 chars); '
      'new_records ligands >=2 or single-ligand exemption; SMILES all from figure whitelist.')
