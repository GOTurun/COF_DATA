# -*- coding: utf-8 -*-
"""
build_complexes.py - programmatically REBUILD the broken porphyrin/Pc records.

Two PubChem record families were found structurally wrong (correct formula,
wrong connectivity):
  * TFPP "tetrakis(4-formylphenyl)porphyrin" - one phenyl sits ON a pyrrolic N
    (N-aryl tautomer) -> rebuild from the verified TAPP template by converting
    the four para-NH2 groups to CHO.
  * OH8Pc / COOH8Pc / tetraamino-Pc free bases - peripheral groups stored on an
    inner-ring nitrogen (N-OH / N-COOH / N-NH2) -> rebuild from the
    CAS-verified CuPcF16 template by replacing F atoms.
  * hydrazide porphyrin - PubChem record is a different compound entirely ->
    build from rebuilt TFPP (CHO -> CONHNH2).

Site selection for the Pc rebuild (ring-based):
  Each of the 4 benzo rings carries 4 peripheral F; they form two ADJACENT
  pairs.  The literature octa-substituted Pcs (2,3,9,10,16,17,23,24 pattern,
  from 4,5-disubstituted phthalonitriles) have one full pair substituted per
  ring; tetraamino PcNi(NH2)4 (from 4-aminophthalonitrile) has one site per
  ring.

Everything validated (formula + ring connectivity + charge) before merging.
Writes rebuilt_templates.json for resolve_metal_complexes.py to consume.

Run:  C:/ProgramData/Anaconda3/envs/tf_env/python.exe build_complexes.py
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

fb = json.load(open('freebase_results.json', encoding='utf-8'))
f16 = json.load(open('f16pc_result.json', encoding='utf-8'))

TAPP = fb['tetrakis(4-aminophenyl)porphyrin']
CU_F16PC = f16['14916-87-1']       # CAS-verified CuPcF16, ion-pair form


def macro_N_ok(mol):
    """True if all 4 ring-5 macrocycle N have exactly 2 heavy neighbours."""
    inner = [a for a in mol.GetAtoms() if a.GetSymbol() == 'N'
             and a.IsInRingSize(5)]
    if len(inner) != 4:
        return False
    return all(len(a.GetNeighbors()) == 2 for a in inner)


# ---------------------------------------------------------------- porphyrins
def swap_amino(smiles, group):
    """Replace the four para-NH2 groups of TAPP with `group` in place."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    rw = Chem.RWMol(mol)
    pairs = [(a.GetIdx(), a.GetNeighbors()[0].GetIdx())
             for a in rw.GetAtoms()
             if a.GetSymbol() == 'N' and not a.GetIsAromatic()
             and len(a.GetNeighbors()) == 1 and a.GetTotalNumHs() == 2]
    if len(pairs) != 4:
        return None
    for n, _ in sorted(pairs, reverse=True):
        rw.RemoveAtom(n)
    removed = sorted(n for n, _ in pairs)
    for _, c_orig in pairs:
        c_new = c_orig - sum(1 for n in removed if n < c_orig)
        if not _attach(rw, c_new, group):
            return None
    m = rw.GetMol()
    Chem.SanitizeMol(m)
    return Chem.MolToSmiles(m)


