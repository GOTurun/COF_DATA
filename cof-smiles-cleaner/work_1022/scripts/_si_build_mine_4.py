# -*- coding: utf-8 -*-
"""Build traces_SI/<safe>/extract.json for MY 4 SI-round papers.

evidence_quote strings are SLICED programmatically from the brief's paper_excerpt /
si_excerpt (or, when the brief window truncates them, the local SI/main text) so they
stay byte-for-byte verbatim; only whitespace runs are collapsed to single spaces, which
is what squash()/quote_coverage() ignore anyway. A slice never crosses '===== ... ====='.
"""
import copy, json, os, re, sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def load(safe):
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    src = {"paper_excerpt": norm(b.get("paper_excerpt")), "si_excerpt": norm(b.get("si_excerpt"))}
    for key, path in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
                      ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
        src[key] = norm(open(path, encoding="utf-8", errors="ignore").read()) if os.path.exists(path) else ""
    return b, src


def cut(src, a, b):
    for i in range(len(src)):
        if not src.startswith(a, i):
            continue
        j = src.find(b, i)
        if j < 0:
            continue
        out = src[i:j + len(b)]
        if "=====" not in out:
            return out
    raise AssertionError("no marker-free slice for anchors: %r ... %r" % (a, b))


PRIORITY = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
ORIG, BRIEFS, SOURCES = {}, {}, {}

SAFES = ["10.1039_c5cc10221a", "10.1039_c7py01927k", "10.1039_c8dt05056b", "10.1039_c8sc04518f"]
for _s in SAFES:
    _b, _src = load(_s)
    BRIEFS[_s] = _b
    ORIG[_s] = _src


def slice_quote(safe, a, b):
    src = ORIG[safe]
    for key in PRIORITY:
        text = src.get(key) or ""
        if not text:
            continue
        try:
            return cut(text, a, b), key
        except AssertionError:
            continue
    raise AssertionError("quote anchors found in no source for %s: %r" % (safe, a[:60]))


def Q(safe, a, b):
    q, key = slice_quote(safe, a, b)
    SOURCES.setdefault(safe, []).append((a[:44], key))
    return q


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time, "catalyst": catalyst, "method": method}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False, conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only, "confidence": conf, "notes_zh": notes}


def write(safe, obj):
    d = os.path.join(WORK, "traces_SI", safe)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(obj["materials"]), "materials")


# =====================================================================
# 1) 10.1039/c5cc10221a  crystallization of amorphous imine network -> TAPB-PDA COF
# =====================================================================
S1 = "10.1039_c5cc10221a"
q_cof = Q(S1, "General conditions for homogeneous synthesis of TAPB-PDA COF.", "yielding a yellow powder. (66 mg, 85 % yield)")
q_am = Q(S1, "Homogeneous synthesis of TAPB-PDA amorphous network.", "yielding a yellow powder. (0.41 mg, 95 % yield)")
q_conv = Q(S1, "Conversion of amorphous network to TAPB-PDA COF.", "yielding a yellow powder. (60 mg, 75% yield)")

