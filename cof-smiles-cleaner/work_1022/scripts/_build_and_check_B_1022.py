# -*- coding: utf-8 -*-
"""Build traces_B/<safe>/extract.json for the 4 B-queue papers (batch 1022-1).

Quotes are sliced verbatim from briefs/*.json (paper_excerpt/si_excerpt) or,
when the brief truncated the procedure, from text/*.txt (full local body).
Then run self-checks: 24-char chunked verbatim check + position check
(not in title/abstract block of brief, not in first 12% of full text).
"""
import json, os, re, sys

sys.stdout.reconfigure(encoding="utf-8")
WORK = os.path.dirname(os.path.abspath(__file__))
BR = os.path.join(WORK, "briefs")
TX = os.path.join(WORK, "text")
TR = os.path.join(WORK, "traces_B")


def load_brief(safe):
    with open(os.path.join(BR, safe + ".json"), encoding="utf-8") as f:
        return json.load(f)


def load_text(safe):
    p = os.path.join(TX, safe + ".txt")
    if not os.path.exists(p):
        return ""
    with open(p, encoding="utf-8", errors="ignore") as f:
        return f.read()


def slice_from(src, start_anchor, end_anchor, include_end=True):
    i = src.find(start_anchor)
    assert i >= 0, "start anchor not found: %r" % start_anchor[:40]
    j = src.find(end_anchor, i)
    assert j >= 0, "end anchor not found: %r" % end_anchor
    return src[i: j + len(end_anchor)] if include_end else src[i:j]


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def line_end_slice(src, start_anchor, contains):
    i = src.find(start_anchor)
    assert i >= 0, start_anchor[:40]
    j = src.find(contains, i)
    assert j >= 0, contains
    k = src.find("\n", j)
    assert k >= 0
    return src[i:k]


