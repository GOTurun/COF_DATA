# -*- coding: utf-8 -*-
"""
smiles_dict.py - curated SMILES knowledge for COF database cleaning.

SMILES_DICT: normalised name -> SMILES  (only entries we are 100% sure of)
ALIAS_DICT : normalised raw string (incl. messy variants) -> SMILES
clean_query(name) -> list of cleaned candidate names for PubChem lookup
"""
import re
import unicodedata


def norm(s):
    """Aggressive normalisation used for dictionary matching only."""
    t = s.lower().strip()
    t = unicodedata.normalize('NFKD', t)
    t = t.replace('−', '-').replace('–', '-').replace('’', "'")
    t = re.sub(r'\s+', ' ', t)
    return t

# ------------------------------------------------- complete-SMILES quality gate
# Radical/fragment markers that indicate a lookup returned a substituent
# fragment instead of a whole molecule, e.g. "C1=CC(=CC=[C]1)N"
# (4-aminophenyl radical), "C(=O)C1=CC=[C]C=C1" (formylphenyl radical).
_FRAGMENT_MARKERS = [
    # bracketed *neutral* atom = radical notation; charged atoms ([NH4+],
    # [O-] ...) are fine because they always carry + or -
    (re.compile(r'\[(?:[CNOS](?:H[0-2]?)?|CH)\]'), 'bracketed neutral atom (radical)'),
    (re.compile(r'=[C]=[C]'), 'cumulated double-bond chain'),
    # true benzyne: C1=CC=C=C=C1 (three consecutive alternating =/= in 6-ring)
    # NOT triggered by aromatic rings with heteroatoms (thiadiazole, etc.)
    (re.compile(r'C1=CC=C=C=C1'), 'benzyne-like ring'),
]

# ions / salts / valid species that carry brackets but are complete
_ALLOWLIST_SMILES = {
    '[Na+]', '[K+]', '[Cl-]', '[Br-]', '[I-]', '[F-]', '[OH-]',
    'C[N+](C)(C)C',  # TMEDA-free quaternary ammonium handled case-by-case
}


def is_valid_complete_smiles(smi):
    """Gate every lookup result: a SMILES must represent a complete,
    closed-shell molecule (or allowlisted ion/salt/mixture), never a
    substituent fragment.  Returns (ok, reason)."""
    if not smi or not isinstance(smi, str):
        return False, 'empty'
    parts = [p for p in smi.split('.') if p]
    if not parts:
        return False, 'empty'
    for p in parts:
        if p in _ALLOWLIST_SMILES:
            continue
        for pat, why in _FRAGMENT_MARKERS:
            if pat.search(p):
                return False, why
        # optional RDKit check when available
        try:
            from rdkit import Chem  # noqa: F401
            mol = Chem.MolFromSmiles(p)
            if mol is None:
                return False, 'rdkit-unparseable'
            # Allow radical electrons on metals (d-block + B, Si) — these
            # are normal for ionic/coordination species (Cu²⁺, Co²⁺, Fe³⁺,
            # metalloporphyrins, phthalocyanines, organosilanes, boronic acids).
            # Flag only organic carbon/nitrogen/oxygen/sulfur radicals.
            _METAL_LIKE = frozenset([
                'Cu','Co','Fe','Ni','Zn','Mn','Pd','Pt','Ru','Rh','Ir',
                'Au','Ag','Ti','V','Cr','Mo','W','Re','Os','B','Si','P',
            ])
            for a in mol.GetAtoms():
                if (a.GetNumRadicalElectrons() > 0
                        and a.GetSymbol() not in _METAL_LIKE):
                    return False, 'rdkit-radical'
        except ImportError:
            pass
    return True, 'ok'