TAPB_FULL = "1,3,5-tris(4-aminophenyl)benzene"
PDA_FULL = "terephthalaldehyde (spelled 'terephthaldehyde' in the SI)"
mats1 = [
    M("TAPB-PDA COF", "SYNTHESIZED",
      "Supporting Information, II. Experimental Protocols - General conditions for homogeneous synthesis of TAPB-PDA COF",
      q_cof,
      [mono("TAPB", TAPB_FULL, "55 mg, 0.16 mmol"), mono("terephthalaldehyde (PDA)", PDA_FULL, "31 mg, 0.23 mmol")],
      cond(solvents=[{"name": "dioxane / mesitylene", "volume_or_ratio": "4:1 v/v, 6.3 mL"},
                     {"name": "distilled H2O", "volume_or_ratio": "1.2 mL"}],
           temperature={"value": 70, "unit": "\u02daC"},
           time={"value": 72, "unit": "h"},
           catalyst={"name": "glacial CH3CO2H (acetic acid)", "amount": "1.8 mL"},
           method=("imine (Schiff-base) condensation in a sealed scintillation vial: TAPB + PDA dissolved in 6.3 mL "
                   "dioxane/mesitylene (4:1) by heating to 70 \u02daC for 3 min then cooled to room temperature, distilled "
                   "H2O and glacial CH3CO2H added, suspension sealed and heated at 70 \u02daC for 72 h; COF isolated by "
                   "filtration, rinsed with toluene, dried under vacuum; yellow powder (66 mg, 85% yield)")),
      conf="high",
      notes="上一轮无 SI 只能在正文结果段见到 TAPB-PDA COF 而判 CITED_ONLY；本轮 brief 的 si_excerpt 逐字给出 'General "
            "conditions for homogeneous synthesis' 制备段（TAPB 55 mg/0.16 mmol + PDA 31 mg/0.23 mmol、dioxane/mesitylene "
            "4:1 6.3 mL、H2O 1.2 mL、冰醋酸 1.8 mL、封瓶 70 \u02daC/72 h、85% 产率），两条门槛满足，改判 SYNTHESIZED。"
            "论文给 mg/mmol 但未写摩尔比，molar_ratio 留 null；SI 把对苯二甲醛拼作 'terephthaldehyde'，全名按正文 "
            "terephthalaldehyde 填写。"),
    M("TAPB-PDA amorphous network", "SYNTHESIZED",
      "Supporting Information, II. Experimental Protocols - Homogeneous synthesis of TAPB-PDA amorphous network",
      q_am,
      [mono("TAPB", TAPB_FULL, "100 mg, 0.28 mmol"), mono("terephthalaldehyde (PDA)", PDA_FULL, "57 mg, 0.43 mmol")],
      cond(solvents=[{"name": "dioxane / mesitylene", "volume_or_ratio": "4:1 v/v, 11.4 mL"},
                     {"name": "distilled H2O", "volume_or_ratio": "2.3 mL"}],
           temperature=None,
           time={"value": 15, "unit": "min"},
           catalyst={"name": "glacial CH3CO2H (acetic acid)", "amount": "3.4 mL"},
           method=("rapid kinetic precipitation of the amorphous imine network (distinct from the 72 h crystalline COF "
                   "growth): larger-scale TAPB + PDA dissolved in 11.4 mL dioxane/mesitylene (4:1) by heating to 70 \u02daC "
                   "for 3 min then cooled to room temperature, distilled H2O and glacial CH3CO2H added, solid isolated by "
                   "filtration after only 15 min, rinsed with toluene, dried under vacuum; yellow powder (SI prints '0.41 "
                   "mg', 95% yield)")),
      conf="high",
      notes="无定形前体是独立形态、独立条件（放大投料 100 mg/57 mg、11.4 mL、并在加酸加水后仅 15 min 就过滤分离），按规则"
            "不与结晶 COF 合并；正文也描述该无定形固体（15 min 产率 95%）。反应/沉淀在冷却到室温后进行，SI 未给数值温度，"
            "temperature 留 null（70 \u02daC 仅用于 3 min 助溶，已写进 method）；SI 质量印作 '0.41 mg'（与 95% 产率不符），"
            "照抄不猜。molar_ratio 未给，留 null。"),
    M("TAPB-PDA COF (from amorphous network conversion)", "SYNTHESIZED",
      "Supporting Information, II. Experimental Protocols - Conversion of amorphous network to TAPB-PDA COF",
      q_conv,
      [mono("TAPB-PDA amorphous network", None, "80 mg")],
      cond(solvents=[{"name": "dioxane / mesitylene", "volume_or_ratio": "4:1 v/v, 6.4 mL"},
                     {"name": "distilled H2O", "volume_or_ratio": "1.3 mL"}],
           temperature={"value": 70, "unit": "\u02daC"},
           time={"value": 48, "unit": "h"},
           catalyst={"name": "glacial CH3CO2H (acetic acid)", "amount": "1.9 mL"},
           method=("resubjection / amorphous-to-crystalline conversion (no additional monomers): preformed amorphous "
                   "network 80 mg in 6.4 mL dioxane/mesitylene (4:1), distilled H2O and glacial CH3CO2H added, suspension "
                   "heated at 70 \u02daC for 48 h under atmospheric pressure; COF isolated by filtration, rinsed with "
                   "toluene, dried under vacuum; yellow powder (60 mg, 75% yield)")),
      conf="high",
      notes="无定形网络再结晶为 COF 是一个独立步骤（不加单体、常压 48 h），按规则单独立条、不抄母体投料。SI 给出无定形前体 "
            "80 mg、dioxane/mesitylene 4:1 6.4 mL、H2O 1.3 mL、冰醋酸 1.9 mL、70 \u02daC/48 h、75% 产率。此处单体栏只填"
            "前体网络（无外加醛/胺单体）。温度 70 \u02daC 是再生长温度。"),
]
write(S1, {"doi": BRIEFS[S1]["doi"], "safe": S1,
           "paper_title_zh": "无定形亚胺键合聚合物网络结晶生成二维共价有机框架（TAPB-PDA COF）的机理研究",
           "review_paper": False, "materials": mats1,
           "missed_zh": ("本轮用 SI 把 TAPB-PDA COF 从 CITED_ONLY 改判 SYNTHESIZED 并补齐单体投料、dioxane/mesitylene 比例、"
                         "水与冰醋酸用量、70 \u02daC 温度与 72 h 时间；另立两条独立步骤条目：无定形前体（15 min 动力学沉淀、"
                         "放大投料）与无定形→COF 再结晶（80 mg 前体、48 h）。正文还有一节 'Conditional survey of acetic acid "
                         "and water'（0-0.3 mL 水 / 0-0.4 mL 醋酸的条件筛选，70 \u02daC/3 days）属参数筛选、未命名新材料，"
                         "故未单独立条。单体只给 mg/mmol、未给摩尔比，molar_ratio 一律留 null。")})