def mat(name, status, section, quote, monomers, cond, share, si_only, conf, notes):
    return {"material_name_in_paper": name, "status": status,
            "evidence_section": section, "evidence_quote": quote,
            "monomers": monomers, "conditions": cond,
            "share_recipe_with": share, "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


def mo(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


# ----------------------------------------------------------------- paper 1
s1 = "10.1039_c5sc00894h"
b1 = load_brief(s1)
t1 = load_text(s1)
q_cof1 = slice_from(t1, "Crystalline AEM-COF-1 was obtained in mesitylene", "without stirring.")
q_cof2 = slice_from(t1, "Among various solvent systems we tested", "40 min).")
q_cof5 = slice_from(t1, "For the comparison purpose, COF-5,", "from BDBA and HHTP.")
NOTE1 = "证据取自本地全文正文（text/10.1039_c5sc00894h.txt），非 brief 节选；brief 实验段被截断、SI 节选未含详细用量。"
d1 = {
 "doi": b1["doi"], "safe": s1,
 "paper_title_zh": "基于形状持久亚芳基-乙炔基大环的介孔二维共价有机框架",
 "review_paper": False,
 "materials": [
  mat("AEM–COF-1", "SYNTHESIZED", "正文制备段（Results and discussion）", q_cof1,
      [mo("AEM-1", "arylene-ethynylene macrocycle (tritopic triphenol)", None, None),
       mo("BDBA", "1,4-benzenediboronic acid", None, None)],
      {"solvents": [{"name": "mesitylene", "volume_or_ratio": "1 : 1, v/v (with dioxane)"},
                    {"name": "dioxane", "volume_or_ratio": "1 : 1, v/v (with mesitylene)"}],
       "temperature": {"value": 100, "unit": "°C"},
       "time": {"value": 7, "unit": "days"},
       "catalyst": {"name": None, "amount": None},
       "method": "solvothermal heating, static (without stirring); isolation by centrifugation and acetone washing"},
      [], False, "medium",
      "正文结果段给出 AEM-1+BDBA、mesitylene/dioxane 1:1、100°C、7天的完整操作描述（硼酸酯COF）；单体用量细节在SI。" + NOTE1),
  mat("AEM–COF-2", "SYNTHESIZED", "正文制备段（Results and discussion）", q_cof2,
      [mo("AEM-2", "arylene-ethynylene macrocycle (tritopic triphenol)", None, None),
       mo("BDBA", "1,4-benzenediboronic acid", None, None)],
      {"solvents": [{"name": "DMAc", "volume_or_ratio": None},
                    {"name": "DCB", "volume_or_ratio": None}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 7, "unit": "days"},
       "catalyst": {"name": None, "amount": None},
       "method": "conventional solvothermal (7 d, 120 °C) or microwave (200 W, 120 °C, 40 min) in DMAc/DCB"},
      [], False, "medium",
      "正文给出 AEM-2+BDBA 于 DMAc/DCB、120°C、7天（或微波200W、40min）的制备操作；mesitylene/dioxane 平行筛选仅得低比表面样品。" + NOTE1),
  mat("COF-5", "CITED_ONLY", "正文结果段", q_cof5,
      [mo("HHTP", "2,3,6,7,10,11-hexahydroxytriphenylene", None, None),
       mo("BDBA", "1,4-benzenediboronic acid", None, None)],
      {"solvents": None, "temperature": None, "time": None,
       "catalyst": None, "method": None},
      [], False, "medium",
      "正文说明 COF-5 系 Yaghi 文献报道、按文献程序以 BDBA+HHTP 在本实验室复现作对照，本文未给出其条件/用量（细节在SI），判 CITED_ONLY。" + NOTE1),
 ],
 "missed_zh": "AEM-1/AEM-2 由二醇前体经 ADIMAC 环化制得，具体用量与溶剂除体积比外均在SI；brief 的 si_excerpt 截断于正文引言，未覆盖实验步骤，故无用量/催化剂字段可填。"
}

# ----------------------------------------------------------------- paper 2
s2 = "10.1021_acs.chemmater.2c00738"
b2 = load_brief(s2)
pe2 = b2["paper_excerpt"]
q_ni = slice_from(pe2, "Synthesis of Ni-Salphen-COF. A 10 mL Pyrex tube", "Found: C, 73.85; H, 5.15; N, 8.10.")
q_cu = slice_from(pe2, "Synthesis of Cu-Salphen-COF. A 10 mL Pyrex tube", "Found: C, 72.24; H, 4.95; N, 7.84.")
q_zn = slice_from(pe2, "Synthesis of Zn-Salphen-COF. A 10 mL Pyrex tube", "Found: C, 73.27; H, 5.15; N, 7.66.")
d2 = {
 "doi": b2["doi"], "safe": s2,
 "paper_title_zh": "基于K形二合一单体、具有tju拓扑的金属Salphen基二维共价有机框架",
 "review_paper": False,
 "materials": [
  mat("Ni-Salphen-COF", "SYNTHESIZED", "Experimental Section", q_ni,
      [mo("Ni-Salphen", None, "30.0 mg, 0.03 mmol", None)],
      {"solvents": [{"name": "o-DCB", "volume_or_ratio": "0.6 mL"},
                    {"name": "EtOH", "volume_or_ratio": "0.4 mL"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 3, "unit": "days"},
       "catalyst": {"name": "aqueous TFA solution (TFA/water, 1:4)", "amount": "0.2 mL"},
       "method": "solvothermal self-polycondensation in 10 mL Pyrex tube, three freeze–pump–thaw cycles, Ar"},
      [], False, "high",
      "Experimental Section 逐字制备段：单体 Ni-Salphen 用量、溶剂、催化剂、温度、时间齐全。"),
  mat("Cu-Salphen-COF", "SYNTHESIZED", "Experimental Section", q_cu,
      [mo("Cu-Salphen", None, "30.0 mg, 0.03 mmol", None)],
      {"solvents": [{"name": "CH3CN", "volume_or_ratio": "0.9 mL"},
                    {"name": "toluene", "volume_or_ratio": "0.1 mL"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 3, "unit": "days"},
       "catalyst": {"name": "aqueous TFA solution (TFA/water, 1:4)", "amount": "0.2 mL"},
       "method": "solvothermal self-polycondensation in 10 mL Pyrex tube, three freeze–pump–thaw cycles, Ar"},
      [], False, "high",
      "Experimental Section 逐字制备段；溶剂组合与Ni/Cu不同（CH3CN/甲苯），故不共享配方。"),
  mat("Zn-Salphen-COF", "SYNTHESIZED", "Experimental Section", q_zn,
      [mo("Zn-Salphen", None, "30.0 mg, 0.03 mmol", None)],
      {"solvents": [{"name": "o-DCB", "volume_or_ratio": "0.4 mL"},
                    {"name": "i-PrOH", "volume_or_ratio": "0.6 mL"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 3, "unit": "days"},
       "catalyst": {"name": "aqueous TFA solution (TFA/water, 1:4)", "amount": "0.2 mL"},
       "method": "solvothermal self-polycondensation in 10 mL Pyrex tube, three freeze–pump–thaw cycles, Ar"},
      [], False, "high",
      "Experimental Section 逐字制备段，条件齐全。"),
 ],
 "missed_zh": "M-Salphen 单体的化学全名与合成分步在正文/SI 之外（has_si=false，本 brief 无 SI），full_name 留空；三种 COF 均为同一 K 形单体自缩聚，但论文按各自溶剂分别写了完整程序，未声明共享配方。"
}

# ----------------------------------------------------------------- paper 3
s3 = "10.1007_s40843-025-3950-x"
b3 = load_brief(s3)
t3 = load_text(s3)
pe3 = b3["paper_excerpt"]
q_fbat = slice_from(t3, "FB (124.9 mg, 0.32 mmol) was weighed", "yield).")
q_sam = slice_from(pe3, "The preparation methods of FT-AT, FT-AB, and FB-AB", "in the Supplementary information.")
FB_FULL = "5′-(4-formylphenyl)-[1,1′:3′,1′′-terphenyl]-4,4′′-dicarbaldehyde"
AT_FULL = "4,4′,4′′-(1,3,5-triazine-2,4,6-triyl)trianiline"
FT_FULL = "4,4′,4′′-(1,3,5-triazine-2,4,6-triyl) tribenzaldehyde"
AB_FULL = "1,3,5-Tris-(4-aminophenyl) benzene"
d3 = {
 "doi": b3["doi"], "safe": s3,
 "paper_title_zh": "三嗪片段的空间排布调控COFs光催化剂电子结构以高效产过氧化氢并降解污染物",
 "review_paper": False,
 "materials": [
  mat("FB-AT", "SYNTHESIZED", "Experimental Section – Preparation of FB-AT", q_fbat,
      [mo("FB", FB_FULL, "124.9 mg, 0.32 mmol", None),
       mo("AT", AT_FULL, "85.1 mg, 0.24 mmol", None)],
      {"solvents": [{"name": "HAc aqueous solution (8.75 M)", "volume_or_ratio": "2 mL"},
                    {"name": "acetonitrile", "volume_or_ratio": "2 mL"}],
       "temperature": {"value": "room temperature", "unit": None},
       "time": {"value": 3, "unit": "days"},
       "catalyst": {"name": "acetic acid (HAc)", "amount": "2 mL of 8.75 M"},
       "method": "room-temperature imine polycondensation (HAc aqueous activation), vortex + standing, centrifugation, acetone/ethanol wash, vacuum drying 60 °C"},
      ["FT-AT", "FT-AB", "FB-AB"], False, "high",
      "Preparation of FB-AT 段落给出醛单体 FB、胺单体 AT 的用量及 HAc/乙腈体系与室温3天条件。证据取自本地全文正文，非 brief 节选（brief 实验段被截断，缺段首）。"),
  mat("FT-AT", "CITED_ONLY", "Experimental Section – Preparation of FB-AT", q_sam,
      [mo("FT", FT_FULL, None, None),
       mo("AT", AT_FULL, None, None)],
      {"solvents": None, "temperature": None, "time": None, "catalyst": None, "method": None},
      ["FB-AT"], True, "low",
      "正文仅声明制备方法与 FB-AT 相同，单体对应关系（FT+AT）来自名称与 Chemicals 清单；用量等细节论文明确写'在Supplementary information'且 has_si=false，判 CITED_ONLY。引文取自 brief 节选（inline procedure 段）。"),
  mat("FT-AB", "CITED_ONLY", "Experimental Section – Preparation of FB-AT", q_sam,
      [mo("FT", FT_FULL, None, None),
       mo("AB", AB_FULL, None, None)],
      {"solvents": None, "temperature": None, "time": None, "catalyst": None, "method": None},
      ["FB-AT"], True, "low",
      "同 FT-AT：仅'the same as FB-AT'一句，细节在缺失的 SI 中，判 CITED_ONLY。单体由名称与 Chemicals 清单给出。"),
  mat("FB-AB", "CITED_ONLY", "Experimental Section – Preparation of FB-AT", q_sam,
      [mo("FB", FB_FULL, None, None),
       mo("AB", AB_FULL, None, None)],
      {"solvents": None, "temperature": None, "time": None, "catalyst": None, "method": None},
      ["FB-AT"], True, "low",
      "同上：FB+AB 组合由名称推得，制备细节在缺失的 SI，判 CITED_ONLY。"),
 ],
 "missed_zh": "注意：brief 的 title 字段（'Mixed-Linker Strategy…Sulfone-Containing D-A-A COF', Angew 2024）与实际节选内容（三嗪电子结构调控论文，页眉 DOI 10.1007/s40843-026-4165-1）不一致，疑为管线 DOI/标题错位；提取按节选实际内容执行。has_si=false，FT-AT/FT-AB/FB-AB 的用量细节在缺失的 SI 中。"
}

# ----------------------------------------------------------------- paper 4
s4 = "10.1038_ncomms12325"
b4 = load_brief(s4)
pe4 = b4["paper_excerpt"]
q_g12 = line_end_slice(pe4, "General procedure for three-component [1 þ 2] hexagonal MC-COFs. A", "The tube was sealed off using")
q_g13 = slice_from(pe4, "General procedure for four-component [1 þ 3] hexagonal MC-COFs. A mesi-", "and 94%.")
q_g22 = slice_from(pe4, "General procedure for three-component [1 þ 2] tetragonal MC-COFs. A", "to yield the corresponding MC-COFs.")

TP_FULL = "2,3,6,7,10,11-hexahydroxytriphenylene"


def cof12(name, e_a, e_b, ratio, share7):
    others = [x for x in share7 if x != name]
    return mat(name, "SYNTHESIZED", "Methods – General procedure (three-component [1+2] hexagonal)", q_g12,
        [mo("TP", None, "0.022 mmol, 14.9 mg", None),
         mo(e_a, None, None, ratio),
         mo(e_b, None, None, ratio)],
        {"solvents": [{"name": "mesitylene", "volume_or_ratio": "0.5 ml"},
                      {"name": "dioxane", "volume_or_ratio": "0.5 ml"}],
         "temperature": {"value": 120, "unit": "°C"},
         "time": {"value": 3, "unit": "days"},
         "catalyst": {"name": None, "amount": None},
         "method": "solvothermal boronate condensation, flame-sealed Pyrex tube, three freeze–pump–thaw cycles; centrifuged, washed with acetone, dried 120 °C vacuum (yields 87–96%)"},
        others, False, "medium",
        "名称为论文正文给出的具体样品；Methods 通用程序（TP 与两个 edge units 共0.033 mmol、1/2与2/1配比、120°C）覆盖之，引文止于'heated at 120 °C'（同段'for 3 days…'因PDF跨页插图被截断）。E 单体全名及各自用量在 Fig.2a/SI 未给出，留空。配比按论文命名定义（如 E11E72=E1:E7=1:2）。")


SEVEN = ["MC-COF-TP-E11E72", "MC-COF-TP-E12E71", "MC-COF-TP-E11E22", "MC-COF-TP-E12E21",
         "MC-COF-TP-E22E31", "MC-COF-TP-E22E41", "MC-COF-TP-E22E71"]
d4 = {
 "doi": b4["doi"], "safe": s4,
 "paper_title_zh": "多组分共价有机框架（[1+2]/[1+3]多元缩聚构筑六角与四角MC-COFs）",
 "review_paper": False,
 "materials": [
  cof12("MC-COF-TP-E11E72", "E1", "E7", "E1:E7 = 1:2", SEVEN),
  cof12("MC-COF-TP-E12E71", "E1", "E7", "E1:E7 = 2:1", SEVEN),
  cof12("MC-COF-TP-E11E22", "E1", "E2", "E1:E2 = 1:2", SEVEN),
  cof12("MC-COF-TP-E12E21", "E1", "E2", "E1:E2 = 2:1", SEVEN),
  cof12("MC-COF-TP-E22E31", "E2", "E3", "E2:E3 = 2:1", SEVEN),
  cof12("MC-COF-TP-E22E41", "E2", "E4", "E2:E4 = 2:1", SEVEN),
  cof12("MC-COF-TP-E22E71", "E2", "E7", "E2:E7 = 2:1", SEVEN),
  mat("MC-COF-TP-E1E3E7", "SYNTHESIZED", "Methods – General procedure (four-component [1+3] hexagonal)", q_g13,
      [mo("TP", None, "0.022 mmol, 14.9 mg", None),
       mo("E1", None, None, "E1:E3:E7 = 1:1:1"),
       mo("E3", None, None, "E1:E3:E7 = 1:1:1"),
       mo("E7", None, None, "E1:E3:E7 = 1:1:1")],
      {"solvents": [{"name": "mesitylene", "volume_or_ratio": "0.5 ml"},
                    {"name": "dioxane", "volume_or_ratio": "0.5 ml"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 3, "unit": "days"},
       "catalyst": {"name": None, "amount": None},
       "method": "solvothermal boronate condensation, flame-sealed Pyrex tube, three freeze–pump–thaw cycles; acetone wash, 120 °C vacuum drying (yields 82–94%)"},
      [], False, "high",
      "[1+3]通用程序条件齐全（三个 edge units 共0.033 mmol、1/1/1）；正文点明 MC-COF-TP-E1E3E7 即由 TP 与 E1/E3/E7 组成（'consisted of TP knots and three different E1, E3, and E7 linkers'）。各 edge unit 单独用量在SI，未给出。"),
  mat("MC-COF-NiPc-E1E7", "SYNTHESIZED", "Methods – General procedure (three-component [1+2] tetragonal)", q_g22,
      [mo("NiPc", None, "0.022 mmol, 14.9 mg", None),
       mo("E1", None, None, "E1:E7 = 1:1"),
       mo("E7", None, None, "E1:E7 = 1:1")],
      {"solvents": [{"name": "mesitylene", "volume_or_ratio": "0.5 ml"},
                    {"name": "dioxane", "volume_or_ratio": "0.5 ml"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 3, "unit": "days"},
       "catalyst": {"name": None, "amount": None},
       "method": "solvothermal condensation, flame-sealed Pyrex tube, three freeze–pump–thaw cycles; acetone wash, 120 °C vacuum drying"},
      [], False, "high",
      "四角[1+2]通用程序（NiPc 0.022 mmol/14.9 mg + 两个 edge units 共0.044 mmol、1/1）；正文点明 MC-COF-NiPc-E1E7 由 NiPc 与 E1、E7 构成。NiPc/E 单元全名在SI，未给出。"),
 ],
 "missed_zh": "论文共制备53个MC-COFs（Fig.2b–d），brief节选内具名的仅上述9个代表物；E1–E10与NiPc连接体/节点化学全名及各edge unit单独用量仅在 Fig.2a 与 SI（补充NMR/合成），未提取；[1+1]对照 COF-5、TP-COF 系文献材料未列。"
}

for d in (d1, d2, d3, d4):
    out = os.path.join(TR, d["safe"])
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print("wrote", os.path.join(out, "extract.json"))

# ============================================================== self-check
print("\n===== SELF CHECK =====")


def markers_of(excerpt):
    return [(m.start(), m.group()) for m in re.finditer(r"=====.*?=====", excerpt or "")]


def section_at(excerpt, pos):
    cur = "(before first marker)"
    for start, label in markers_of(excerpt):
        if pos >= start:
            cur = label.strip("= ")
        else:
            break
    return cur


fails = []
for safe, brief, full in ((s1, b1, t1), (s2, b2, t2 if False else load_text(s2)),
                          (s3, b3, t3), (s4, b4, load_text(s4))):
    d = json.load(open(os.path.join(TR, safe, "extract.json"), encoding="utf-8"))
    pe = brief.get("paper_excerpt") or ""
    si = brief.get("si_excerpt") or ""
    hay_brief = squash(pe) + "\n" + squash(si) if False else squash(pe + si)
    hay_full = squash(full)
    for m in d["materials"]:
        q = m["evidence_quote"]
        sq = squash(q)
        # (a) verbatim: every 24-char chunk present in briefs/ or text/
        chunks_bad = [q[i:i + 24] for i in range(0, len(sq), 24)
                      if sq[i:i + 24] not in (hay_brief + hay_full)]
        # (b) position
        pos_note = ""
        bad_pos = False
        idx = pe.find(q)
        if idx >= 0:
            sect = section_at(pe, idx)
            pos_note = "brief section=[%s]" % sect
            if "title/abstract" in sect:
                bad_pos = True
        else:
            p = hay_full.find(sq[:60])
            pct = 100.0 * p / max(len(hay_full), 1)
            pos_note = "full-text position=%.1f%%" % pct
            bad_pos = (p < 0) or (pct < 12)
        if chunks_bad or bad_pos:
            fails.append((safe, m["material_name_in_paper"], chunks_bad, pos_note))
        print("%-32s %-22s chunks=%-3s len=%-4d %s%s"
              % (safe, m["material_name_in_paper"][:22], "OK" if not chunks_bad else "FAIL",
                 len(sq), pos_note, "" if not (chunks_bad or bad_pos) else "   <<<< PROBLEM"))

print("\njson validity:", all(
    isinstance(json.load(open(os.path.join(TR, s, "extract.json"), encoding="utf-8")), dict)
    for s in (s1, s2, s3, s4)))
print("OFFENDERS:", len(fails))
for f in fails:
    print(" ", f)