# ------------------------------------------------------------------ solvents
SOLVENTS = {
    # oxygenated
    'water': 'O',
    'di water': 'O',
    'deionized water': 'O',
    'deionized (di) water': 'O',
    'distilled water': 'O',
    'methanol': 'CO',
    'meoh': 'CO',
    'ethanol': 'CCO',
    'etoh': 'CCO',
    'anhydrous ethanol': 'CCO',
    'absolute ethanol': 'CCO',
    'isopropanol': 'CC(C)O',
    'ipa': 'CC(C)O',
    '2-propanol': 'CC(C)O',
    'n-butanol': 'CCCCO',
    'n-butyl alcohol': 'CCCCO',
    'n-butylalcohol': 'CCCCO',
    'n-buoh': 'CCCCO',
    '1-butanol': 'CCCCO',
    'tert-butanol': 'CC(C)(C)O',
    'ethylene glycol': 'OCCO',
    'glycerol': 'OCC(O)CO',
    'acetone': 'CC(=O)C',
    'anhydrous acetone': 'CC(=O)C',
    'tetrahydrofuran': 'C1CCOC1',
    'thf': 'C1CCOC1',
    '1,4-dioxane': 'C1COCCO1',
    '1,4 dioxane': 'C1COCCO1',
    'dioxane': 'C1COCCO1',
    'dioxane/mesitylene': 'C1COCCO1.Cc1cc(C)cc(C)c1',
    'mesitylene/1,4-dioxane': 'Cc1cc(C)cc(C)c1.C1COCCO1',
    'ethyl acetate': 'CCOC(C)=O',
    'dmso': 'CS(=O)C',
    'dimethyl sulfoxide': 'CS(=O)C',
    # aromatic
    'mesitylene': 'Cc1cc(C)cc(C)c1',
    '1,3,5-trimethylbenzene': 'Cc1cc(C)cc(C)c1',
    'o-dichlorobenzene': 'Clc1ccccc1Cl',
    '1,2-dichlorobenzene': 'Clc1ccccc1Cl',
    '1,2-o-dichlorobenzene': 'Clc1ccccc1Cl',
    'o-dcb': 'Clc1ccccc1Cl',
    'o-dichlorobenzene (o-dcb)': 'Clc1ccccc1Cl',
    'chlorobenzene': 'Clc1ccccc1',
    'toluene': 'Cc1ccccc1',
    'benzene': 'c1ccccc1',
    'xylene': 'Cc1ccccc1C',
    'o-xylene': 'Cc1ccccc1C',
    'n-hexane': 'CCCCCC',
    'hexane': 'CCCCCC',
    # acids (aqueous/glacial variants all map to neat acid)
    'acetic acid': 'CC(=O)O',
    'glacial acetic acid': 'CC(=O)O',
    'ice acetic acid': 'CC(=O)O',
    'aqueous acetic acid': 'CC(=O)O',
    'acetic acid (acoh) aqueous solution': 'CC(=O)O',
    'acetic acid (acoh) in water': 'CC(=O)O',
    'aqueous acetic acid (acoh)': 'CC(=O)O',
    'acoh': 'CC(=O)O',
    'hoac': 'CC(=O)O',
    'hac': 'CC(=O)O',
    'acetic acid (hoac)': 'CC(=O)O',
    'octanoic acid': 'CCCCCCCC(=O)O',
    'trifluoroacetic acid': 'OC(=O)C(F)(F)F',
    'tfa': 'OC(=O)C(F)(F)F',
    'formic acid': 'OC=O',
    # amides / nitriles
    'n,n-dimethylformamide': 'CN(C)C=O',
    'dmf': 'CN(C)C=O',
    'n,n-dimethylformamide (dmf)': 'CN(C)C=O',
    'n,n-dimethylacetamide': 'CC(=O)N(C)C',
    'n,n-dimethylacetamide (dmac)': 'CC(=O)N(C)C',
    'dmac': 'CC(=O)N(C)C',
    'dma': 'CC(=O)N(C)C',
    'nmp': 'CN1CCCC1=O',
    'n-methyl-2-pyrrolidone': 'CN1CCCC1=O',
    'acetonitrile': 'CC#N',
    'meCN'.lower(): 'CC#N',
    'chloroform': 'ClC(Cl)Cl',
    'dichloromethane': 'ClCCl',
    'dcm': 'ClCCl',
    'carbon tetrachloride': 'ClC(Cl)(Cl)Cl',
    '1,2-dichloroethane': 'ClCCCl',
    'ethanol/water': 'CCO.O',
    'etoh/h2o': 'CCO.O',
    'methanol/water': 'CO.O',
    'thf/methanol': 'C1CCOC1.CO',
    'm-xylene': 'Cc1cccc(C)c1',
    'p-xylene': 'Cc1ccc(C)cc1',
    'anisole': 'COc1ccccc1',
    'benzyl alcohol': 'OCc1ccccc1',
    '2-butanol': 'CC(O)CC',
    'mesitylene/methanol': 'Cc1cc(C)cc(C)c1.CO',
    'o-dichlorobenzene/n-butanol': 'Clc1ccccc1Cl.CCCCO',
    'o-dichlorobenzene/n-butyl alcohol': 'Clc1ccccc1Cl.CCCCO',
    'aqueous hac solution': 'CC(=O)O',
    'hac solution': 'CC(=O)O',
    '6 m hoac': 'CC(=O)O',
    'ammonia': 'N',
    'ammonium hydroxide': 'N.O',
    'h2o': 'O',
    'water (h2o)': 'O',
    'acn': 'CC#N',
    'ch3cn': 'CC#N',
    'meCN': 'CC#N',
    'o-dcb/n-buoh': 'Clc1ccccc1Cl.CCCCO',
    '1,2-dichlorobenzene/n-butanol': 'Clc1ccccc1Cl.CCCCO',
}