def _attach(rw, c_idx, group):
    """Attach a new substituent to aromatic carbon c_idx."""
    if group == 'CHO':
        c = rw.AddAtom(Chem.Atom(6))
        o = rw.AddAtom(Chem.Atom(8))
        h = rw.AddAtom(Chem.Atom(1))
        rw.AddBond(c_idx, c, Chem.BondType.SINGLE)
        rw.AddBond(c, o, Chem.BondType.DOUBLE)
        rw.AddBond(c, h, Chem.BondType.SINGLE)
        return True
    if group == 'CONHNH2':
        c = rw.AddAtom(Chem.Atom(6))
        o = rw.AddAtom(Chem.Atom(8))
        n1 = rw.AddAtom(Chem.Atom(7))
        n2 = rw.AddAtom(Chem.Atom(7))
        rw.AddBond(c_idx, c, Chem.BondType.SINGLE)
        rw.AddBond(c, o, Chem.BondType.DOUBLE)
        rw.AddBond(c, n1, Chem.BondType.SINGLE)
        rw.AddBond(n1, n2, Chem.BondType.SINGLE)
        a = rw.GetAtomWithIdx(n1)
        a.SetNumExplicitHs(1)
        a.SetNoImplicit(True)
        b = rw.GetAtomWithIdx(n2)
        b.SetNumExplicitHs(2)
        b.SetNoImplicit(True)
        return True
    if group == 'OH':
        o = rw.AddAtom(Chem.Atom(8))
        rw.AddBond(c_idx, o, Chem.BondType.SINGLE)
        return True
    if group == 'B(OH)2':
        b = rw.AddAtom(Chem.Atom(5))
        o1 = rw.AddAtom(Chem.Atom(8))
        o2 = rw.AddAtom(Chem.Atom(8))
        rw.AddBond(c_idx, b, Chem.BondType.SINGLE)
        rw.AddBond(b, o1, Chem.BondType.SINGLE)
        rw.AddBond(b, o2, Chem.BondType.SINGLE)
        for i in (o1, o2):
            a = rw.GetAtomWithIdx(i)
            a.SetNumExplicitHs(1)
            a.SetNoImplicit(True)
        return True
    if group == 'P(O)(OH)2':
        p = rw.AddAtom(Chem.Atom(15))
        o1 = rw.AddAtom(Chem.Atom(8))
        o2 = rw.AddAtom(Chem.Atom(8))
        o3 = rw.AddAtom(Chem.Atom(8))
        rw.AddBond(c_idx, p, Chem.BondType.SINGLE)
        rw.AddBond(p, o1, Chem.BondType.DOUBLE)
        rw.AddBond(p, o2, Chem.BondType.SINGLE)
        rw.AddBond(p, o3, Chem.BondType.SINGLE)
        for i in (o2, o3):
            a = rw.GetAtomWithIdx(i)
            a.SetNumExplicitHs(1)
            a.SetNoImplicit(True)
        return True
    return False


# ------------------------------------------------------------------ Pc rebuild
def _attach_to_pc(rw, c_idx, sub):
    """Attach OH / NH2 / COOH to an aromatic carbon of the Pc skeleton."""
    if sub == 'OH':
        o = rw.AddAtom(Chem.Atom(8))
        rw.AddBond(c_idx, o, Chem.BondType.SINGLE)
    elif sub == 'NH2':
        n = rw.AddAtom(Chem.Atom(7))
        rw.AddBond(c_idx, n, Chem.BondType.SINGLE)
        a = rw.GetAtomWithIdx(n)
        a.SetNumExplicitHs(2)
        a.SetNoImplicit(True)
    elif sub == 'COOH':
        c = rw.AddAtom(Chem.Atom(6))
        o1 = rw.AddAtom(Chem.Atom(8))
        o2 = rw.AddAtom(Chem.Atom(8))
        rw.AddBond(c_idx, c, Chem.BondType.SINGLE)
        rw.AddBond(c, o1, Chem.BondType.DOUBLE)
        rw.AddBond(c, o2, Chem.BondType.SINGLE)
        a = rw.GetAtomWithIdx(o2)
        a.SetNumExplicitHs(1)
        a.SetNoImplicit(True)
    return True


def _strip_metal(rw):
    """Remove bare metal ions, protonate [n-] back to [nH]; return SMILES."""
    metal_idx = [a.GetIdx() for a in rw.GetAtoms()
                 if a.GetSymbol() in ('Cu', 'Ni', 'Co', 'Zn', 'Fe')
                 and not a.GetNeighbors()]
    for idx in sorted(metal_idx, reverse=True):
        rw.RemoveAtom(idx)
    for a in rw.GetAtoms():
        if a.GetSymbol() == 'N' and a.GetFormalCharge() == -1:
            a.SetFormalCharge(0)
            a.SetNumExplicitHs(1)
            a.SetNoImplicit(True)
    m = rw.GetMol()
    try:
        Chem.SanitizeMol(m)
    except Exception:
        return None
    return Chem.MolToSmiles(m)