# =====================================================================
# 2) 10.1039/c7py01927k  heteropore COFs from C2v + D3h blocks
# =====================================================================
S2 = "10.1039_c7py01927k"
q_tpta = Q(S2, "Procedure for the preparation of COF-TTTA-TPTA.", "Found: C, 78.86; H, 4.72; N, 14.16.")
q_bpta = Q(S2, "Procedure for the preparation of COF-TTTA-BPTA.", "Found: C, 77.26; H, 4.50; N, 14.98.")

TPTA_FULL = "[1,1':3',1''-terphenyl]-4,4'',5'-tricarbaldehyde"
BPTA_FULL = "[1,1'-biphenyl]-3,4',5-tricarbaldehyde"
TTTA_FULL = "4,4',4''-(1,3,5-triazine-2,4,6-triyl)trianiline"
mats2 = [
    M("COF-TTTA-TPTA", "SYNTHESIZED",
      "Supporting Information, Section B. Synthesis and characterization - Procedure for the preparation of COF-TTTA-TPTA",
      q_tpta,
      [mono("TPTA", TPTA_FULL, "20.0 mg, 0.064 mmol"), mono("TTTA", TTTA_FULL, "22.55 mg, 0.064 mmol")],
      cond(solvents=[{"name": "dioxane-mesitylene", "volume_or_ratio": "1/3, v/v, 2 mL"}],
           temperature={"value": 120, "unit": "\u00b0C"},
           time={"value": 3, "unit": "days"},
           catalyst={"name": "acetic acid (aq., 6 M)", "amount": "0.2 mL"},
           method=("solvothermal imine (Schiff-base) condensation in a sealed glass ampoule: trialdehyde TPTA + triamine "
                   "TTTA in dioxane-mesitylene (1/3) with 6 M aq. acetic acid, degassed in a liquid-nitrogen bath for "
                   "20 min, sealed, warmed to RT and kept at 120 \u00b0C undisturbed for 3 days; solid washed with anhydrous "
                   "1,4-dioxane x3, dried under dynamic vacuum at 120 \u00b0C for 2 h; pale yellow powder (35.0 mg, 89.5%)")),
      conf="high",
      notes="上一轮无 SI 只能凭正文结果段判 CITED_ONLY；本轮 brief 的 si_excerpt 有逐字 'Procedure for the preparation of "
            "COF-TTTA-TPTA'，给出 TPTA 20.0 mg/0.064 mmol + TTTA 22.55 mg/0.064 mmol、dioxane-mesitylene 1/3 2 mL、6 M 醋酸 "
            "0.2 mL、封管 120 \u00b0C/3 days、89.5% 产率，改判 SYNTHESIZED。TTTA 三胺（正文/单体列表标为上标 1、即文献制备或购买）"
            "与 TPTA 三醛在本 COF 段各自 mg/mmol 都有，故照常填；未给摩尔比，molar_ratio 留 null。TPTA 本身的合成本也在 SI "
            "（Suzuki 偶联），但它是单体而非 COF，未立为材料条目。"),
    M("COF-TTTA-BPTA", "SYNTHESIZED",
      "Supporting Information, Section B. Synthesis and characterization - Procedure for the preparation of COF-TTTA-BPTA",
      q_bpta,
      [mono("BPTA", BPTA_FULL, "20.0 mg, 0.084 mmol"), mono("TTTA", TTTA_FULL, "29.75 mg, 0.084 mmol")],
      cond(solvents=[{"name": "dioxane-mesitylene", "volume_or_ratio": "1/3, v/v, 2 mL"}],
           temperature={"value": 120, "unit": "\u00b0C"},
           time={"value": 3, "unit": "days"},
           catalyst={"name": "acetic acid (aq., 6 M)", "amount": "0.2 mL"},
           method=("solvothermal imine condensation in a sealed glass ampoule: trialdehyde BPTA + triamine TTTA in "
                   "dioxane-mesitylene (1/3) with 6 M aq. acetic acid, degassed in a liquid-nitrogen bath for 20 min, sealed, "
                   "warmed to RT and kept at 120 \u00b0C undisturbed for 3 days; washed with anhydrous 1,4-dioxane x3, dried "
                   "under dynamic vacuum at 120 \u00b0C for 2 h; pale yellow powder (39.7 mg, 87.8%)")),
      share=["COF-TTTA-TPTA"], si_only=True, conf="high",
      notes="brief 的 si_excerpt 把该段截断在 '...were dissolved in'，完整 'Procedure for the preparation of COF-TTTA-BPTA' "
            "只存在于本地全量 SI 文件（si_text），故逐字引文取自 si_text 且 si_only=true。SI 给出 BPTA 20.0 mg/0.084 mmol + "
            "TTTA 29.75 mg/0.084 mmol，溶剂/催化剂/温度/时间与 COF-TTTA-TPTA 完全一致（dioxane-mesitylene 1/3 2 mL、6 M 醋酸 "
            "0.2 mL、120 \u00b0C/3 days），二者互为同法制备，share_recipe_with。未给摩尔比，molar_ratio 留 null。"),
]
write(S2, {"doi": BRIEFS[S2]["doi"], "safe": S2,
           "paper_title_zh": "基于 C2v 与 D3h 对称构筑单元组合设计二维异孔共价有机框架（COF-TTTA-TPTA / COF-TTTA-BPTA）",
           "review_paper": False, "materials": mats2,
           "missed_zh": ("本轮用 SI 把两个异孔 COF 改判 SYNTHESIZED 并补齐三醛/三胺投料、dioxane-mesitylene 1/3 比例、6 M 醋酸"
                         "催化、120 \u00b0C/3 days 与产率。TPTA、BPTA 两个三醛单体的 Suzuki 偶联合成写在 SI Section B，但属单体"
                         "而非 COF，未立条；三胺 TTTA 为上标 1（文献/购买）。SI Section C 的 Table S1-S6 是对两个 COF 的溶剂比、"
                         "醋酸浓度与温度（含 150 \u00b0C）筛选，属条件优化而非新材料，未单独立条。单体投料未给摩尔比，molar_ratio "
                         "留 null。COF-TTTA-BPTA 段落超出 brief 的 si_excerpt 窗口，从全量 SI 补齐、si_only=true。")})