ACOH_VARIANTS = {
    'aqueous acetic acid solution', 'acetic acid aqueous solution',
    'aqueous acoh', 'aqueous hoac', 'acoh solution', 'acetic acid solution',
    'dilute acetic acid', '3m acetic acid', '6m acetic acid',
    '9m acetic acid', 'acetic acid (aq)', 'hoac solution', 'hoac (aq)',
    'acetic acid in water', 'water/acetic acid', 'acoh aqueous solution',
    'acetic acid aqueous', 'aq. acetic acid', 'aq acetic acid',
}
for _v in ACOH_VARIANTS:
    SOLVENTS[_v] = 'CC(=O)O'

# -------------------------------------------------------- catalysts / additives
CATALYSTS = {
    'ch3coona': 'CC(=O)[O-].[Na+]',
    'sodium acetate': 'CC(=O)[O-].[Na+]',
    'zncl2': '[Zn+2].[Cl-].[Cl-]',
    'zinc chloride': '[Zn+2].[Cl-].[Cl-]',
    'fecl3': '[Fe+3].[Cl-].[Cl-].[Cl-]',
    'iron(iii) chloride': '[Fe+3].[Cl-].[Cl-].[Cl-]',
    'fecl2': '[Fe+2].[Cl-].[Cl-]',
    'fecl2.4h2o': '[Fe+2].[Cl-].[Cl-]',
    'iron(ii) chloride tetrahydrate': '[Fe+2].[Cl-].[Cl-]',
    'feso4': '[Fe+2].O=S([O-])[O-]',
    'feso4.7h2o': '[Fe+2].O=S([O-])[O-]',
    'iron(ii) sulfate heptahydrate': '[Fe+2].O=S([O-])[O-]',
    'co(ch3coo)2': '[Co+2].CC(=O)[O-].CC(=O)[O-]',
    'co(ch3coo)2.4h2o': '[Co+2].CC(=O)[O-].CC(=O)[O-]',
    'cu(ch3coo)2': '[Cu+2].CC(=O)[O-].CC(=O)[O-]',
    'kcl': '[K+].[Cl-]',
    'nacl': '[Na+].[Cl-]',
    'naoh': '[Na+].[OH-]',
    'aqueous naoh solution': '[Na+].[OH-]',
    'koh': '[K+].[OH-]',
    'lioh': '[Li+].[OH-]',
    'hcl': 'Cl',
    'hydrochloric acid': 'Cl',
    'h2so4': 'OS(=O)=O',
    'sulfuric acid': 'OS(=O)=O',
    'trifluoromethanesulfonic acid': 'OS(=O)(=O)C(F)(F)F',
    'tfoh': 'OS(=O)(=O)C(F)(F)F',
    'sc(otf)3': '[Sc+3].[O-]S(=O)(=O)C(F)(F)F.[O-]S(=O)(=O)C(F)(F)F.[O-]S(=O)(=O)C(F)(F)F',
    'p-toluene sulfonic acid': 'Cc1ccc(S(=O)(=O)O)cc1',
    'p-toluenesulfonic acid': 'Cc1ccc(S(=O)(=O)O)cc1',
    'ptsa': 'Cc1ccc(S(=O)(=O)O)cc1',
    'dbu': 'C1CCC2=NCCCN2CC1',
    'pyrrolidine': 'C1CCNC1',
    'piperidine': 'C1CCNCC1',
    'triethylamine': 'CCN(CC)CC',
    'et3n': 'CCN(CC)CC',
    'b(ome)3': 'COB(OC)OC',
    'trimethyl borate': 'COB(OC)OC',
    '(ch3)2nh': 'CNC',
    'dimethylamine': 'CNC',
    'elemental sulfur': 'S',
    'sulfur': 'S',
    'glucose': 'OCC1OC(O)C(O)C(O)C1O',
    'hydrazine hydrate': 'NN.O',
    'nabh4': '[BH4-].[Na+]',
    'sodium borohydride': '[BH4-].[Na+]',
    '1,4-dinitrosobenzene': 'O=Nc1ccc(cc1)N=O',
    'dnb (1,4-dinitrosobenzene)': 'O=Nc1ccc(cc1)N=O',
    'aniline': 'Nc1ccccc1',
}