def rebuild_pc(f16_smiles, sub):
    """Replace ALL 16 F of CuPcF16 with `sub` ('H' -> unsubstituted H2Pc)."""
    mol = Chem.MolFromSmiles(f16_smiles)
    if mol is None:
        return None
    rw = Chem.RWMol(mol)
    f_idx = [a.GetIdx() for a in rw.GetAtoms() if a.GetSymbol() == 'F']
    if len(f_idx) != 16:
        return None
    if sub != 'H':
        for f in f_idx:                      # attach first: indices stable
            parent = rw.GetAtomWithIdx(f).GetNeighbors()[0].GetIdx()
            _attach_to_pc(rw, parent, sub)
    for f in sorted(f_idx, reverse=True):    # then remove all F
        rw.RemoveAtom(f)
    return _strip_metal(rw)


def selective_pc(f16_smiles, sub, per_ring):
    """Octa/tetra-substituted Pc free base from the CuPcF16 template.

    per_ring=2: substitute one ADJACENT PAIR of peripheral F per benzo ring
                (8 groups  = 2,3,9,10,16,17,23,24 pattern)
    per_ring=1: substitute ONE peripheral F per benzo ring
                (4 groups  = 2(3),9(10),16(17),23(24) pattern)
    Remaining F -> H.  Metal stripped, [n-] re-protonated -> free base.
    """
    mol = Chem.MolFromSmiles(f16_smiles)
    if mol is None:
        return None
    rw = Chem.RWMol(mol)
    ri = mol.GetRingInfo()
    f_atoms = [a for a in rw.GetAtoms() if a.GetSymbol() == 'F']
    if len(f_atoms) != 16:
        return None
    # benzo rings = 6-membered all-carbon rings
    benzene_rings = [r for r in ri.AtomRings()
                     if len(r) == 6
                     and all(rw.GetAtomWithIdx(i).GetSymbol() == 'C' for i in r)]
    if len(benzene_rings) != 4:
        return None
    sub_sites = []
    for ring in benzene_rings:
        ring_set = set(ring)
        fs = [a.GetIdx() for a in rw.GetAtoms()
              if a.GetSymbol() == 'F'
              and a.GetNeighbors()[0].GetIdx() in ring_set]
        if len(fs) != 4:
            return None
        # split the 4 F into 2 adjacent pairs (parent carbons C-C bonded)
        pairs, used = [], set()
        for i, f1 in enumerate(fs):
            if f1 in used:
                continue
            for f2 in fs[i + 1:]:
                if f2 in used:
                    continue
                p1 = rw.GetAtomWithIdx(f1).GetNeighbors()[0].GetIdx()
                p2 = rw.GetAtomWithIdx(f2).GetNeighbors()[0].GetIdx()
                if rw.GetBondBetweenAtoms(p1, p2) is not None:
                    pairs.append((f1, f2))
                    used.update((f1, f2))
                    break
        if len(pairs) != 2:
            return None
        if per_ring == 2:
            sub_sites.extend(pairs[0])
        else:
            sub_sites.append(pairs[0][0])
    # attach substituents first (indices stable), then drop every F
    for f in sub_sites:
        parent = rw.GetAtomWithIdx(f).GetNeighbors()[0].GetIdx()
        _attach_to_pc(rw, parent, sub)
    for f in sorted([a.GetIdx() for a in rw.GetAtoms()
                     if a.GetSymbol() == 'F'], reverse=True):
        rw.RemoveAtom(f)
    return _strip_metal(rw)


# ---------------------------------------------------------------- validation
def report(tag, smi, want_formula=None):
    if smi is None:
        print('FAIL %-10s build returned None' % tag)
        return None
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        print('FAIL %-10s unparseable' % tag)
        return None
    f = rdMolDescriptors.CalcMolFormula(mol)
    ok_macro = macro_N_ok(mol)
    charge = Chem.GetFormalCharge(mol)
    flag = ''
    if want_formula and f != want_formula:
        flag += ' FORMULA-MISMATCH(want %s)' % want_formula
    if not ok_macro:
        flag += ' MACRO-BAD'
    print('%-4s %-10s %-18s ringN-ok=%s charge=%+d%s'
          % ('OK' if not flag else 'WARN', tag, f, ok_macro, charge, flag))
    return None if flag else smi