# =====================================================================
# 3) 10.1039/c8dt05056b  one-pot cascade pyrazine-linked COFs + Mn
# =====================================================================
S3 = "10.1039_c8dt05056b"
q_pz1 = Q(S3, "1.3 Synthesis of PZ-COF-1", "Found: C, 77.99; H, 2.15; N, 19.86.")
q_pz2 = Q(S3, "1.4 Synthesis of PZ-COF-2", "Found: C, 81.50; H, 2.88; N, 15.62.")
q_mn = Q(S3, "1.5 Synthesis of Mn/PZ-COFs", "89.1 mg for PZ-COF-1 or 112.6 mg for PZ-COF-2.")
q_mn2 = Q(S3, "1.5 Synthesis of Mn/PZ-COFs", "89.1 mg for PZ-COF-1 or 112.6 mg for PZ-COF-2.")

HHTP_FULL = "hexahydroxy triphenylene (2,3,6,7,10,11-hexahydroxytriphenylene, HHTP)"
TAB_FULL = "1,2,4,5-tetraminobenzene (as the tetrahydrochloride TAB.4HCl)"
DABZ_FULL = "3,3'-diaminobenzidine (benzidine-type tetra-amine)"
mats3 = [
    M("PZ-COF-1", "SYNTHESIZED",
      "Supporting Information, Section 1. General Information - 1.3 Synthesis of PZ-COF-1", q_pz1,
      [mono("HHTP", HHTP_FULL, "32.4 mg, 0.1 mmol"), mono("TAB", TAB_FULL, "42.6 mg, 0.15 mmol"),
       mono("K2Cr2O7", "potassium dichromate (oxidizer)", "100.0 mg, 0.34 mmol")],
      cond(solvents=[{"name": "NMP (N-methyl-2-pyrrolidone)", "volume_or_ratio": "0.1 mL"},
                     {"name": "mesitylene", "volume_or_ratio": "1.0 mL"}],
           temperature={"value": 120, "unit": "\u00b0C"},
           time={"value": 3, "unit": "days"},
           catalyst={"name": "acetic acid (AcOH, 6.0 mol/L)", "amount": "0.1 mL"},
           method=("one-pot cascade dehydration-oxidation solvothermal synthesis of the fully pi-conjugated pyrazine-linked "
                   "COF: HHTP + TAB.4HCl + K2Cr2O7 (oxidizer) in NMP/mesitylene/6 M AcOH inside a Pyrex tube flash-frozen at "
                   "77 K (LN2), evacuated to 0.15 mmHg and flame-sealed, heated at 120 \u00b0C for 3 days; black precipitate "
                   "filtered, washed with H2O/DMF/acetone (20 mL x3 each), soaked in anhydrous THF 24 h, dried under vacuum "
                   "at 80 \u00b0C; black powder (35.4 mg, 85%)")),
      conf="high",
      notes="上一轮无 SI 判 CITED_ONLY；本轮 SI '1.3 Synthesis of PZ-COF-1' 逐字给出 HHTP 32.4 mg/0.1 mmol + TAB 42.6 mg/"
            "0.15 mmol、氧化剂 K2Cr2O7 100.0 mg/0.34 mmol、NMP 0.1 mL/均三甲苯 1.0 mL、6 M 醋酸 0.1 mL 作催化剂、120 \u00b0C/"
            "3 days、85% 产率，两条门槛满足，改判 SYNTHESIZED。正文说明 'AcOH is employed as a catalyst' 与 'K2Cr2O7 is an "
            "oxidizer'，故醋酸记入 catalyst、重铬酸钾作为氧化反应物记入 monomers 并在 method 标注，不冒充催化剂。未给摩尔比，"
            "molar_ratio 留 null。"),
    M("PZ-COF-2", "SYNTHESIZED",
      "Supporting Information, Section 1. General Information - 1.4 Synthesis of PZ-COF-2", q_pz2,
      [mono("HHTP", HHTP_FULL, "32.4 mg, 0.1 mmol"), mono("DABZ", DABZ_FULL, "27.6 mg, 0.15 mmol"),
       mono("K2Cr2O7", "potassium dichromate (oxidizer)", "100.0 mg, 0.34 mmol")],
      cond(solvents=[{"name": "NMP (N-methyl-2-pyrrolidone)", "volume_or_ratio": "0.1 mL"},
                     {"name": "mesitylene", "volume_or_ratio": "1.0 mL"}],
           temperature={"value": 120, "unit": "\u00b0C"},
           time={"value": 3, "unit": "days"},
           catalyst={"name": "acetic acid (AcOH, 6.0 mol/L)", "amount": "0.1 mL"},
           method=("one-pot cascade dehydration-oxidation synthesis of the mesoporous pyrazine-linked COF (SI says 'Similar "
                   "to PZ-COF-1'): HHTP + DABZ + K2Cr2O7 in NMP/mesitylene/6 M AcOH, tube flash-frozen at 77 K (LN2), "
                   "evacuated to 0.15 mmHg, flame-sealed, heated at 120 \u00b0C for 3 days; black precipitate washed with "
                   "H2O/DMF/acetone, soaked in THF 24 h, dried under vacuum at 80 \u00b0C; black powder (44.1 mg, 83%)")),
      share=["PZ-COF-1"], conf="high",
      notes="SI '1.4' 明写 'Similar to PZ-COF-1'、只是把线性四胺 TAB 换成 DABZ（3,3'-二氨基联苯胺，27.6 mg/0.15 mmol），"
            "其余 HHTP/K2Cr2O7/NMP/均三甲苯/醋酸/120 \u00b0C/3 days 与 PZ-COF-1 完全相同，故二者互为同法制备 share_recipe_with，"
            "但因所用胺单体不同、且是介孔 vs 微孔不同结构，仍各立一条。改判 SYNTHESIZED；氧化剂 K2Cr2O7 记 monomers、醋酸记 "
            "catalyst。molar_ratio 未给，留 null。"),
    M("Mn/PZ-COF-1", "SYNTHESIZED",
      "Supporting Information, Section 1. General Information - 1.5 Synthesis of Mn/PZ-COFs", q_mn,
      [mono("PZ-COF-1", None, "83.5 mg, 0.2 mmol"),
       mono("manganese(II) acetate", "Mn(OAc)2", "173.0 mg, 1.0 mmol")],
      cond(solvents=[{"name": "methanol", "volume_or_ratio": "10.0 mL"}],
           temperature=None,
           time={"value": 24, "unit": "h"},
           catalyst=None,
           method=("post-synthetic manganese(II) incorporation (metallation; distinct from the framework synthesis): "
                   "Mn(OAc)2 dissolved in 10.0 mL methanol, PZ-COF-1 added, stirred 24 h at room temperature, solid "
                   "collected by centrifugation, washed with methanol (20 mL x3), dried at 85 \u00b0C under vacuum for 8 h; "
                   "black powder, Mn 6.3 wt% by ICP (89.1 mg)")),
      share=["Mn/PZ-COF-2"], conf="high",
      notes="金属化（Mn 配位于相邻层 N）是独立后修饰步骤，按规则单独立条、不抄母体 PZ-COF-1 的溶剂热条件。SI '1.5' 给出 "
            "Mn(OAc)2 173.0 mg/1.0 mmol、MeOH 10.0 mL、母体 PZ-COF-1 83.5 mg/0.2 mmol、室温搅拌 24 h、85 \u00b0C 真空干燥 8 h、"
            "Mn 6.3 wt%。反应（负载）本身在室温进行、无数值温度，temperature 留 null（85 \u00b0C 仅干燥温度、写进 method）；"
            "此步骤无酸催化剂，catalyst 留 null。Mn(OAc)2 是被引入的金属源、非催化框架形成，记入 monomers。"),
    M("Mn/PZ-COF-2", "SYNTHESIZED",
      "Supporting Information, Section 1. General Information - 1.5 Synthesis of Mn/PZ-COFs", q_mn2,
      [mono("PZ-COF-2", None, "106.3 mg, 0.2 mmol"),
       mono("manganese(II) acetate", "Mn(OAc)2", "173.0 mg, 1.0 mmol")],
      cond(solvents=[{"name": "methanol", "volume_or_ratio": "10.0 mL"}],
           temperature=None,
           time={"value": 24, "unit": "h"},
           catalyst=None,
           method=("post-synthetic manganese(II) incorporation (metallation of the mesoporous PZ-COF-2): Mn(OAc)2 in 10.0 mL "
                   "methanol, PZ-COF-2 added, stirred 24 h at room temperature, centrifuged, washed with methanol (20 mL x3), "
                   "dried at 85 \u00b0C under vacuum for 8 h; black powder, Mn 6.6 wt% by ICP (112.6 mg)")),
      share=["Mn/PZ-COF-1"], conf="high",
      notes="与 Mn/PZ-COF-1 共用 '1.5 Synthesis of Mn/PZ-COFs' 同一段金属化操作（Mn(OAc)2 173.0 mg/1.0 mmol、MeOH 10.0 mL、"
            "室温 24 h、85 \u00b0C/8 h），只是母体 COF 换成 PZ-COF-2（106.3 mg/0.2 mmol）、Mn 含量 6.6 wt%，故 metal化条件一致、"
            "互为同法 share_recipe_with。因是不同母体的金属化产物、各立一条。室温负载无数值温度、无催化剂，相应字段留 null。"),
]
write(S3, {"doi": BRIEFS[S3]["doi"], "safe": S3,
           "paper_title_zh": "一锅级联（脱水-氧化）合成作为路易斯酸催化剂的微孔与介孔吡嗪连接共价有机框架（PZ-COF-1/2 及 Mn 负载）",
           "review_paper": False, "materials": mats3,
           "missed_zh": ("本轮用 SI 把 PZ-COF-1、PZ-COF-2 改判 SYNTHESIZED 并补齐 HHTP/TAB/DABZ/氧化剂 K2Cr2O7 投料、NMP+均三甲苯"
                         "溶剂、6 M 醋酸催化、120 \u00b0C/3 days 与产率；另立 Mn/PZ-COF-1 与 Mn/PZ-COF-2 两条金属化后修饰条目"
                         "（Mn(OAc)2、MeOH、室温 24 h、85 \u00b0C 干燥 8 h、Mn 6.3/6.6 wt%）。SI '1.2 Synthesis of model molecule'"
                         "（DAB+DHB→吩嗪小分子）与 '1.6 Catalytic reactions'（Mn/COF 催化氰基硅烷化）分别是小分子模型与催化性能"
                         "测试，非 COF 材料，未立条。单体投料均未给摩尔比，molar_ratio 留 null。")})