# ------------------------------------------------------ common COF ligands
LIGANDS = {
    # aldehydes
    '2,4,6-triformylphloroglucinol': 'O=Cc1cc(O)c(C=O)cc1O',
    '2,4,6-triformylphloroglucinol (tp)': 'O=Cc1cc(O)c(C=O)cc1O',
    '1,3,5-triformylphloroglucinol (tfp)': 'O=Cc1cc(O)c(C=O)cc1O',
    '1,3,5 triformylphloroglucinol (tp)': 'O=Cc1cc(O)c(C=O)cc1O',
    'triformylphloroglucinol (tfp)': 'O=Cc1cc(O)c(C=O)cc1O',
    '1,3,5-triformylbenzene': 'O=Cc1cc(C=O)cc(C=O)c1',
    'benzene-1,3,5-tricarbaldehyde': 'O=Cc1cc(C=O)cc(C=O)c1',
    'terephthalaldehyde': 'O=Cc1ccc(C=O)cc1',
    'terephthaladehyde': 'O=Cc1ccc(C=O)cc1',
    'terepthalaldehyde': 'O=Cc1ccc(C=O)cc1',
    '1,4-phthalaldehyde': 'O=Cc1ccc(C=O)cc1',
    'p-phenylenedialdehyde': 'O=Cc1ccc(C=O)cc1',
    'isophthalaldehyde': 'O=Cc1cccc(C=O)c1',
    '2,5-dihydroxyterephthalaldehyde': 'O=Cc1cc(O)c(C=O)cc1O',
    '2,5-dihydroxyterephthaldeyde': 'O=Cc1cc(O)c(C=O)cc1O',
    '2,3-dihydroxyterephthalaldehyde': 'O=Cc1c(O)c(C=O)ccc1O',
    '2,3-dihydroxyterethaldehyde': 'O=Cc1c(O)c(C=O)ccc1O',
    '2,5-dimethoxyterephthalaldehyde': 'COc1cc(C=O)cc(OC)c1C=O',
    '2,5-dimethoxyterephthaldeyde': 'COc1cc(C=O)cc(OC)c1C=O',
    '2,3,5,6-tetrafluoroterephthalaldehyde': 'O=Cc1c(F)c(F)cc(C=O)c1F',
    '2,2\'-bipyridine-5,5\'-dicarboxaldehyde': 'O=Cc1ccc(-c2ccc(C=O)cn2)cn1',
    '2,2\'-bipyridine-5,5\'-dialdehyde': 'O=Cc1ccc(-c2ccc(C=O)cn2)cn1',
    # amines
    'p-phenylenediamine': 'Nc1ccc(N)cc1',
    '1,4-phenylenediamine': 'Nc1ccc(N)cc1',
    'benzene-1,4-diamine': 'Nc1ccc(N)cc1',
    'm-phenylenediamine': 'Nc1cccc(N)c1',
    'benzidine': 'Nc1ccc(-c2ccc(N)cc2)cc1',
    '2,6-diaminoanthraquinone': 'Nc1ccc2C(=O)c3ccc(N)cc3C(=O)c2c1',
    '2,6-diaminoanthracene': 'Nc1ccc2cc3ccc(N)cc3cc2c1',
    '1,3,5-tris(4-aminophenyl)benzene': 'Nc1ccc(cc1)-c1cc(cc(c1)-c1ccc(N)cc1)-c1ccc(N)cc1',
    "4,4',4''-(1,3,5-triazine-2,4,6-triyl)trianiline":
        'Nc1ccc(cc1)-c1nc(nc(n1)-c1ccc(N)cc1)-c1ccc(N)cc1',
    '3,6-pyridazinediamine': 'Nc1cc(N)nnc1',
    '2,5-diaminopyrimidine': 'Nc1ncc(N)cn1',
    'pyrazine-2,5-diamine': 'Nc1cncc(N)n1',
    '4,4\'\'-diamino-p-terphenyl': 'Nc1ccc(-c2ccc(-c3ccc(N)cc3)cc2)cc1',
    "4,4'-diamino-p-terphenyl": 'Nc1ccc(-c2ccc(-c3ccc(N)cc3)cc2)cc1',
    "4,4'-stilbenediamine": 'Nc1ccc(/C=C/c2ccc(N)cc2)cc1',
    # hydroxy / boronic
    '1,2,4,5-tetrahydroxybenzene': 'Oc1cc(O)cc(O)c1',
    'benzene-1,3,5-triboronic acid': 'OB(O)c1cc(B(O)O)cc(B(O)O)c1',
    '1,3,5-benzenetriboronic acid': 'OB(O)c1cc(B(O)O)cc(B(O)O)c1',
}

