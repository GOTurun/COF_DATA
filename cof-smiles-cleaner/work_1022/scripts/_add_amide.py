# -*- coding: utf-8 -*-
"""The two amide-linked materials in jacs.6b08377 are post-synthetic oxidation
products, not the imine COFs the batch already wrote - same monomers, different
linkage, different recipe. They get their own rows. The thin-film entry is the
same material as the powder row and is skipped.
"""
import argparse
import datetime
import json
import os
import re
import shutil

WORK = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(WORK)
DB = os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json")
BRIEFS = os.path.join(WORK, "briefs")
SAFE = "10.1021_jacs.6b08377"
DOI = "10.1021/jacs.6b08377"

QUOTE = ("1’ and \n2’ were obtained from 1 and 2 by treatment with sodium \nchlorite "
         "(11 eq. per one imine functionality), acetic acid \n(10 eq.), and "
         "2-methyl-2-butene (100 eq.) in dioxane for \n48 h, with the sodium chlorite "
         "being added in two equal \nportions 24 h apart")

SAME = "同名不同键连：由亚胺 COF 经 NaClO2 后合成氧化得到的酰胺键材料，单体相同、配方法与条件不同，另立一条。"

SPECS = [
    ("TPB-TP-COF (1′, amide-linked)",
     ["tris(4-aminophenyl)benzene", "terephthalaldehyde"],
     "由 1（亚胺键 TPB-TP-COF）经后合成氧化制得；氧化剂 NaClO2 每个亚胺官能团 11 eq.，分两次等量加入、间隔 24 h。"),
    ("4PE-1P-COF (2′, amide-linked)",
     ["1,1,2,2-tetrakis(4-aminophenyl)ethene", "terephthalaldehyde"],
     "由 2（亚胺键 4PE-1P-COF）经同一后合成氧化制得；链连条件与 1′ 相同。"),
]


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    b = json.load(open(os.path.join(BRIEFS, SAFE + ".json"), encoding="utf-8"))
    cov = coverage(QUOTE, b.get("paper_excerpt") or "")
    print("coverage", round(cov, 3))
    if cov < 0.8:
        raise SystemExit("quote not verbatim enough")
    data = json.load(open(DB, encoding="utf-8"))
    n0 = len(data)
    for name, ligs, extra in SPECS:
        if any(r.get("cof_name") == name for r in data):
            print("exists, skip", name)
            continue
        rec = {
            "cof_name": name,
            "ligands": [{"name": l, "amount": None, "molar_ratio": None, "smiles": None} for l in ligs],
            "synthesis_conditions": {
                "solvents": [{"name": "dioxane", "volume_or_ratio": "NA", "smiles": "C1COCCO1"}],
                "temperature": None,
                "time": {"value": 48, "unit": "h"},
                "catalyst": {"name": "sodium chlorite / acetic acid / 2-methyl-2-butene",
                             "amount": "NaClO2 11 eq. per imine (two equal portions 24 h apart), AcOH 10 eq., 2-methyl-2-butene 100 eq.",
                             "smiles": None},
                "method": ("后合成氧化（亚胺 → 酰胺）：用 sodium chlorite（每个亚胺官能团 11 eq.）、"
                           "acetic acid（10 eq.）、2-methyl-2-butene（100 eq.）在 dioxane 中处理 48 h；"
                           "NaClO2 分两次等量加入、间隔 24 h。温度与绝对投料量原文未给（见 SI Section S2）。"
                           + extra),
            },
            "pxrd_data": None,
            "paper_doi": DOI,
            "paper_title": b.get("title"),
            "paper_year": b.get("year"),
            "paper_journal": b.get("journal"),
            "paper_match": "synthesis-verified",
            "paper_source": "pdf",
            "paper_evidence": {"quote": QUOTE, "source": "main", "coverage": round(cov, 3),
                               "conditions_scope": "post-synthetic oxidation step only"},
            "audit_notes": [SAME],
        }
        print("add", name)
        if a.apply:
            data.append(rec)
    if a.apply:
        bak = DB + ".bak_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(DB, bak)
        json.dump(data, open(DB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("backup", bak)
    print("rows", n0, "->", len(data))


if __name__ == "__main__":
    main()
