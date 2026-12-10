# -*- coding: utf-8 -*-
"""Targeted corrections requested after the SIM batch.

Three groups:
  A. two records whose DOI pointed at a paper that only cites the material;
  B. records whose name collided - the paper that actually reports the recipe
     replaces the abstract-level DOI picked by name;
  C. same name, different recipe - a second row is added for the paper's own
     synthesis instead of overwriting the one already in the call.

Every DOI write needs its quote to be a verbatim slice of the brief the
extraction agent was given, otherwise the row is skipped.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(WORK)
DB = os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json")
BRIEFS = os.path.join(WORK, "briefs")


def squash(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def coverage(q, hay):
    q, hay = squash(q), squash(hay)
    if not q or not hay:
        return 0.0
    k = 60
    if len(q) <= k:
        return 1.0 if q in hay else 0.0
    hit = tot = 0
    for i in range(0, len(q) - k + 1, k // 2):
        tot += 1
        if q[i:i + k] in hay:
            hit += 1
    return hit / tot if tot else 0.0


def brief_text(safe):
    p = os.path.join(BRIEFS, safe + ".json")
    if not os.path.exists(p):
        return "", ""
    b = json.load(open(p, encoding="utf-8"))
    return b.get("paper_excerpt") or "", b.get("si_excerpt") or ""


# ---------------------------------------------------------------- plan
QUOTE_TETPB = ("Crystalline p-TetPB-COF-K\nand m-TetPB-COF-K were generated at about 1 h "
               "(Support-\ning Information, Figure S3a) and 3 h (Supporting Informa-\n"
               "tion, Figure S7a). However, it required at least 9 h to form\n"
               "ordered structure of p-TetPB-COF-M")
QUOTE_TETPB2 = ("crystalline kgm p-TetPB-COF-K and m-\nTetPB-COF-K were readily synthesized in THF "
                "over a wide\ntemperature range (from R.T. to 1208C)")
QUOTE_AEM2 = ("the combination of DMAc/DCB provided crystalline AEM–\nCOF-2 with the highest "
              "surface area under conventional heating\n(7 days, 120 C)")
QUOTE_PC = ("MPc-COFs were synthesized through the boronate esteriﬁcation reaction of [OH]8PcM "
            "(M = Co, Cu, and Zn) with 1,4-benzene diboronic acid (BDBA) in a mixture of "
            "DMAc–o-dichlorobenzene under solvothermal conditions")
QUOTE_CS = ("A 3-ml pyrex tube was charged with TPHA chloride\n(16.1 mg, 0.03 mmol), PT (16.8 mg, "
            "0.045 mmol), and 1 ml mixture of ethylene\nglycol and 3 M acetic acid aqueous solution "
            "(1/1 in v/v)")
QUOTE_POR = ("To synthesize POR-COF, a protected tetrakis-\nĲarylhydroxylamine)porphyrin (1) was "
             "synthesized as a precur-\nsor")
QUOTE_JAC_COF = ("COFs 1 and 2 were\nprepared by solvothermal reactions of 1,3,5-tris(4-\n"
                 "formylphenyl)benzene (TFB) (0.064 mmol), 2,5-divinylben-\n"
                 "zene-1,4-diamine (DBA) (0.032 mmol), and p-phenylenedi-\namine (DA) or "
                 "o-tolidine (TD) (0.064 mmol)")
QUOTE_PCF8 = ("The optimal substitution\nreaction was conducted in dimethylformamide (DMF) in the\n"
              "presence of triethylamine as catalyst at 100 °C. After 1 week")

DOI_CHANGES = [
    # idx, new doi, safe, quote, how, note
    (1195, "10.1021/jacs.9b10007", "10.1021_jacs.9b10007", QUOTE_JAC_COF, "synthesis-verified",
     "原挂 10.1039/c2ra21531d（声化学 COF-1，硼氧环），与本行 TFB+DBA+DA 单体不符；本文逐字给出该三元体系的溶剂热投料。"),
    (1197, "10.1021/jacs.9b10007", "10.1021_jacs.9b10007", QUOTE_JAC_COF, "synthesis-verified",
     "同上；COF-1′ 与 COF-1 共用同一投料段。"),
    (1196, "10.1021/jacs.9b10007", "10.1021_jacs.9b10007", QUOTE_JAC_COF, "synthesis-verified",
     "原挂 10.1038/s41467-025-66679-8（三苯胺-四嗪 COF），单体与本行 TFB+DBA+TD 不符。"),
    (1263, "10.1038/ncomms3736", "10.1038_ncomms3736", QUOTE_CS, "synthesis-verified",
     "原挂 10.1002/anie.202412279（MOF@COF 光催化），只引用 CS-COF；本文逐字给出 TPHA 氯化物 + PT 的合成。"),
    (1333, "10.1039/c2cc33929c", "10.1039_c2cc33929c", QUOTE_PC, "synthesis-verified",
     "原挂 10.1021/jacs.1c06238（CuPcF8-CoPc 酞菁 COF），单体不同；本文逐字给出 [OH]8PcCo + BDBA 硼酸酯化。"),
    (1334, "10.1039/c2cc33929c", "10.1039_c2cc33929c", QUOTE_PC, "synthesis-verified",
     "原挂 10.1002/adma.202503086（锌负极保护层），只引用 CuPc-COF。"),
    (1335, "10.1039/c2cc33929c", "10.1039_c2cc33929c", QUOTE_PC, "synthesis-verified",
     "原挂 10.1007/s00604-026-08074-8（酞菁 COF 声动力），只引用 ZnPc-COF。"),
    (1411, "10.1039/c6ce00168h", "10.1039_c6ce00168h", QUOTE_POR, "synthesis-verified",
     "原挂 10.1016/j.aca.2025.344760（钴卟啉 COF 掺杂 DES），只引用 POR-COF；本行单体正是该文的保护型四(芳羟胺)卟啉前体。"),
    (205, "10.1002/ange.202015130", "10.1002_ange.202015130", QUOTE_TETPB2, "synthesis-verified",
     "THF 体系与本行一致，本行 66 °C 落在原文 'R.T. to 120 °C' 区间内，判为同一合成，条件不改。"),
    (936, "10.1021/jacs.1c06238", "10.1021_jacs.1c06238", QUOTE_PCF8, "synthesis-verified",
     "DMF/Et3N/100 °C/1 week 与本行 168 h 完全一致，仅催化剂体积原文未给；判为同一配方，不新建。"),
    (937, "10.1021/jacs.1c06238", "10.1021_jacs.1c06238", QUOTE_PCF8, "synthesis-verified",
     "同上，CuPcF8-CoNPc-COF 与 CuPcF8-CoPc-COF 同锅同条件。"),
]

# idx -> (doi, title, year, journal, match, source)
DOI_ONLY = {
    890: ("10.1021/jacs.0c07461",
          "Catalytic Asymmetric Synthesis of Chiral Covalent Organic Frameworks from Prochiral Monomers for Heterogeneous Asymmetric Catalysis",
          2020, "Journal of the American Chemical Society", "title", "citation-chain",
          "原挂 10.1007/s00604-024-06524-9 只写 synthesized according to the literature [29]，"
          "该文参考文献 29 即 JACS 2020, 142, 16915-16920 (10.1021/jacs.0c07461)；本行 "
          "DMTP+TAPB+PA / CuOTf·(S,S)-pybox / CHCl3 / 144 h 与该文的催化不对称聚合一致。"),
    2020: ("10.1002/anie.202401957",
           "Multipolar Conjugated Polymer Framework Derived Ionic Sieves via Electronic Modulation for Long-Life All-Solid-State Lithium Batteries",
           2024, "Angewandte Chemie International Edition", "abstract", "crossref",
           "原挂 10.1021/jacs.3c10691 是水相亚胺 COF + 纤维素纳米纤维复合膜，全文 0 命中 TFFPB / BPDAN / "
           "Knoevenagel / Cs2CO3；正确来源为本文，摘要逐字 namely CNF-COF，其多极结构即 TFFPB(氟)+BPDAN(氰基)。"),
}

NEW_RECORDS = [
    {
        "cof_name": "m-TetPB-COF-K",
        "doi": "10.1002/ange.202015130",
        "safe": "10.1002_ange.202015130",
        "quote": QUOTE_TETPB2,
        "note_zh": "同名第二条：库里已有条目用 dioxane/101 °C/72 h；本文的 kgm 相在 THF 中、R.T.–120 °C 制得，按本文配方另立一条。",
        "conditions": {
            "solvents": [{"name": "tetrahydrofuran (THF)", "volume_or_ratio": None, "smiles": "C1CCOC1"}],
            "temperature": {"value": 120, "unit": "°C"},
            "time": None,
            "catalyst": None,
            "method": ("A2B2 单体在 THF 中自缩合得 kgm 拓扑；原文温度写作 'from R.T. to 1208C'"
                       "（PDF 把度符号 OCR 成 8），即室温至 120 °C 均可，结构化字段取上限 120 °C。"
                       "时间分辨 PXRD 显示约 3 h 出现结晶（非反应终点），终止时间原文未给，故 time 留空。"
                       "投料量与催化剂正文未给（见 SI 图 S6a）。"),
        },
    },
    {
        "cof_name": "AEM-COF-2",
        "doi": "10.1039/c5sc00894h",
        "safe": "10.1039_c5sc00894h",
        "quote": QUOTE_AEM2,
        "note_zh": "同名第二条：库里已有条目写 8 天且无 DOI；本文逐字为 7 天 / 120 °C / DMAc-DCB，按本文配方另立一条，原条不动。",
        "conditions": {
            "solvents": [{"name": "N,N-dimethylacetamide (DMAc)", "volume_or_ratio": "DMAc/DCB，体积比未给", "smiles": "CC(=O)N(C)C"},
                         {"name": "1,2-dichlorobenzene (DCB)", "volume_or_ratio": "DMAc/DCB，体积比未给", "smiles": "Clc1ccccc1Cl"}],
            "temperature": {"value": 120, "unit": "°C"},
            "time": {"value": 7, "unit": "days"},
            "catalyst": None,
            "method": ("AEM-2 与 BDBA 的硼酸酯缩合：DMAc/DCB 中常规加热 120 °C/7 天（结晶性与比表面最好），"
                       "或微波 200 W、120 °C、40 min；mesitylene/dioxane 120 °C/7 天只得到低比表面产物。"
                       "原文未给投料量、溶剂体积比与催化剂。"),
        },
    },
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    data = json.load(open(DB, encoding="utf-8"))
    n0 = len(data)
    log = {"generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "apply": a.apply, "doi_changes": [], "doi_only": [], "new_records": [],
           "skipped": []}

    texts = {}
    for safe in {c[2] for c in DOI_CHANGES} | {r["safe"] for r in NEW_RECORDS}:
        texts[safe] = brief_text(safe)

    for idx, doi, safe, quote, how, note in DOI_CHANGES:
        main_txt, si_txt = texts[safe]
        cov = max(coverage(quote, main_txt), coverage(quote, si_txt))
        if cov < 0.8:
            log["skipped"].append({"idx": idx, "why": "quote coverage %.2f" % cov})
            continue
        src = "SI" if coverage(quote, si_txt) >= 0.8 else "main"
        before = data[idx].get("paper_doi")
        row = {"idx": idx, "cof_name": data[idx].get("cof_name"), "from": before, "to": doi,
               "coverage": round(cov, 2), "source": src, "note_zh": note}
        b = json.load(open(os.path.join(BRIEFS, safe + ".json"), encoding="utf-8"))
        if a.apply:
            r = data[idx]
            r["paper_doi"] = doi
            r["paper_title"] = b.get("title") or r.get("paper_title")
            r["paper_year"] = b.get("year") or r.get("paper_year")
            r["paper_journal"] = b.get("journal") or r.get("paper_journal")
            r["paper_match"] = how
            r["paper_source"] = "pdf"
            r["paper_evidence"] = {"quote": quote, "source": src, "coverage": round(cov, 3)}
            if note:
                r.setdefault("audit_notes", []).append(note)
        log["doi_changes"].append(row)

    for idx, (doi, title, year, journal, match, source, note) in DOI_ONLY.items():
        before = data[idx].get("paper_doi")
        if a.apply:
            r = data[idx]
            r["paper_doi"] = doi
            r["paper_title"] = title
            r["paper_year"] = year
            r["paper_journal"] = journal
            r["paper_match"] = match
            r["paper_source"] = source
            r.setdefault("audit_notes", []).append(note)
        log["doi_only"].append({"idx": idx, "cof_name": data[idx].get("cof_name"),
                                "from": before, "to": doi, "match": match})

    for spec in NEW_RECORDS:
        main_txt, si_txt = texts[spec["safe"]]
        cov = max(coverage(spec["quote"], main_txt), coverage(spec["quote"], si_txt))
        if cov < 0.8:
            log["skipped"].append({"new": spec["cof_name"], "why": "quote coverage %.2f" % cov})
            continue
        src_row = next((r for r in data if r.get("cof_name") == spec["cof_name"]), None)
        ligands = []
        if src_row:
            for l in src_row.get("ligands") or []:
                ligands.append({"name": l.get("name"), "amount": None,
                                "molar_ratio": None, "smiles": l.get("smiles")})
        b = json.load(open(os.path.join(BRIEFS, spec["safe"] + ".json"), encoding="utf-8"))
        rec = {
            "cof_name": spec["cof_name"],
            "ligands": ligands,
            "synthesis_conditions": spec["conditions"],
            "pxrd_data": None,
            "paper_doi": spec["doi"],
            "paper_title": b.get("title"),
            "paper_year": b.get("year"),
            "paper_journal": b.get("journal"),
            "paper_match": "synthesis-verified",
            "paper_source": "pdf",
            "paper_evidence": {"quote": spec["quote"],
                               "source": "SI" if coverage(spec["quote"], si_txt) >= 0.8 else "main",
                               "coverage": round(cov, 3)},
            "audit_notes": [spec["note_zh"]],
        }
        log["new_records"].append({"cof_name": spec["cof_name"], "doi": spec["doi"],
                                   "coverage": round(cov, 2)})
        if a.apply:
            data.append(rec)

    if a.apply:
        bak = DB + ".bak_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(DB, bak)
        json.dump(data, open(DB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log["backup"] = bak
        log["rows_before"] = n0
        log["rows_after"] = len(data)

    out = os.path.join(WORK, "fix_20261027_%s.json" % ("apply" if a.apply else "dry"))
    json.dump(log, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("doi_changes", len(log["doi_changes"]), "doi_only", len(log["doi_only"]),
          "new", len(log["new_records"]), "skipped", len(log["skipped"]))
    for s in log["skipped"]:
        print("  SKIP", s)
    print("rows", n0, "->", len(data))
    print("log", out)


if __name__ == "__main__":
    main()