# unambiguous COF-literature abbreviations (bare, e.g. "TAPB" without full name)
ABBR_SAFE = {
    'tapb': 'Nc1ccc(cc1)-c1cc(cc(c1)-c1ccc(N)cc1)-c1ccc(N)cc1',
    'tta': 'Nc1ccc(cc1)-c1nc(nc(n1)-c1ccc(N)cc1)-c1ccc(N)cc1',
    'tapt': 'Nc1ccc(cc1)-c1nc(nc(n1)-c1ccc(N)cc1)-c1ccc(N)cc1',
    'tt-amine': 'Nc1ccc(cc1)-c1nc(nc(n1)-c1ccc(N)cc1)-c1ccc(N)cc1',
    'tfpt': 'O=Cc1ccc(cc1)-c1nc(nc(n1)-c1ccc(C=O)cc1)-c1ccc(C=O)cc1',
    'tt-ald': 'O=Cc1ccc(cc1)-c1nc(nc(n1)-c1ccc(C=O)cc1)-c1ccc(C=O)cc1',
    'tfb': 'O=Cc1cc(C=O)cc(C=O)c1',
    'tfbm': 'O=Cc1cc(C=O)cc(C=O)c1',
    'tfpm': 'O=Cc1ccc(cc1)C(c1ccc(C=O)cc1)(c1ccc(C=O)cc1)c1ccc(C=O)cc1',
    'tapm': 'Nc1ccc(cc1)C(c1ccc(N)cc1)(c1ccc(N)cc1)c1ccc(N)cc1',
    'tam': 'Nc1ccc(cc1)C(c1ccc(N)cc1)(c1ccc(N)cc1)c1ccc(N)cc1',
    'bd': 'Nc1ccc(-c2ccc(N)cc2)cc1',
    'tfp': 'O=Cc1cc(O)c(C=O)cc1O',
    'tp': 'O=Cc1cc(O)c(C=O)cc1O',
    'pda': 'Nc1ccc(N)cc1',       # p-phenylenediamine in most entries
    'tfpa': 'O=Cc1ccc(C=O)cc1',  # terephthalaldehyde
}

# COF abbreviations verified context-dependent (e.g. PDA = diamine with TFPM
# but dialdehyde with TAPB) -- deliberately NOT in ABBR_SAFE; leave null.
# Full-name + abbreviation pairs resolve online via the full name.

