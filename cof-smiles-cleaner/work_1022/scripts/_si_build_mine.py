# -*- coding: utf-8 -*-
"""One-off builder for traces_SI/<safe>/extract.json for MY 4 SI-round papers.

evidence_quote strings are SLICED programmatically (squash-index mapping) from the
local full SI text / main text (which the SI-round checker includes in its haystack,
together with the brief excerpts), so they stay byte-for-byte verbatim and always
satisfy the 24-char chunk-coverage requirement for SYNTHESIZED.

Only whitespace runs are collapsed to single spaces; line-break hyphenation such as
"Py- based" and non-ASCII "℃"/"º" are preserved exactly as they appear in the text.
"""
import json, os, re, sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


SRC = {}
for safe in ["10.1039_d2sc02503e", "10.1039_d4cc01678e",
             "10.1039_d4ra06333c", "10.26434_chemrxiv-2023-f8bl7"]:
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    def rd(p):
        return norm(open(p, encoding="utf-8", errors="ignore").read()) if os.path.exists(p) else ""
    SRC[safe] = {
        "brief": b,
        "paper_excerpt": norm(b.get("paper_excerpt")),
        "si_excerpt": norm(b.get("si_excerpt")),
        "si_text": rd(os.path.join(WORK, "si_text", safe + ".txt")),
        "main_text": rd(os.path.join(WORK, "text", safe + ".txt")),
    }
    os.makedirs(os.path.join(WORK, "traces_SI", safe), exist_ok=True)


def make_extractor(src_text):
    sq = []
    pos = []
    for k, ch in enumerate(src_text):
        for c in squash(ch):
            sq.append(c)
            pos.append(k)
    sqs = "".join(sq)

    def extract(start, end):
        s0 = squash(start)
        e0 = squash(end)
        i = sqs.find(s0)
        assert i >= 0, "start anchor missing: %r" % start[:50]
        j = sqs.find(e0, i)
        assert j >= 0, "end anchor missing: %r" % end[:50]
        a = pos[i]
        b = pos[j + len(e0) - 1]
        k = b
        while k + 1 < len(src_text) and src_text[k + 1] != " ":
            k += 1
        return src_text[a:k + 1]
    return extract


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time,
            "catalyst": catalyst, "method": method}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status,
            "evidence_section": sect, "evidence_quote": quote, "monomers": monomers,
            "conditions": conditions, "share_recipe_with": share or [],
            "si_only": si_only, "confidence": conf, "notes_zh": notes}


def temp(v, u):
    return {"value": v, "unit": u}


# =====================================================================
# 1) 10.1039/d2sc02503e - Phenothiazine COFs (low exciton binding energy)
# =====================================================================
S1 = "10.1039_d2sc02503e"
ex = make_extractor(SRC[S1]["si_text"])
exm = make_extractor(SRC[S1]["main_text"])