# =====================================================================
# 4) 10.1039/c8sc04518f  energy-storage COF + sulfur / polysulfide
# =====================================================================
S4 = "10.1039_c8sc04518f"
q_cof4 = Q(S4, "TFPPy-ETTA-COF. A mesitylene/dioxane/6 M AcOH", "isolated yield of 85%.")
q_s = Q(S4, "S@TFPPy-ETTA-COF. Sulfur and ETTA-TFPPy-COF with designated proportion", "leading to formation of S@TFPPy-ETTA-COF.")
q_ps = Q(S4, "Polysulfide@TFPPy-ETTA-COF. The thoroughly sulfur and ETTA-TFPPy-COF mixture", "yielding polysulfide@TFPPy-ETTA-COF.")

TFPPY_FULL = "1,3,6,8-tetrakis(4-formylphenyl)pyrene"
ETTA_FULL = "4,4',4'',4'''-(ethene-1,1,2,2-tetrayl)tetraaniline"
mats4 = [
    M("TFPPy-ETTA-COF", "SYNTHESIZED",
      "Supporting Information, Section A. Materials and Methods - TFPPy-ETTA-COF", q_cof4,
      [mono("TFPPy", TFPPY_FULL, "15.5 mg, 0.025 mmol"), mono("ETTA", ETTA_FULL, "9.8 mg, 0.025 mmol")],
      cond(solvents=[{"name": "mesitylene", "volume_or_ratio": "5 (5/5/1 by vol., total 1.1 mL)"},
                     {"name": "dioxane", "volume_or_ratio": "5 (5/5/1 by vol., total 1.1 mL)"}],
           temperature={"value": 120, "unit": "\u00b0C"},
           time={"value": 3, "unit": "days"},
           catalyst={"name": "6 M AcOH (acetic acid)", "amount": "1 (5/5/1 by vol., total 1.1 mL)"},
           method=("solvothermal imine condensation: TFPPy (tetra-aldehyde) + ETTA (tetra-amine) in mesitylene/dioxane/"
                   "6 M AcOH (5/5/1 by vol., 1.1 mL) in a 10 mL Pyrex tube, degassed by three freeze-pump-thaw cycles, "
                   "sealed off and heated at 120 \u00b0C for 3 days; precipitate collected by centrifugation, washed with "
                   "anhydrous THF and acetone x3, dried at 120 \u00b0C under vacuum overnight; isolated yield 85%")),
      si_only=True, conf="high",
      notes="上一轮无 SI 判 CITED_ONLY；本轮 brief 的 si_excerpt 截在这三段之前，完整制备段在本地全量 SI 文件（si_text），"
            "逐字给出 TFPPy 15.5 mg/0.025 mmol + ETTA 9.8 mg/0.025 mmol、mesitylene/dioxane/6 M AcOH 5/5/1 共 1.1 mL、"
            "三次冻抽-泵-融封管、120 \u00b0C/3 days、85% 产率，改判 SYNTHESIZED，引文取自 si_text 故 si_only=true。醋酸"
            "（AcOH）在亚胺缩合中作催化剂记 catalyst、mesitylene/dioxane 记 solvents。单体投料未给摩尔比，molar_ratio 留 null。"),
    M("S@TFPPy-ETTA-COF", "SYNTHESIZED",
      "Supporting Information, Section A. Materials and Methods - S@TFPPy-ETTA-COF", q_s,
      [mono("sulfur", "S8", None), mono("TFPPy-ETTA-COF", None, None)],
      cond(solvents=None,
           temperature={"value": "115 \u00b0C then 155 \u00b0C", "unit": None},
           time={"value": 10, "unit": "h"},
           catalyst=None,
           method=("physical sulfur loading into the preformed COF (distinct from framework synthesis and from the "
                   "polysulfide step): sulfur and TFPPy-ETTA-COF in a designated proportion mixed in a quartz mortar for "
                   "0.5 h, sealed in a glass tube filled with nitrogen, heated first at 115 \u00b0C (1 \u00b0C/min) then to "
                   "155 \u00b0C (0.5 \u00b0C/min) and held 10 h to infiltrate molten sulfur into the pores; S@TFPPy-ETTA-COF")),
      si_only=True, conf="medium",
      notes="硫物理负载是独立步骤（熔融浸渗），按规则与母体 COF、与多硫链产物分别成条。SI 只写 'designated proportion'、"
            "未给硫或 COF 的具体质量，故两者 amount 留 null，不猜配比。温度为程序升温 115 \u00b0C→155 \u00b0C，用字符串表示、"
            "unit 留 null；time 取 155 \u00b0C 保温 10 h（另 0.5 h 混合写进 method）。此步无溶剂/催化剂，相应字段留 null。"),
    M("Polysulfide@TFPPy-ETTA-COF", "SYNTHESIZED",
      "Supporting Information, Section A. Materials and Methods - Polysulfide@TFPPy-ETTA-COF", q_ps,
      [mono("sulfur", "S8", None), mono("TFPPy-ETTA-COF", None, None)],
      cond(solvents=None,
           temperature={"value": "155 \u00b0C then 300 \u00b0C", "unit": None},
           time={"value": "10 h + 10 h", "unit": None},
           catalyst=None,
           method=("post-synthetic engineering of covalently anchored polysulfide chains on the imine-linked pore walls "
                   "(distinct from the physical S@ step): sulfur + TFPPy-ETTA-COF mixture in a 10 mL Pyrex tube evacuated "
                   "and sealed at room temperature, heated at 155 \u00b0C for 10 h then 300 \u00b0C for 10 h, cooled to room "
                   "temperature; the imine linkages trigger sulfur polymerization into wall-bound polysulfide chains")),
      si_only=True, conf="high",
      notes="多硫链锚定是与物理载硫不同的后合成孔壁工程步骤，单独立条。SI 逐字给出 155 \u00b0C/10 h 再 300 \u00b0C/10 h 两步"
            "程序升温（常温封管），引文取自全量 SI 文件故 si_only=true。硫与母体 COF 未给具体质量（承 'designated proportion'），"
            "amount 留 null；两步温度/时间用字符串表示、unit 留 null；无溶剂/催化剂，相应字段留 null。"),
]
write(S4, {"doi": BRIEFS[S4]["doi"], "safe": S4,
           "paper_title_zh": "亚胺键合共价有机框架 TFPPy-ETTA-COF 及其载硫/多硫链孔壁工程用于锂硫储能",
           "review_paper": False, "materials": mats4,
           "missed_zh": ("本轮用全量 SI（si_text，brief 的 si_excerpt 窗口截在这些制备段之前，三条 si_only=true）把母体 "
                         "TFPPy-ETTA-COF 改判 SYNTHESIZED 并补齐单体、溶剂比与催化条件，另立物理载硫 S@ 与多硫链 Polysulfide@ "
                         "两条后处理条目。SI 还给出 TFPPy（Suzuki 偶联）与 ETTA（硝化+Raney Ni 还原）两个单体自身合成、以及 "
                         "'Synthesis of model compound'（苯甲醛+ETTA）小分子模型，均属单体/小分子而非 COF，未立条。两个含硫"
                         "复合物只写 'designated proportion'、未给硫或 COF 质量，amount 一律留 null；程序升温的多步温度/时间"
                         "以字符串表示。")})

