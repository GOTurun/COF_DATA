# -*- coding: utf-8 -*-
"""
resolve_metal_complexes.py - hand-curated resolution of the metal-complex nulls.

Maps each DB name to (free-base SMILES or direct SMILES, metal) and
metallates via RDKit where needed, then merges into smiles_map.json.

Run:  C:/ProgramData/Anaconda3/envs/tf_env/python.exe resolve_metal_complexes.py
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')
from rdkit import Chem

# ---------------- free bases resolved earlier (PubChem/Cactus) ----------------
fb = json.load(open('freebase_results.json', encoding='utf-8'))
f16 = json.load(open('f16pc_result.json', encoding='utf-8'))
rebuilt = json.load(open('rebuilt_templates.json', encoding='utf-8'))

# TAPP (verified good) is the atom-level template; the PubChem records for
# the other families were broken (N-aryl porphyrin isomer / substituents on
# inner-ring Pc nitrogen / wrong compound) and are rebuilt programmatically
# in build_complexes.py from TAPP / the CAS-verified CuPcF16.
TAPP = fb['tetrakis(4-aminophenyl)porphyrin']
TFPP = rebuilt['TFPP']
TPP_OH = rebuilt['TPP_OH']
TBPP = rebuilt['TBPP']
TPP_P = rebuilt['TPP_P']
HYDRAZIDE = rebuilt['HYDRAZIDE']
OH8PC = rebuilt['OH8PC']
COOH8PC = rebuilt['COOH8PC']
NH2PC = rebuilt['NH2PC_4']
DAPP = f16['5,15-bis(4-aminophenyl)-10,20-diphenylporphyrin']
CU_F16PC = f16['14916-87-1']   # CAS -> CuPcF16 (ion-pair form, Cu2+)


def metallate(freebase_smiles, symbol, charge=2):
    """Deprotonate the two macrocycle N-H, append [M+n] component."""
    mol = Chem.MolFromSmiles(freebase_smiles)
    if mol is None:
        return None
    rw = Chem.RWMol(mol)
    inner = [a for a in rw.GetAtoms()
             if a.GetSymbol() == 'N' and a.GetIsAromatic()
             and len(a.GetNeighbors()) == 2]
    # 4 = porphyrin macrocycle N; 8 = phthalocyanine (4 pyrrolic + 4 aza).
    # Only the H-bearing N get deprotonated below, so both families work.
    if len(inner) not in (4, 8):
        return None
    h_total = sum(a.GetTotalNumHs() for a in inner)
    if h_total not in (2, 3):
        return None
    deprot = 0
    for a in inner:
        if a.GetTotalNumHs() >= 1 and deprot < 2:
            a.SetNumExplicitHs(a.GetTotalNumHs() - 1)
            a.SetNoImplicit(True)
            a.SetFormalCharge(-1)
            deprot += 1
    if deprot != 2:
        return None
    out = Chem.MolToSmiles(rw) + '.[%s+%s]' % (symbol, '+' * (charge - 1))
    return out if Chem.MolFromSmiles(out) is not None else None


def swap_metal(complex_smiles, new_symbol):
    """Swap the metal cation in an ion-pair complex SMILES (Cu->Co/Ni...)."""
    mol = Chem.MolFromSmiles(complex_smiles)
    if mol is None:
        return None
    rw = Chem.RWMol(mol)
    metals = {'Cu', 'Ni', 'Co', 'Zn', 'Fe', 'Pd', 'Pt', 'Mn'}
    swapped = 0
    for a in rw.GetAtoms():
        if a.GetSymbol() in metals and not a.GetNeighbors():
            a.SetAtomicNum({'Cu': 29, 'Ni': 28, 'Co': 27, 'Zn': 30,
                            'Fe': 26, 'Pd': 46, 'Pt': 78, 'Mn': 25}[new_symbol])
            swapped += 1
    if swapped != 1:
        return None
    out = Chem.MolToSmiles(rw)
    return out if Chem.MolFromSmiles(out) is not None else None


def protonate_freebase(complex_smiles):
    """From an ion-pair MPc, drop the metal and protonate [N-] -> [nH]."""
    mol = Chem.MolFromSmiles(complex_smiles)
    if mol is None:
        return None
    rw = Chem.RWMol(mol)
    metals = {'Cu', 'Ni', 'Co', 'Zn', 'Fe'}
    for a in list(rw.GetAtoms()):
        if a.GetSymbol() in metals and not a.GetNeighbors():
            rw.RemoveAtom(a.GetIdx())
    for a in rw.GetAtoms():
        if a.GetSymbol() == 'N' and a.GetFormalCharge() == -1:
            a.SetFormalCharge(0)
            a.SetNumExplicitHs(1)
    out = Chem.MolToSmiles(rw)
    return out if Chem.MolFromSmiles(out) is not None else None


# ---------------- direct SMILES for simple salts / molecules ----------------
DIRECT = {
    'CHCl3': 'ClC(Cl)Cl',
    'Aqueous Cs2CO3': 'C(=O)([O-])[O-].[Cs+].[Cs+]',
    'Cs2CO3': 'C(=O)([O-])[O-].[Cs+].[Cs+]',
    '1 M zinc acetate solution': 'CC(=O)[O-].CC(=O)[O-].[Zn+2]',
    'Zinc acetate dihydrate (Zn(OAc)2 · 2H2O)':
        'CC(=O)[O-].CC(=O)[O-].[Zn+2].O.O',
    'Fe(OTf)2 (Iron(II) trifluoromethanesulfonate)':
        '[Fe+2].OS(=O)(=O)C(F)(F)F.OS(=O)(=O)C(F)(F)F',
    'Scandium(III) trifluoromethanesulfonate (Sc(OTf)3)':
        '[Sc+3].OS(=O)(=O)C(F)(F)F.OS(=O)(=O)C(F)(F)F.OS(=O)(=O)C(F)(F)F',
    'Cobaltocene ([Co(η5C5H5)2])':
        '[CH-]1C=CC=C1.[CH-]1C=CC=C1.[Co+2]',
    'PolarClean (PCI)': 'COC(=O)C(C)CCC(=O)N(C)C',
}

# ---------------- name -> (base, metal) mapping for this DB ----------------
TASKS = {
    # H2P family (paper typo "tetraphenylamino" = tetra(p-aminophenyl), i.e. TAPP)
    'H2P (Free-base 5,10,15,20-tetrakis(p-tetraphenylamino) porphyrin)':
        ('fb', TAPP, None),
    'Copper 5,10,15,20-tetrakis(p-tetraphenylamino)porphyrin (CuP)':
        ('fb', TAPP, 'Cu'),
    'nickel 5,10,15,20-tetrakis(p-tetraphenylamino)porphyrin':
        ('fb', TAPP, 'Ni'),
    'cobalt 5,10,15,20-tetrakis(p-tetraphenylamino)porphyrin':
        ('fb', TAPP, 'Co'),
    'iron 5,10,15,20-tetrakis(p-tetraphenylamino)porphyrin':
        ('fb', TAPP, 'Fe'),
    '5,10,15,20-(tetra-4-aminophenyl)-porphyrin (Por)': ('fb', TAPP, None),
    'TAPP (aminophenyl porphyrin)': ('fb', TAPP, None),
    # TAPP name variants whose PubChem lookups returned a broken record
    # (unbracketed nH + porphyrinogen-type sp3 meso CH2 -- unparseable, and
    # the metal variants got the same non-metallated garbage).
    'TAPP': ('fb', TAPP, None),
    'TAPP(H2)': ('fb', TAPP, None),
    'TAPP-2H': ('fb', TAPP, None),
    'TAPP(Co)': ('fb', TAPP, 'Co'),
    'TAPP(Cu)': ('fb', TAPP, 'Cu'),
    'TAPP(Ni)': ('fb', TAPP, 'Ni'),
    '5,10,15,20-tetrakis(4-aminophenyl)porphyrin': ('fb', TAPP, None),
    '5, 10, 15, 20-tetrakis(4-aminophenyl)-21H,23H-porphine (TAPP)':
        ('fb', TAPP, None),
    '5,10,15,20-Tetrakis(4-aminophenyl)-21H,23H-porphyrin (TAPP)':
        ('fb', TAPP, None),
    '5,10,15,20-Tetrakis(4-aminophenyl)porphyrin (1)': ('fb', TAPP, None),
    '5,10,15,20-Tetrakis(4-aminophenyl)porphyrin (TAP)': ('fb', TAPP, None),
    '5,10,15,20-tetrakis(4-aminophenyl)-21H,23H-porphine (TAPP)':
        ('fb', TAPP, None),
    '5,10,15,20-tetrakis(4-aminophenyl)porphyrin (H2TAP)': ('fb', TAPP, None),
    '5,10,15,20-tetrakis(4-aminophenyl)porphyrin (TAPP)': ('fb', TAPP, None),
    '5,10,15,20-tetrakis(4-aminophenyl)porphyrin (TTAP)': ('fb', TAPP, None),
    '5,10,15,20-tetrakis(4-aminophenyl)porphyrin (Tph)': ('fb', TAPP, None),
    '5,10,15,20-tetrakis[(4-aminophenyl)porphyrin': ('fb', TAPP, None),
    'Tetrakis(4-aminophenyl)porphyrin (TAPP)': ('fb', TAPP, None),
    'tetra(4-aminophenyl)porphyrin (TAPP)': ('fb', TAPP, None),
    'tetra(p-amino-phenyl)porphyrin (TAPP)': ('fb', TAPP, None),
    'tetra-(4-aminophenyl)porphyrin (TAPP)': ('fb', TAPP, None),
    'tetrakis(p-aminophenyl)porphyrin (TAPP)': ('fb', TAPP, None),
    # aldehyde porphyrins ("benzaldehyde porphyrin" = tetrakis(4-formylphenyl))
    'p-Por-CHO (5,10,15,20-Tetrakis(4-benzaldehyde)porphyrin)':
        ('fb', TFPP, None),
    'p-Por-CHO (5,10,15,20-Tetrakis(4-benzaldhyde)porphyrin)':
        ('fb', TFPP, None),
    '5,10,15,20-tetrakis(4-benzaldehyde)porphyrin': ('fb', TFPP, None),
    '[5,10,15,20-tetrakis(4-benzaldehyde)porphyrin]copper (p-CuPor-CHO)':
        ('fb', TFPP, 'Cu'),
    'Tph (Porphyrin tetra-aldehyde)': ('fb', TFPP, None),
    # broken PubChem records found in the full-map audit: a bare neutral [Zn]
    # component next to an un-metallated free base, and a radical-heavy
    # C20H10N4 fragment for what is just TAPP.
    'zinc 5,10,15,20-tetra(4-formylphenyl) porphyrin (Zn-TFPP)':
        ('fb', TFPP, 'Zn'),
    "4,4',4',4''-(porphyrin-5,10,15,20-tetrayl) tetraaniline (Por monomer)":
        ('fb', TAPP, None),
    # functionalised porphyrins
    'Tetraphenol-porphyrin (TPP-OH4, visualized)': ('fb', TPP_OH, None),
    'tetra(p-boronic acid-phenyl)porphyrin (TBPP)': ('fb', TBPP, None),
    '5,10,15,20-tetrakis[p-phenylphosphonic acid]porphyrin':
        ('fb', TPP_P, None),
    'Cobalt meso-tetra(4-hydrazidocarbonylphenyl) porphyrin (CoPor)':
        ('fb', HYDRAZIDE, 'Co'),
    'Nickel meso-tetra(4-hydrazidocarbonylphenyl) porphyrin (NiPor)':
        ('fb', HYDRAZIDE, 'Ni'),
    'Copper meso-tetra(4-hydrazidocarbonylphenyl) porphyrin (CuPor)':
        ('fb', HYDRAZIDE, 'Cu'),
    'CuDAPP (5,15-di(4-aminophenty)-10,20-diphentyporphyrin copper)':
        ('fb', DAPP, 'Cu'),
    # phthalocyanines
    'Zn octahydroxyphthalocyanine 5': ('fb', OH8PC, 'Zn'),
    '(2,3,9,10,16,17,23,24-octahydroxyphthalocyaninato)nickel(II) ([OH]8PcNi)':
        ('fb', OH8PC, 'Ni'),
    '[OH]8PcCo': ('fb', OH8PC, 'Co'),
    '(OH)8PcCo': ('fb', OH8PC, 'Co'),
    '[OH]8PcCu': ('fb', OH8PC, 'Cu'),
    '[OH]8PcZn': ('fb', OH8PC, 'Zn'),
    '4-Aminophthalocyanine nickel (PcNi(NH2)4)': ('fb', NH2PC, 'Ni'),
    'Fe-OCAP (2,3,9,10,16,17,23,24–octacarboxyphthalocyaninato iron)':
        ('fb', COOH8PC, 'Fe'),
    # F16 phthalocyanines from CAS-resolved CuPcF16
    'CuPcF16': ('direct', CU_F16PC, None),
    'NiPcF16': ('swap', CU_F16PC, 'Ni'),
    'CoPcF16': ('swap', CU_F16PC, 'Co'),
    'CoPc (Co-hexadecafluorophthalocyanine)': ('swap', CU_F16PC, 'Co'),
    'H2PcF16': ('protonate', CU_F16PC, None),
}


def main():
    smap = json.load(open('smiles_map.json', encoding='utf-8'))
    added = {}
    for name, (kind, base, metal) in TASKS.items():
        smi = None
        if kind == 'direct':
            smi = base
        elif kind == 'swap':
            smi = swap_metal(base, metal)
        elif kind == 'protonate':
            smi = protonate_freebase(base)
        elif kind == 'fb':
            smi = base if metal is None else metallate(base, metal)
        if smi and Chem.MolFromSmiles(smi) is not None:
            smap[name] = smi
            added[name] = smi
            print('OK   %-72s -> %s' % (name[:72], smi[:55]))
        else:
            print('FAIL %-72s' % name[:72])

    for name, smi in DIRECT.items():
        if Chem.MolFromSmiles(smi) is not None:
            smap[name] = smi
            added[name] = smi
            print('OK   %-72s -> %s' % (name[:72], smi[:55]))

    json.dump(smap, open('smiles_map.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    json.dump(added, open('metal_complex_additions.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\nadded %d entries (all RDKit-validated)' % len(added))


if __name__ == '__main__':
    main()