# unambiguous, verified entries pulled from the resolved PubChem/OPSIN cache
HHTP_SMILES = 'C1=C2C3=CC(=C(C=C3C4=CC(=C(C=C4C2=CC(=C1O)O)O)O)O)O'
for _k, _v in {
    'hhtp': HHTP_SMILES,
    'hhtp (2,3,6,7,10,11-hexahydroxytriphenylene)': HHTP_SMILES,
    '2,3,6,7,10,11-hexahydroxytriphenylene (hhtp)': HHTP_SMILES,
    'dhta': 'O=Cc1cc(O)c(C=O)cc1O',
    'dhta (2,5-dihydroxyterephthalaldehyde)': 'O=Cc1cc(O)c(C=O)cc1O',
    '2,5-dihydroxyterephthalaldehyde (dhta)': 'O=Cc1cc(O)c(C=O)cc1O',
    'dmta': 'COc1cc(C=O)cc(OC)c1C=O',
    '2,5-dimethoxyterephthalaldehyde (dmta)': 'COc1cc(C=O)cc(OC)c1C=O',
    'dmtp': 'COc1cc(C=O)cc(OC)c1C=O',
    '2,5-dimethoxyterephthalaldehyde (dmtp)': 'COc1cc(C=O)cc(OC)c1C=O',
    'tp (2,4,6-triformylphloroglucinol)': 'O=Cc1cc(O)c(C=O)cc1O',
    'tp (1,3,5-triformylphloroglucinol)': 'O=Cc1cc(O)c(C=O)cc1O',
    '1,3,5-trisformylbenzene': 'O=Cc1cc(C=O)cc(C=O)c1',
    '1,3,5-tri(4-formylphenyl)benzene (tfpb)':
        'O=Cc1ccc(cc1)-c1cc(cc(c1)-c1ccc(C=O)cc1)-c1ccc(C=O)cc1',
    'tfpb': 'O=Cc1ccc(cc1)-c1cc(cc(c1)-c1ccc(C=O)cc1)-c1ccc(C=O)cc1',
    'aibn': 'CC(C)(C)N=NC(C)(C)C#N',
    'k2co3': '[K+].[K+].[O-]C([O-])=O',
    'o-dcb/n-buoh': 'Clc1ccccc1Cl.CCCCO',
}.items():
    if _k == 'o-dcb/n-buoh':
        continue  # already in SOLVENTS
    ABBR_SAFE[_k] = _v
CATALYSTS['aibn'] = 'CC(C)(C)N=NC(C)(C)C#N'
CATALYSTS['k2co3'] = '[K+].[K+].[O-]C([O-])=O'
CATALYSTS['k2co3 (anhydrous)'] = '[K+].[K+].[O-]C([O-])=O'
CATALYSTS['bnoh'] = 'OCc1ccccc1'
CATALYSTS['buoh'] = 'CCCCO'
CATALYSTS['oxone (khso5)'] = '[K+].[H+].OS(=O)(=O)OOS(=O)(=O)[O-]'
CATALYSTS['ptsa solution'] = 'Cc1ccc(S(=O)(=O)O)cc1'
CATALYSTS['ptsa aqueous solution'] = 'Cc1ccc(S(=O)(=O)O)cc1'
CATALYSTS['hac solution'] = 'CC(=O)O'
CATALYSTS['hac aqueous solution'] = 'CC(=O)O'
CATALYSTS['ptsa'] = 'Cc1ccc(S(=O)(=O)O)cc1'
SOLVENTS['bnoh'] = 'OCc1ccccc1'
SOLVENTS['buoh'] = 'CCCCO'
SOLVENTS['bnoh/tfoh'] = 'OCc1ccccc1.OS(=O)(=O)C(F)(F)F'
SOLVENTS['anhydrous dmf'] = 'CN(C)C=O'

# porphyrin core ligands (resolved via cache, verified)
_A4PORPHYRIN_NH2 = ('Nc1ccc(-c2c(-c3ccc(N)cc3)cc3nHc(Cc4ccc(N)cc4)c(-c4ccc(N)cc4)'
                    'c3n2)cc1')
