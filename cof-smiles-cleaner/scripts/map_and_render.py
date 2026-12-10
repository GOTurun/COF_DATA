# -*- coding: utf-8 -*-
"""
map_and_render.py - build report assets.

1. name -> COF index: for every name in smiles_map.json, list the cof_name(s)
   whose ligands / solvents / catalyst reference it (cof_data.json has no DOI
   field, so cof_name is the only identifier).
2. structure diagrams: render every manually-built molecule
   (metal_complex_additions.json + rebuilt_templates.json) to structures/*.png
   with a manifest mapping file -> {name, smiles, formula, cofs}.

Run:  C:/ProgramData/Anaconda3/envs/tf_env/python.exe map_and_render.py
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
from rdkit import Chem, RDLogger
from rdkit.Chem import Draw, rdMolDescriptors

RDLogger.DisableLog('rdApp.*')

from add_smiles import find_named

BASE = os.path.dirname(os.path.abspath(__file__))
STRUCT_DIR = os.path.join(BASE, 'structures')


def build_cof_index():
    data = json.load(open(os.path.join(BASE, 'cof_data.json'), encoding='utf-8'))
    smap = json.load(open(os.path.join(BASE, 'smiles_map.json'), encoding='utf-8'))
    index = {name: set() for name in smap}
    for entry in data:
        cof = entry.get('cof_name') or '(unnamed)'
        for _role, name in find_named(entry):
            if name in index:
                index[name].add(cof)
    out = {name: sorted(cofs) for name, cofs in index.items()}
    json.dump(out, open(os.path.join(BASE, 'cof_index.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    n_used = sum(1 for v in out.values() if v)
    print('cof_index.json: %d names, %d appear in >=1 COF' % (len(out), n_used))
    return out


def safe_name(name, i):
    s = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')[:60]
    return '%02d_%s.png' % (i, s or 'mol')


def legend(name):
    # PIL default font is ASCII-only; drop non-ascii chars from the legend
    s = name.encode('ascii', 'ignore').decode('ascii')
    return s if len(s) <= 70 else s[:67] + '...'


def render(cof_index):
    os.makedirs(STRUCT_DIR, exist_ok=True)
    manifest = []
    sources = [
        ('manual-build', json.load(open(os.path.join(BASE, 'metal_complex_additions.json'), encoding='utf-8'))),
        ('template', json.load(open(os.path.join(BASE, 'rebuilt_templates.json'), encoding='utf-8'))),
    ]
    seen_smiles = set()
    i = 0
    for src, entries in sources:
        for name, smi in sorted(entries.items()):
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                print('SKIP (unparseable)', name[:60])
                continue
            if smi in seen_smiles:          # same molecule under several names
                for m in manifest:
                    if m['smiles'] == smi:
                        m['aliases'].append(name)
                        m['cofs'] = sorted(set(m['cofs'])
                                           | set(cof_index.get(name, [])))
                continue
            seen_smiles.add(smi)
            fname = safe_name(name, i)
            img = Draw.MolToImage(mol, size=(550, 550), legend=legend(name))
            img.save(os.path.join(STRUCT_DIR, fname))
            cofs = cof_index.get(name, [])
            manifest.append({
                'file': fname, 'source': src, 'name': name, 'aliases': [],
                'smiles': smi,
                'formula': rdMolDescriptors.CalcMolFormula(mol),
                'cofs': cofs,
            })
            i += 1
            if i % 20 == 0:
                print('  rendered %d' % i)
    json.dump(manifest, open(os.path.join(STRUCT_DIR, 'manifest.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('rendered %d structures -> structures/ (manifest.json written)' % i)


if __name__ == '__main__':
    idx = build_cof_index()
    render(idx)