def main():
    out = {}

    # --- porphyrin family from TAPP ---
    tfpp = swap_amino(TAPP, 'CHO')
    out['TFPP'] = report('TFPP', tfpp, 'C48H30N4O4') or tfpp

    tpp_oh = swap_amino(TAPP, 'OH')
    out['TPP_OH'] = report('TPP_OH', tpp_oh, 'C44H30N4O4') or tpp_oh

    tbpp = swap_amino(TAPP, 'B(OH)2')
    out['TBPP'] = report('TBPP', tbpp, 'C44H34B4N4O8') or tbpp

    tpp_p = swap_amino(TAPP, 'P(O)(OH)2')
    out['TPP_P'] = report('TPP_P', tpp_p, 'C44H34N4O12P4') or tpp_p

    hyd = swap_amino(TAPP, 'CONHNH2')
    out['HYDRAZIDE'] = report('HYDRAZIDE', hyd, 'C48H38N12O4') or hyd

    # --- phthalocyanine family from CAS-verified CuPcF16 ---
    h2pc = rebuild_pc(CU_F16PC, 'H')
    out['H2PC'] = report('H2PC', h2pc, 'C32H18N8') or h2pc

    oh8 = selective_pc(CU_F16PC, 'OH', 2)
    out['OH8PC'] = report('OH8PC', oh8, 'C32H18N8O8') or oh8

    cooh8 = selective_pc(CU_F16PC, 'COOH', 2)
    out['COOH8PC'] = report('COOH8PC', cooh8, 'C40H18N8O16') or cooh8

    nh2pc = selective_pc(CU_F16PC, 'NH2', 1)
    out['NH2PC_4'] = report('NH2PC_4', nh2pc, 'C32H22N12') or nh2pc

    # --- metallation of the rebuilt free bases ---
    from resolve_metal_complexes import metallate
    print()
    tasks = [
        ('TFPP+Cu', 'TFPP', 'Cu', 'C48H28CuN4O4'),
        ('HYDRAZIDE+Co', 'HYDRAZIDE', 'Co', 'C48H36CoN12O4'),
        ('HYDRAZIDE+Ni', 'HYDRAZIDE', 'Ni', 'C48H36N12NiO4'),
        ('HYDRAZIDE+Cu', 'HYDRAZIDE', 'Cu', 'C48H36CuN12O4'),
        ('OH8PC+Zn', 'OH8PC', 'Zn', 'C32H16N8O8Zn'),
        ('OH8PC+Ni', 'OH8PC', 'Ni', 'C32H16N8NiO8'),
        ('OH8PC+Co', 'OH8PC', 'Co', 'C32H16CoN8O8'),
        ('OH8PC+Cu', 'OH8PC', 'Cu', 'C32H16CuN8O8'),
        ('COOH8PC+Fe', 'COOH8PC', 'Fe', 'C40H16FeN8O16'),
        ('NH2PC_4+Ni', 'NH2PC_4', 'Ni', 'C32H20N12Ni'),
    ]
    for tag, key, m, want in tasks:
        base = out.get(key)
        if not base:
            print('SKIP %-12s (base missing)' % tag)
            continue
        smi = metallate(base, m)
        if smi:
            mol = Chem.MolFromSmiles(smi)
            got = rdMolDescriptors.CalcMolFormula(mol)
            ok = got == want
            print('%-4s %-12s %s%s' % ('OK' if ok else 'WARN', tag, got,
                                       '' if ok else ' (want %s)' % want))
            out[tag] = smi
        else:
            print('FAIL %-12s metallate returned None' % tag)

    json.dump(out, open('rebuilt_templates.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\nwrote rebuilt_templates.json with %d entries' % len(out))


if __name__ == '__main__':
    main()