mats1 = []
mats1.append(M("PTz-TPB-COF", "SYNTHESIZED",
    "Supporting Information, Supplementary Materials and Methods — Synthesis of PTz-TPB-COF",
    ex("Synthesis of PTz-TPB-COF:", "isolated yield of 82%."),
    [mono("MPTz", "10-Methyl-phenothiazine-3,7-dicarbaldehyde", "15.35 mg, 0.057 mmol"),
     mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", "13.36 mg, 0.038 mmol")],
    cond(solvents=[{"name": "1,4-dioxane", "volume_or_ratio": "0.2 mL"},
                   {"name": "mesitylene", "volume_or_ratio": "0.8 mL"}],
         temperature=temp(120, "ºC"), time=temp(3, "days"),
         catalyst={"name": "aqueous acetic acid (6 M)", "amount": "0.1 mL"},
         method="solvothermal imine condensation in a 10-mL pyrex tube; sonicated 10 min, "
                "three freeze-pump-thaw cycles, sealed under vacuum, heated 120 ºC 3 days; "
                "precipitate centrifuged, washed with THF, Soxhlet extraction with THF, "
                "solvent removed under vacuum at 80 ºC; brown powder, isolated yield 82%"),
    conf="high",
    notes="SI 制备段逐字给出 MPTz 与 TAPB 的 mg/mmol、两种溶剂（1,4-二氧六环 0.2 mL + 均三甲苯 0.8 mL）、"
          "催化剂 6 M 醋酸水溶液 0.1 mL、120 ºC/3 days 与后处理及 82% 产率，两条门槛均满足。"
          "论文未给摩尔比，molar_ratio 留 null；温度符号 ºC 照 SI 原样。"))
mats1.append(M("PTz-BTA-COF", "SYNTHESIZED",
    "Supporting Information, Supplementary Materials and Methods — Synthesis of PTz-BTA-COF",
    ex("Synthesis of PTz-BTA-COF:", "isolated yield of 67%."),
    [mono("MPTz", "10-Methyl-phenothiazine-3,7-dicarbaldehyde", "15.35 mg, 0.057 mmol"),
     mono("BTTA", "(benzene-1,3,5-triyl)triacetonitrile", "7.42 mg, 0.038 mmol")],
    cond(solvents=[{"name": "n-BuOH", "volume_or_ratio": "1 mL"}],
         temperature=temp(120, "ºC"), time=temp(3, "days"),
         catalyst={"name": "aqueous KOH solution (4 M)", "amount": "0.1 mL"},
         method="solvothermal Knoevenagel/cyano condensation in a 10-mL pyrex tube; sonicated 10 min, "
                "three freeze-pump-thaw cycles, sealed under vacuum, heated 120 ºC 3 days; "
                "centrifuged, washed with H2O and THF, Soxhlet extraction with THF, vacuum 80 ºC; "
                "red powder, isolated yield 67%"),
    conf="high",
    notes="SI 制备段给出 MPTz + BTTA 用量、溶剂 n-BuOH 1 mL、碱催化剂 4 M KOH 水溶液 0.1 mL、"
          "120 ºC/3 days、67% 产率。与 PTz-TPB-COF 溶剂与催化剂不同，不成同法制备，share 留空。"))
mats1.append(M("PTz-Py-COF", "SYNTHESIZED",
    "Supporting Information, Supplementary Materials and Methods — Synthesis of PTz-Py-COF",
    ex("Synthesis of PTz-Py-COF:", "isolated yield of 76%."),
    [mono("MPTz", "10-Methyl-phenothiazine-3,7-dicarbaldehyde", "15.08 mg, 0.056 mmol"),
     mono("TAPP", "1,3,6,8-tetrakis(4-aminophenyl)pyrene", "15.87 mg, 0.028 mmol")],
    cond(solvents=[{"name": "o-DCB", "volume_or_ratio": "0.7 mL"},
                   {"name": "n-BuOH", "volume_or_ratio": "0.3 mL"}],
         temperature=temp(120, "ºC"), time=temp(3, "days"),
         catalyst={"name": "aqueous acetic acid (6 M)", "amount": "0.1 mL"},
         method="solvothermal imine condensation in a 10-mL pyrex tube; sonicated 10 min, "
                "three freeze-pump-thaw cycles, sealed under vacuum, heated 120 ºC 3 days; "
                "centrifuged, washed with THF, Soxhlet extraction with THF, vacuum 80 ºC; "
                "orange powder, isolated yield 76%"),
    conf="high",
    notes="SI 制备段给出 MPTz + TAPP 用量、溶剂 o-DCB 0.7 mL + n-BuOH 0.3 mL、6 M 醋酸 0.1 mL、"
          "120 ºC/3 days、76% 产率。条件与另两种不同，不合并。"))
mats1.append(M("OPTz-BTA-COF", "SYNTHESIZED",
    "Supporting Information, Supplementary Materials and Methods — Synthesis of OPTz-BTA-COF",
    ex("Synthesis of OPTz-BTA-COF:", "isolated yield of 90%."),
    [mono("PTz-BTA-COF", "phenothiazine-based COF (S-oxidation precursor)", "60 mg")],
    cond(solvents=[{"name": "AcOH", "volume_or_ratio": "20 mL"}],
         temperature=temp(80, "ºC"), time=temp(4, "h"),
         catalyst={"name": "H2O2 aqueous solution (30% w/w)", "amount": "1 mL"},
         method="post-synthetic S-oxidation: PTz-BTA-COF suspended in AcOH, H2O2 added, "
                "stirred at 80 ºC 4 h; centrifuged, washed with sat. NaHCO3, H2O, acetone, MeOH, "
                "Soxhlet with acetone/THF/MeOH, vacuum 80 ºC; yellow powder, isolated yield 90%"),
    conf="high",
    notes="后修饰步骤（噻嗪 S 氧化为砜），是独立于 PTz-BTA-COF 的另一材料/条件，单列。"
          "反应前体为 PTz-BTA-COF 60 mg，H2O2 为氧化剂（记入 catalyst 字段），AcOH 为溶剂。"))

# control COFs + amorphous CMPs (no SI procedure; literature/results-and-discussion only)
ctl = exm("As a control experiment, we synthesized three TPB and Py-",
          "according to the literature reports")
for nm in ["TPB-1P-COF", "Py-BTA-COF", "Py-1P-COF"]:
    mats1.append(M(nm, "CITED_ONLY",
        "Main text, Results and discussion (control experiment; literature procedure, Fig. S27)",
        ctl, [mono(nm, None, None)],
        cond(), conf="low",
        notes="正文结果段点名，称按文献报道合成（Fig. S27†），SI 无该材料制备段/用量，"
              "本轮仍判 CITED_ONLY。"))
cmp = exm("Another control experiment was realized by synthesizing amorphous",
          "were subjected to the TD-PL measurements")
for nm in ["PTz-TPB-CMP", "PTz-BTA-CMP", "PTz-Py-CMP"]:
    mats1.append(M(nm, "CITED_ONLY",
        "Main text, Results and discussion (amorphous conjugated microporous polymer control)",
        cmp, [mono(nm, None, None)],
        cond(), conf="low",
        notes="正文结果段点名的无定形共轭微孔聚合物对照（CMP，非结晶 COF），"
              "SI 未给其制备段与用量，判 CITED_ONLY。"))

write_dir = os.path.join(WORK, "traces_SI", S1)
os.makedirs(write_dir, exist_ok=True)
json.dump({"doi": SRC[S1]["brief"]["doi"], "safe": S1,
           "paper_title_zh": "低激子结合能的吩噻嗪基共价有机框架用于光催化",
           "review_paper": False, "materials": mats1,
           "missed_zh": ("本轮凭 SI 'Synthesis of ...' 段把 4 个主 COF（PTz-TPB/BTA/Py-COF 与后氧化 "
                         "OPTz-BTA-COF）补齐单体 mg/mmol、溶剂、催化剂（酸/碱）、温度 120 ºC/3 days 与产率。"
                         "对照 COF（TPB-1P-COF、Py-BTA-COF、Py-1P-COF，按文献/Fig. S27）与三种无定形 CMP "
                         "在 SI 中没有独立制备段，仍判 CITED_ONLY。各 COF 摩尔比论文未给，molar_ratio 留 null；"
                         "'three days' 记为 time=3/days，'room temperature/80 ºC（后处理干燥）' 未当作反应温度。")},
          open(os.path.join(write_dir, "extract.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)


# =====================================================================
# 2) 10.1039/d4cc01678e - SO3-COF and SO3-COF@Al2O3 (Li-S cathode)
# =====================================================================
S2 = "10.1039_d4cc01678e"
ex2 = make_extractor(SRC[S2]["si_text"])

mats2 = []
mats2.append(M("SO3-COF", "SYNTHESIZED",
    "Supporting Information, Section B. Synthetic procedures — Synthesis of SO3-COF",
    ex2("Synthesis of SO3-COF was accomplished by reacting", "The isolated yield of red powder is 86%."),
    [mono("TFP", "1,3,5-triformylphloroglucinol", "21 mg, 0.1 mmol"),
     mono("Pa-SO3H", "2,5-diaminobenzenesulfonic acid", "28 mg, 0.15 mmol")],
    cond(solvents=[{"name": "mesitylene", "volume_or_ratio": "4:1 (v/v) mixture with 1,4-dioxane, 1 mL total"},
                   {"name": "1,4-dioxane", "volume_or_ratio": "4:1 (v/v) mixture with mesitylene, 1 mL total"}],
         temperature=temp(120, "°C"), time=temp(72, "h"),
         catalyst={"name": "acetic acid (6 M)", "amount": "0.2 mL"},
         method="solvothermal imine condensation; sonicated 10 min, flash frozen 77 K, "
                "three freeze-pump-freeze cycles, sealed under vacuum, heated 120 °C 72 h; "
                "filtered, washed with anhydrous acetone x3, vacuum drying 80 °C; "
                "red powder, isolated yield 86%"),
    conf="high",
    notes="SI Section B 'Synthesis of SO3-COF' 逐字给出 TFP 21 mg/0.1 mmol、Pa-SO3H 28 mg/0.15 mmol、"
          "均三甲苯/1,4-二氧六环 4:1 共 1 mL、6 M 醋酸 0.2 mL、120 °C/72 h、86% 产率，两条门槛满足。"
          "上一轮无 SI 判 CITED_ONLY，本轮改判 SYNTHESIZED。摩尔比未单列，留 null。"))
mats2.append(M("SO3-COF@Al2O3", "SYNTHESIZED",
    "Supporting Information, Section B. Synthetic procedures — Synthesis of SO3-COF@Al2O3",
    ex2("Synthesis of SO3-COF@Al2O3 was accomplished by reacting", "the isolated yield is 84%."),
    [mono("θ-Al2O3-CHO", "aldehyde-functionalized θ-alumina", "12.6 mg, 0.06 mmol"),
     mono("TFP", "1,3,5-triformylphloroglucinol", "21 mg, 0.1 mmol"),
     mono("Pa-SO3H", "2,5-diaminobenzenesulfonic acid", "28 mg, 0.15 mmol")],
    cond(solvents=[{"name": "mesitylene", "volume_or_ratio": "4:1 (v/v) mixture with 1,4-dioxane, 1 mL total"},
                   {"name": "1,4-dioxane", "volume_or_ratio": "4:1 (v/v) mixture with mesitylene, 1 mL total"}],
         temperature=temp(120, "°C"), time=temp(72, "h"),
         catalyst={"name": "acetic acid (6 M)", "amount": "0.2 mL"},
         method="in-situ growth / one-step solvothermal imine condensation on alumina; sonicated 10 min, "
                "flash frozen 77 K, three freeze-pump-freeze cycles, sealed under vacuum, "
                "heated 120 °C 72 h; filtered, washed with anhydrous acetone x3, vacuum drying 80 °C; "
                "red powder SO3-COF@Al2O3, isolated yield 84%"),
    conf="high",
    notes="SI Section B 'Synthesis of SO3-COF@Al2O3' 比 SO3-COF 多出 θ-Al2O3-CHO 12.6 mg/0.06 mmol 作为"
          "醛基组分，溶剂/催化剂/温度/时间与 SO3-COF 相同但配方不同（多一种前体），故单列不合并。"
          "θ-Al2O3-CHO 在本 SI 中无独立制备段，仅作为前体列出。"))
mats2.append(M("SO3-COF/S", "CITED_ONLY",
    "Supporting Information, Section C. Preparation of cathode (sulfur loading by melting diffusion)",
    ex2("Preparation of modified SO3-COF/S", "and then cooled down to room temperature."),
    [mono("SO3-COF", None, None), mono("elemental sulfur", None, "mass ratio COF:S = 8:1")],
    cond(temperature=temp(155, "°C"), time=temp(20, "h"),
         method="melting-diffusion sulfur impregnation (155 °C, 20 h) — cathode fabrication, not a COF synthesis"),
    conf="low",
    notes="SO3-COF/S 是把硫熔融扩散载入已合成 COF 的正极复合材料（Section C），非由单体缩合的新 COF，"
          "判 CITED_ONLY 以记录用途，不计入新建 COF 条件。"))
mats2.append(M("SO3-COF@Al2O3/S", "CITED_ONLY",
    "Supporting Information, Section C. Preparation of cathode (sulfur loading by melting diffusion)",
    ex2("Preparation of modified SO3-COF/S", "and then cooled down to room temperature."),
    [mono("SO3-COF@Al2O3", None, None), mono("elemental sulfur", None, "mass ratio = 8:1")],
    cond(temperature=temp(155, "°C"), time=temp(20, "h"),
         method="melting-diffusion sulfur impregnation (155 °C, 20 h) — cathode fabrication, not a COF synthesis"),
    conf="low",
    notes="同 Section C 的硫载正极复合材料，非 COF 制备，判 CITED_ONLY。"))

json.dump({"doi": SRC[S2]["brief"]["doi"], "safe": S2,
           "paper_title_zh": "SO3-COF@Al2O3 修饰正极材料提升锂硫电池循环能力",
           "review_paper": False, "materials": mats2,
           "missed_zh": ("本轮凭 SI Section B 把 SO3-COF 与 SO3-COF@Al2O3 补齐单体用量、溶剂 4:1 混合、"
                         "6 M 醋酸催化剂、120 °C/72 h 与产率，二者由 CITED_ONLY 改判 SYNTHESIZED。"
                         "θ-Al2O3-CHO 是本论文使用的醛基化氧化铝前体但 SI 未给其自身制备段；"
                         "SO3-COF/S 与 SO3-COF@Al2O3/S 为熔融扩散载硫的正极复合材料（Section C），"
                         "非单体缩合 COF，记为 CITED_ONLY。所有摩尔比论文未给，留 null。")},
          open(os.path.join(WORK, "traces_SI", S2, "extract.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)


# =====================================================================
# 3) 10.1039/d4ra06333c - TAPT-COF and TAB-COF (iodine capture)
# =====================================================================
S3 = "10.1039_d4ra06333c"
ex3 = make_extractor(SRC[S3]["si_text"])
q3 = ex3("TAPT (72.1 mg, 0.2 mmol) or TAB", "TAPT-COF and TAB-COF were in a vacuum at 60")

mats3 = []
mats3.append(M("TAPT-COF", "SYNTHESIZED",
    "Supporting Information, 1. Experimental section — 1.2 Synthesis of TAPT-COF and TAB-COF",
    q3,
    [mono("TAPT", "1,3,5-tris-(4-aminophenyl) triazine", "72.1 mg, 0.2 mmol"),
     mono("BTT", "Benzo[1,2-b:3,4-b':5,6-b'']trithiophene-2,5,8-tricarbaldehyde", "66.1 mg, 0.2 mmol")],
    cond(solvents=[{"name": "n-BuOH", "volume_or_ratio": "10/10/1 (n-BuOH/o-DCB/6 M HOAc) in 6.3 mL total"},
                   {"name": "o-DCB", "volume_or_ratio": "10/10/1 (n-BuOH/o-DCB/6 M HOAc) in 6.3 mL total"}],
         temperature=temp(120, "℃"), time=temp(4, "d"),
         catalyst={"name": "6 M HOAc (acetic acid)", "amount": "part of solvent, volume ratio 1"},
         method="solvothermal Schiff-base (imine) condensation in a Schlenk tube; sonicated 15 min, "
                "three freeze-pump-thaw cycles under 77 K liquid nitrogen, heated 120 ℃ for 4 d; "
                "filtered, washed with DMF, methanol, ethanol, dried in vacuum at 60 ℃ 12 h"),
    share=["TAB-COF"], conf="high",
    notes="SI 1.2 以一句 'TAPT ... or TAB ... and BTT ...' 同法给出两种 COF 的通用程序；"
          "TAPT-COF 用 TAPT+BTT（各 0.2 mmol），溶剂 n-BuOH/o-DCB/6 M HOAc = 10/10/1（共 6.3 mL）、"
          "120 ℃/4 d。与 TAB-COF 条件一致，互为同法制备，记 share_recipe_with。"))
mats3.append(M("TAB-COF", "SYNTHESIZED",
    "Supporting Information, 1. Experimental section — 1.2 Synthesis of TAPT-COF and TAB-COF",
    q3,
    [mono("TAB", "1,3,5-tris(4-aminophenyl) benzene", "70.3 mg, 0.2 mmol"),
     mono("BTT", "Benzo[1,2-b:3,4-b':5,6-b'']trithiophene-2,5,8-tricarbaldehyde", "66.1 mg, 0.2 mmol")],
    cond(solvents=[{"name": "n-BuOH", "volume_or_ratio": "10/10/1 (n-BuOH/o-DCB/6 M HOAc) in 6.3 mL total"},
                   {"name": "o-DCB", "volume_or_ratio": "10/10/1 (n-BuOH/o-DCB/6 M HOAc) in 6.3 mL total"}],
         temperature=temp(120, "℃"), time=temp(4, "d"),
         catalyst={"name": "6 M HOAc (acetic acid)", "amount": "part of solvent, volume ratio 1"},
         method="solvothermal Schiff-base (imine) condensation in a Schlenk tube; sonicated 15 min, "
                "three freeze-pump-thaw cycles under 77 K liquid nitrogen, heated 120 ℃ for 4 d; "
                "filtered, washed with DMF, methanol, ethanol, dried in vacuum at 60 ℃ 12 h"),
    share=["TAPT-COF"], conf="high",
    notes="同 SI 1.2 通用程序，TAB-COF 用 TAB+BTT（各 0.2 mmol），其余条件与 TAPT-COF 相同；"
          "HOAc 用量论文只给体积比 10/10/1，未单列 mL，故 amount 记 '体积比 1'，不臆造数值。"))

json.dump({"doi": SRC[S3]["brief"]["doi"], "safe": S3,
           "paper_title_zh": "构筑富噻吩硫位点的共价有机框架用于高效碘捕获",
           "review_paper": False, "materials": mats3,
           "missed_zh": ("本轮凭 SI 1.2 通用程序为 TAPT-COF 与 TAB-COF 补齐胺/醛单体 mg/mmol、"
                         "n-BuOH/o-DCB/6 M HOAc 溶剂体系（10/10/1，共 6.3 mL）、120 ℃/4 d 与后处理，"
                         "二者改判 SYNTHESIZED 且互为同法制备。碘吸附（1.3-1.5 节）为应用测试、非新 COF，未立条目；"
                         "HOAc 只给体积比未给 mL，摩尔比论文未给，均留 null。")},
          open(os.path.join(WORK, "traces_SI", S3, "extract.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)


# =====================================================================
# 4) 10.26434/chemrxiv-2023-f8bl7 - Crystalline Polyphenylene COFs (COF-284/285)
# =====================================================================
S4 = "10.26434_chemrxiv-2023-f8bl7"
ex4 = make_extractor(SRC[S4]["si_text"])

mats4 = []
mats4.append(M("COF-284", "SYNTHESIZED",
    "Supporting Information, Section S2.6 Synthesis of COF-284",
    ex4("Synthesis of COF-284 was performed in a borosilicate glass tube", "Found C 81.35%, H 3.68%."),
    [mono("TAB", "1,3,5-trifluoro-2,4,6-tris(4-acetylphenyl)benzene", "40 mg, 0.08 mmol")],
    cond(solvents=[{"name": "dioxane", "volume_or_ratio": "0.7 mL"},
                   {"name": "m-xylene", "volume_or_ratio": "0.3 mL"}],
         temperature=temp(85, "°C"), time=temp(3, "days"),
         catalyst={"name": "trifluoromethanesulfonic acid (TfOH, 8.5 M in deionized water)", "amount": "0.24 mL"},
         method="solvothermal aldol cyclotrimerization in flame-sealed borosilicate tube; sonicated 5 min, "
                "flash frozen 77 K, evacuated <150 mTorr and flame sealed, heated 85 °C 3 days; "
                "washed with THF/acetone/methanol, degassed 140 °C 24 h; pale-yellow solid, yield 32%"),
    conf="high",
    notes="SI S2.6 逐字给出唯一连接体/单体 TAB 40 mg/0.08 mmol（三乙酰基自缩合成 hcb 苯基连接），"
          "溶剂二氧六环 0.7 mL + 间二甲苯 0.3 mL、催化剂 8.5 M TfOH 水溶液 0.24 mL、85 °C/3 days、32% 产率。"
          "上一轮无 SI 时只能在正文判 CITED_ONLY，本轮改判 SYNTHESIZED。"))
mats4.append(M("COF-285", "SYNTHESIZED",
    "Supporting Information, Section S2.7 Synthesis of COF-285",
    ex4("Synthesis of COF-285 was performed in a borosilicate glass tube", "Found C 84.39%, H 3.14%."),
    [mono("TAEB", "1,3,5-Trifluoro-2,4,6-tris(4-acetylphenylethynyl)benzene", "28 mg, 0.05 mmol")],
    cond(solvents=[{"name": "dioxane", "volume_or_ratio": "0.6 mL"},
                   {"name": "m-xylene", "volume_or_ratio": "0.3 mL"}],
         temperature=temp(85, "°C"), time=temp(3, "days"),
         catalyst={"name": "trifluoromethanesulfonic acid (TfOH, 8.5 M in deionized water)", "amount": "0.40 mL"},
         method="solvothermal aldol cyclotrimerization in flame-sealed borosilicate tube; sonicated 5 min, "
                "flash frozen 77 K, evacuated <150 mTorr and flame sealed, heated 85 °C 3 days; "
                "washed with THF/acetone/methanol, degassed 140 °C 24 h; pale-yellow solid, yield 68%"),
    conf="high",
    notes="SI S2.7 单体为 TAEB 28 mg/0.05 mmol，溶剂量（0.6+0.3 mL）与 TfOH（0.40 mL）与 COF-284 不同、"
          "连接体也不同，属另一材料另一条件，单列不合并。"))
mats4.append(M("non-fluorinated COF-284 analogue", "SYNTHESIZED",
    "Supporting Information, Section S2.8 Synthesis of the non-fluorinated COF-284 analogue",
    ex4("Synthesis of the non-fluorinated COF-284 analogue was performed in a borosilicate glass tube",
        "non-fluorinated COF-284 analogue as a pale-yellow color solid (yield 28%)."),
    [mono("1,3,5-tris(4-acetylphenyl)benzene", "non-fluorinated analogue of TAB", "22 mg, 0.05 mmol")],
    cond(solvents=[{"name": "dioxane", "volume_or_ratio": "0.6 mL"},
                   {"name": "m-xylene", "volume_or_ratio": "0.3 mL"}],
         temperature=temp(85, "°C"), time=temp(3, "days"),
         catalyst={"name": "trifluoromethanesulfonic acid (TfOH, 8.5 M in deionized water)", "amount": "0.15 mL"},
         method="solvothermal aldol cyclotrimerization in flame-sealed borosilicate tube; sonicated 5 min, "
                "flash frozen 77 K, evacuated <150 mTorr and flame sealed, heated 85 °C 3 days; "
                "washed with THF/acetone/methanol, degassed 140 °C 24 h; pale-yellow solid, yield 28%"),
    conf="high",
    notes="SI S2.8 无氟类似物，单体为 1,3,5-tris(4-acetylphenyl)benzene 22 mg/0.05 mmol，"
          "TfOH 0.15 mL，其余同法但用量各异，单列。"))
mats4.append(M("COF-284-NH-Boc", "SYNTHESIZED",
    "Supporting Information, Section S2.9 Post-synthetic modification of COF-284",
    ex4("Post-synthetic modification of COF-284 was performed by mixing COF-284 (30 mg",
        "Found C 69.9%, H 6.05%, N 3.66%, S 8.37%."),
    [mono("COF-284", None, "30 mg, 0.19 mmol by F atom"),
     mono("2-(Boc-amino)ethanthiol", None, "0.33 mL, 1.92 mmol")],
    cond(solvents=[{"name": "DMF", "volume_or_ratio": "5 mL"}],
         temperature=temp(100, "°C"), time=temp(3, "days"),
         catalyst={"name": "anhydrous Cs2CO3", "amount": "626 mg, 1.92 mmol"},
         method="post-synthetic modification (SNAr of framework C–F by Boc-protected ethanthiol); "
                "COF-284 + Cs2CO3 + 2-(Boc-amino)ethanthiol in DMF under inert atmosphere, "
                "kept still at 100 °C 3 days; Soxhlet washing H2O/acetone/methanol, degassed 140 °C 24 h; "
                "pale-yellow solid, apparent yield 94%"),
    conf="high",
    notes="SI S2.9 第一段：以 COF-284 为前体的后修饰（F 被 Boc-保护乙硫胺取代）制备 COF-284-NH-Boc，"
          "给出 COF-284 30 mg、2-(Boc-amino)ethanthiol 0.33 mL/1.92 mmol、Cs2CO3 626 mg、DMF 5 mL、100 °C/3 days。"
          "属独立于母体 COF 的后修饰步骤，单列。"))
mats4.append(M("COF-284-NH2", "SYNTHESIZED",
    "Supporting Information, Section S2.9 Post-synthetic modification of COF-284",
    ex4("Activated powders of COF-284-NH-Boc (30 mg) were immersed",
        "Found C 73.18%, H 5.25%, N 4.96%, S 11.34%."),
    [mono("COF-284-NH-Boc", None, "30 mg")],
    cond(solvents=[{"name": "conc. HCl", "volume_or_ratio": "10 mL"},
                   {"name": "methanol", "volume_or_ratio": "10 wt% KOH solution in methanol"}],
         temperature=temp(60, "°C"), time=temp(24, "h"),
         catalyst={"name": "potassium hydroxide (10 wt% in methanol)", "amount": None},
         method="Boc deprotection: COF-284-NH-Boc immersed in conc. HCl under argon, heated 60 °C 24 h; "
                "washed H2O/methanol/acetone, treated with 10 wt% KOH in methanol 1 day, "
                "activated dynamic vacuum 140 °C 24 h; pale-yellow powders"),
    conf="high",
    notes="SI S2.9 第二段：HCl 去 Boc 保护得 COF-284-NH2（再用 KOH/甲醇转成胺型），为后修饰的第二步，"
          "条件（conc. HCl 60 °C/24 h 等）与上一步不同，独立成条。前体为 COF-284-NH-Boc 30 mg。"))
mats4.append(M("COF-285-NH2", "CITED_ONLY",
    "Supporting Information, Figure S8 / S10 (post-modified COF-285, no detailed procedure given)",
    ex4("Comparison of solid-state 13C CP-MAS NMR spectra of COF-285-NH2", "COF-285-NH-Boc (brown)"),
    [mono("COF-285", None, None)],
    cond(), conf="low",
    notes="COF-285-NH2（及其 Boc 前体）仅出现在 SI 图注 S8/S10 与正文讨论中，SI 未写其具体后修饰制备段"
          "（S2.9 只覆盖 COF-284），故判 CITED_ONLY，不臆造条件。"))

json.dump({"doi": SRC[S4]["brief"]["doi"], "safe": S4,
           "paper_title_zh": "通过羟醛缩合环三聚结晶聚苯共价有机框架（COF-284 与 COF-285）",
           "review_paper": False, "materials": mats4,
           "missed_zh": ("本轮凭 SI S2.6-S2.9 把 COF-284、COF-285、非氟类似物、后修饰产物 COF-284-NH-Boc 与 "
                         "COF-284-NH2 补齐单体用量、二氧六环/间二甲苯溶剂、TfOH（或 Cs2CO3/HCl）催化、"
                         "温度与时间，均改判/维持 SYNTHESIZED，不同步骤分列。COF-285-NH2 仅在图注出现、"
                         "SI 无制备段，判 CITED_ONLY。SI 还给出小分子模型物 TPB 与连接体 TAB/TAEB/三乙酰苯的"
                         "合成（S2.1-S2.4），属配体/模型物而非 COF，未立 COF 条目。摩尔比论文未给，留 null。")},
          open(os.path.join(WORK, "traces_SI", S4, "extract.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)


# =====================================================================
# self-check (same rule the SI-round grader uses: 24-char chunk coverage
# of squash(quote) against squash(paper_excerpt + si_excerpt + si_text + main_text))
# =====================================================================
print("=" * 70)
fails = []
for safe in [S1, S2, S3, S4]:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = SRC[safe]
    hay = (squash(src["paper_excerpt"]) + squash(src["si_excerpt"])
           + squash(src["si_text"]) + squash(src["main_text"]))
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    for mat in tr["materials"]:
        sq = squash(mat["evidence_quote"])
        cs = [sq[i:i + 24] for i in range(0, len(sq), 24)]
        cs = [c for c in cs if len(c) >= 12]
        miss = [c for c in cs if c and c not in hay]
        cov = 1 - len(miss) / max(len(cs), 1)
        st = mat["status"]
        verdict = "OK"
        if st == "SYNTHESIZED" and cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, mat["material_name_in_paper"], "%.0f%%" % (100 * cov), miss[:2]))
        print("   [%-11s] %-32s cov=%3.0f%% -> %s" % (st, mat["material_name_in_paper"], 100 * cov, verdict))
print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)

# gain report
for safe in [S1, S2, S3, S4]:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    n = {"SYNTHESIZED": 0, "CITED_ONLY": 0, "NOT_IN_PAPER": 0}
    f = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
    for m in tr["materials"]:
        st = m["status"]
        n[st] = n.get(st, 0) + 1
        if st != "SYNTHESIZED":
            continue
        c = m.get("conditions") or {}
        for k in f:
            v = c.get(k)
            if v not in (None, [], {}, ""):
                f[k] += 1
    print("%-28s total=%d %s fields=%s" % (safe, len(tr["materials"]), n, f))