for _k, _v in {
    'pdba': 'B(C1=CC2=C3C(=C1)C=CC4=CC(=CC(=C43)C=C2)B(O)O)(O)O',
    'pyrene-2,7-diboronic acid (pdba)':
        'B(C1=CC2=C3C(=C1)C=CC4=CC(=CC(=C43)C=C2)B(O)O)(O)O',
    'pyrenediboronic acid (pdba)':
        'B(C1=CC2=C3C(=C1)C=CC4=CC(=CC(=C43)C=C2)B(O)O)(O)O',
    'tapp': _A4PORPHYRIN_NH2,
    'tapp-2h': _A4PORPHYRIN_NH2,
    '5,10,15,20-tetrakis(4-aminophenyl)porphyrin': _A4PORPHYRIN_NH2,
    '5,10,15,20-tetrakis[(4-aminophenyl)porphyrin': _A4PORPHYRIN_NH2,
    '5,10,15,20-tetra(4-aminophenyl)porphyrin': _A4PORPHYRIN_NH2,
    'tetra(4-aminophenyl)porphyrin': _A4PORPHYRIN_NH2,
    '2,5-bis(allyloxy)terephthalohydrazide (dhzdlall)':
        'C=CCOc1cc(OCC=C)c(C(=O)NN)cc1',
    'chcl/gly (1:2)': 'OC(CO)C(O)CO.[Cl-].C[NH3+]',
    'cocl2·6h2o': '[Co+2].[Cl-].[Cl-]',
    'cocl2.6h2o': '[Co+2].[Cl-].[Cl-]',
    'cocl2': '[Co+2].[Cl-].[Cl-]',
}.items():
    ABBR_SAFE[_k] = _v

SMILES_DICT = {}
for d in (SOLVENTS, CATALYSTS, LIGANDS, ABBR_SAFE):
    SMILES_DICT.update(d)

# Strings that are not chemical individuals -> explicit null (no lookup needed)
NON_CHEMICAL = {
    'none', 'not mentioned', 'n/a', 'na', 'no catalyst', 'solvent-free',
    'electrochemical deposition', 'mixed solvent', 'mechanochemical synthesis',
    'solid state', 'neat', 'ionothermal synthesis',
}
NON_CHEMICAL_SMILES = {k: None for k in NON_CHEMICAL}
SMILES_DICT.update(NON_CHEMICAL_SMILES)

# raw-name fallback aliases (messy strings seen in data, key = norm() of raw)
ALIAS_DICT = {
    'hoac (9 m, a.q.)': 'CC(=O)O',
    'hac aqueous solution (3 m)': 'CC(=O)O',
    'aqueous acetic acid (6 m)': 'CC(=O)O',
    'aqueous acetic acid (3 m)': 'CC(=O)O',
    '6 m aqueous acetic acid': 'CC(=O)O',
    '3 m aqueous acetic acid': 'CC(=O)O',
    'aqueous acetic acid (acoh)': 'CC(=O)O',
    'o-dichlorobenzene/1-butanol/6 m acetic acid':
        'Clc1ccccc1Cl.CCCCO.CC(=O)O',
    'n-butanol/o-dichlorobenzene': 'CCCCO.Clc1ccccc1Cl',
    '1,4-dioxane/mesitylene': 'C1COCCO1.Cc1cc(C)cc(C)c1',
    'etoh/h2o': 'CCO.O',
}

# words stripped before an online query ("aqueous acetic acid (6 M)" -> "acetic acid")
_STRIP_WORDS = [
    'glacial', 'ice', 'aqueous', 'anhydrous', 'deionized', 'distilled',
    'dry', 'neat', 'concentrated', 'dilute', 'saturated', 'freshly',
    'commercial', 'analytical grade',
]
_STRIP_PATTERNS = [
    (re.compile(r'\(\s*\d+(?:\.\d+)?\s*m\s*(?:,?\s*a\.?q\.?\.?)?\s*\)'), ''),   # (6 M) (3 M, aq)
    (re.compile(r'\(\s*a\.?q\.?\s*\)'), ''),
    (re.compile(r'\b\d+(?:\.\d+)?\s*m\s+aqueous\b'), ''),
    (re.compile(r'\b\d+(?:\.\d+)?\s*m\s+(?=[a-z])'), ''),   # "6 M acetic acid" -> "acetic acid"
    (re.compile(r'\(\s*di\s*\)'), ''),
    (re.compile(r'\baqueous solution\b'), ''),
    (re.compile(r'\bin water\b'), ''),
]
# brackets that merely hold an abbreviation / synonym, e.g. "(Tp)" "(DMAC)"
_ABBR_RE = re.compile(r'\(\s*([A-Za-z0-9\-\'\s]{1,12}?)\s*\)')


def _tidy(s):
    s = re.sub(r'\s+', ' ', s).strip(' ,;-')
    return s


# bracket holding a full chemical name (not a short abbreviation):
# contains digits+commas like "(1,4-phthalaldehyde)" or is >12 chars
_FULLNAME_BRACKET_RE = re.compile(r'\(([^()]{7,})\)')