# =====================================================================
# self-check
# =====================================================================
print()
print("=" * 70)
fails = []
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = ORIG[safe]
    hay = squash(src["paper_excerpt"]) + squash(src["si_excerpt"]) + squash(src["si_text"]) + squash(src["main_text"])
    hay_brief = squash(src["paper_excerpt"]) + squash(src["si_excerpt"])
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    for mat in tr["materials"]:
        q = mat.get("evidence_quote") or ""
        sq = squash(q)
        cs = [sq[i:i + 24] for i in range(0, len(sq), 24)]
        cs = [c for c in cs if len(c) >= 12]
        miss = [c for c in cs if c and c not in hay]
        mb = [c for c in cs if c and c not in hay_brief]
        cov = 1 - len(miss) / max(len(cs), 1)
        where = "brief" if not mb else "SI-file/main-text only"
        st = (mat.get("status") or "").upper()
        verdict = "OK"
        if st == "SYNTHESIZED" and cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, mat["material_name_in_paper"], "chunk coverage %.0f%%" % (100 * cov)))
        print("   [%-11s] %-38s cov=%3.0f%% src=%-24s si_only=%-5s -> %s"
              % (st, mat["material_name_in_paper"], 100 * cov, where, mat.get("si_only"), verdict))

print()
print("quote sources per slice:")
for safe in SAFES:
    for a, key in SOURCES[safe]:
        print("   %-22s %-13s %s" % (safe, key, a))
print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)

print()
print("round-2 field gain per paper (SYNTHESIZED only):")
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    n = {"SYNTHESIZED": 0, "CITED_ONLY": 0, "NOT_IN_PAPER": 0}
    f = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
    for m in tr["materials"]:
        st = (m.get("status") or "").upper()
        n[st] = n.get(st, 0) + 1
        if st != "SYNTHESIZED":
            continue
        c = m.get("conditions") or {}
        for k in f:
            v = c.get(k)
            if v not in (None, [], {}, ""):
                f[k] += 1
    print("%-22s total=%d %s fields=%s" % (safe, len(tr["materials"]), n, f))