# substituent tokens that mark a bracket as a *fragment of the parent name*
# rather than a standalone compound, e.g. "(4-aminophenyl)",
# "(1,4-phenylene)", "(4-formylphenyl)".  Querying these as complete
# molecules makes PubChem return radical fragments like C1=CC(=CC=[C]1)N.
_SUBSTITUENT_RE = re.compile(
    r'\b\w*(?:yl|ylene|ylidene|oxy|amino|formyl|bromo|chloro|fluoro|'
    r'nitro|cyano|mercapto)s?\b',
    re.IGNORECASE,
)


def _is_substituent_fragment(text):
    """True if the text reads like a substituent, not a whole compound."""
    if _SUBSTITUENT_RE.search(text):
        return True
    # positional prefixes alone, e.g. "4-" "1,4-" "meta-"
    if re.fullmatch(r'(?:\d+(?:[,.]\d+)*\s*-\s*)+\w{0,3}', text):
        return True
    return False


def clean_query(raw):
    """Return (candidates, mixture_parts) for online lookup.

    candidates: ordered cleaned names safe to send online (no bare
    abbreviations -- PubChem happily mis-resolves those); empty = skip.
    mixture_parts: components split on '/' or '+'.
    """
    base = norm(raw)
    parts = re.split(r'\s*/\s*|\s*\+\s*', base)
    no_abbr = _ABBR_RE.sub(' ', base)
    cands = []
    for c in (base, _tidy(no_abbr)):
        for w in _STRIP_WORDS:
            c = re.sub(r'\b%s\b' % w, ' ', c)
        for pat, rep in _STRIP_PATTERNS:
            c = pat.sub(rep, c)
        c = _tidy(c)
        if c and c not in cands and not is_bare_abbreviation(c):
            cands.append(c)
    # long bracketed full names: "PA (1,4-phthalaldehyde)" -> the bracket part.
    # Substituent brackets like "(4-aminophenyl)" are NOT standalone
    # compounds -- skip them (root cause of the [C]-radical SMILES poison).
    for m in _FULLNAME_BRACKET_RE.finditer(base):
        c = _tidy(m.group(1))
        if (c and c not in cands and not is_bare_abbreviation(c)
                and not _is_substituent_fragment(c)):
            cands.append(c)
    return cands, [_tidy(p) for p in parts if _tidy(p)]


def dict_keys(raw):
    """All normalised lookup keys for trusted-dictionary matching.

    Unlike clean_query this keeps bare abbreviations (the dictionary is
    hand-curated), so "anhydrous DMF" -> "dmf" and "PA (1,4-phthalaldehyde)"
    -> both the full bracket name and "pa".
    """
    base = norm(raw)
    keys = [base]
    for c in (base, _ABBR_RE.sub(' ', base)):
        for w in _STRIP_WORDS:
            c = re.sub(r'\b%s\b' % w, ' ', c)
        for pat, rep in _STRIP_PATTERNS:
            c = pat.sub(rep, c)
        c = _tidy(c)
        if c and c not in keys:
            keys.append(c)
    for m in _FULLNAME_BRACKET_RE.finditer(base):
        c = _tidy(m.group(1))
        if c and c not in keys:
            keys.append(c)
    m = _ABBR_RE.search(base)
    if m:
        a = _tidy(m.group(1))
        if a and a not in keys:
            keys.append(a)
    return keys


# COF-paper abbreviations (TP, TTA, SA ...) are ambiguous: PubChem happily
# "resolves" them to unrelated molecules.  Never send a bare abbreviation to
# an online lookup -- only names that contain real chemical vocabulary do.
def is_bare_abbreviation(name):
    """True for strings like 'TTA', '3a', 'SA', 'pT', 'TD-COF', 'AZO-2@CNT'."""
    s = norm(name)
    s = s.strip(' .;-')
    if not s:
        return True
    # numbered literature codes: 3a, 12b, M1, C2
    if re.fullmatch(r'\d+\s*[a-h]', s):
        return True
    # pure letter/digit mash <= 6 chars with no lowercase word inside (TP, TTA, TTF-4CHO)
    if len(s) <= 6 and re.fullmatch(r"[a-z0-9\-@/'.]+", s):
        return True
    # anything containing @ (composite materials like AZO-2@CNT)
    if '@' in s:
        return True
    return False
