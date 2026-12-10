# -*- coding: utf-8 -*-
"""Build traces_SI/<safe>/extract.json for the 4 JACS papers of this SI round.

evidence_quote strings are SLICED programmatically from the brief's paper_excerpt /
si_excerpt (or, when the brief window truncates them, the local SI/main text) so they
stay byte-for-byte verbatim; only whitespace runs are collapsed to single spaces, which
is what squash()/chunk coverage ignore anyway.

A slice is never allowed to cross a '===== ... =====' block marker.
"""
import copy
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def load(safe):
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    src = {
        "paper_excerpt": norm(b.get("paper_excerpt")),
        "si_excerpt": norm(b.get("si_excerpt")),
    }
    for key, path in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
                      ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
        src[key] = norm(open(path, encoding="utf-8", errors="ignore").read()) if os.path.exists(path) else ""
    return b, src


def cut(src, a, b):
    """Verbatim slice from `a` through the end of `b`, inside a single block."""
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


# source priority: the brief's own excerpts first (they are what the SI-round checker
# reads), then the local complete SI file, then the local main text.
PRIORITY = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
BRIEF_ONLY = ("si_excerpt", "paper_excerpt")
ORIG = {}
SOURCES = {}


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
    SOURCES.setdefault(safe, []).append((a[:46], key))
    return q


def in_brief(safe, q):
    src = ORIG[safe]
    hay = squash(src["si_excerpt"]) + squash(src["paper_excerpt"])
    sq = squash(q)
    cs = [sq[i:i + 24] for i in range(0, len(sq), 24) if len(sq[i:i + 24]) >= 12]
    return all(c in hay for c in cs)


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time,
            "catalyst": catalyst, "method": method}


def T(v, u="°C"):
    return {"value": v, "unit": u}


def H(v, u):
    return {"value": v, "unit": u}


def write(safe, obj):
    d = os.path.join(WORK, "traces_SI", safe)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(obj["materials"]), "materials")


SAFES = ["10.1021_jacs.2c00563", "10.1021_jacs.5c09922",
         "10.1021_jacs.6b01244", "10.1021_jacs.7b10642"]
BRIEFS = {}
ORIG = {}
for _s in SAFES:
    _b, _src = load(_s)
    BRIEFS[_s] = _b
    ORIG[_s] = _src

# =====================================================================
# 1) 10.1021/jacs.2c00563 - guanidinium COF (TGDM) for iodine capture
# =====================================================================
S1 = "10.1021_jacs.2c00563"
Q_TGDM = Q(S1, "A Pyrex tube was charged with TGCl (14.8 mg, 0.11 mmol) and DMTP (29.1 mg, 0.15 mmol)",
           "TGDM was afforded as orange powder (34.2 mg, yield: 88.3%).")
Q_BENCH = Q(S1, "JUC-561[4], and iCOF-AB-50[5] were synthesized according to the procedure reported",
            "in the literatures.")
Q_SCU = Q(S1, "Another adsorbent that can be used as a reference is SCU-COF-2,32",
          "a nitrogen-rich COF material developed for simultaneous capture of I2 and CH3I at low temperatures")
mats1 = [
    M("TGDM", "SYNTHESIZED",
      "Supporting Information, Experimental Details - Synthesis - Synthesis of TGDM", Q_TGDM,
      [mono("TGCl", "triaminoguanidine hydrochloride", "14.8 mg, 0.11 mmol"),
       mono("DMTP", "2,5-dimethoxybenzene-1,4-dicarboxaldehyde "
                    "(named 2,5-dimethoxyterephthalaldehyde in the main text)", "29.1 mg, 0.15 mmol")],
      cond(solvents=[{"name": "deionized water", "volume_or_ratio": "0.3 mL (of the 0.3/0.1/0.5/0.2 mL mixture)"},
                     {"name": "mesitylene", "volume_or_ratio": "0.1 mL"},
                     {"name": "EtOH", "volume_or_ratio": "0.5 mL"}],
           temperature=T(120),
           time=H(3, "days"),
           catalyst={"name": "acetic acid (6 M aq.)", "amount": "0.2 mL"},
           method=("solvothermal imine polycondensation in a flame-sealed Pyrex tube (about 13.0 cm long after "
                   "sealing): TGCl + DMTP in deionized water/mesitylene/EtOH/6 M acetic acid 0.3/0.1/0.5/0.2 mL, "
                   "flash frozen by liquid nitrogen at 77 K, three freeze-pump-thaw cycles, sealed with flame, heated "
                   "at 120 °C for 3 days; orange powder washed with DMF (15 mL x3), water (15 mL x3) and EtOH "
                   "(15 mL x3), solvent removed under vacuum at 80 °C; yield 34.2 mg, 88.3%")),
      si_only=False, conf="high",
      notes="上一轮没有 SI，正文里 TGDM 只出现在设计思路与结果讨论段，被判 CITED_ONLY；本轮 SI 的 'Synthesis of TGDM' "
            "制备段逐字给出两个单体投料（TGCl 14.8 mg/0.11 mmol、DMTP 29.1 mg/0.15 mmol）、溶剂配比（水/均三甲苯/EtOH "
            "= 0.3/0.1/0.5 mL）、催化剂 6 M 醋酸 0.2 mL、120 °C/3 days、后处理与 88.3% 产率，两条门槛都满足，改判 "
            "SYNTHESIZED。论文没写摩尔比，molar_ratio 留 null；TGCl/DMTP 的化学全名取自 SI 同一节的单体合成小标题。"),
    M("JUC-561", "CITED_ONLY",
      "Supporting Information, Experimental Details - Materials (benchmark adsorbents, literature procedures)",
      Q_BENCH, [],
      cond(solvents=None, temperature=None, time=None, catalyst=None, method=None),
      si_only=False, conf="high",
      notes="SI Materials 段明写 JUC-561 按文献程序合成（'synthesized according to the procedure reported in the "
            "literatures'），本篇正文与 SI 都没有它的制备段、单体与条件，属引用他篇 COF 作对照，按门槛判 CITED_ONLY，"
            "条件一律留 null。"),
    M("iCOF-AB-50", "CITED_ONLY",
      "Supporting Information, Experimental Details - Materials (benchmark adsorbents, literature procedures)",
      Q_BENCH, [],
      cond(solvents=None, temperature=None, time=None, catalyst=None, method=None),
      si_only=False, conf="high",
      notes="同上：iCOF-AB-50 与 JUC-561 同在 SI Materials 段被列作 'benchmark adsorbents ... synthesized according "
            "to the procedure reported in the literatures'，正文只在结果讨论里比较它的离子位点密度与 I2  uptake（8.27 wt%），"
            "没有本篇制备细节，判 CITED_ONLY。"),
    M("SCU-COF-2", "CITED_ONLY",
      "Results discussion (main text, I2 uptake comparison sentence) - not a synthesis paragraph", Q_SCU,
      [],
      cond(solvents=None, temperature=None, time=None, catalyst=None, method=None),
      si_only=False, conf="high",
      notes="正文结果段只把 SCU-COF-2 当文献[32]的参照物点名（'Another adsorbent that can be used as a reference is "
            "SCU-COF-2'，并引用其文献产值 1.2 wt%），SI 也没有它的制备段，判 CITED_ONLY。该句在正文结果讨论部分，"
            "brief 的 paper_excerpt 窗口未含此段，引文取自全量正文 text/10.1021_jacs.2c00563.txt。"),
]
write(S1, {"doi": BRIEFS[S1]["doi"], "safe": S1,
           "paper_title_zh": "化学稳定的胍盐共价有机框架（TGDM）用于高温下高效捕获低浓度碘蒸气",
           "review_paper": False, "materials": mats1,
           "missed_zh": (
               "本轮从 SI 补齐 TGDM 的溶剂配比（水/均三甲苯/EtOH 0.3/0.1/0.5 mL）、催化剂（6 M 醋酸 0.2 mL）、温度 120 °C、"
               "时间 3 days 与方法（火焰封管溶剂热、三次冻抽-泵-融），并把它从上一轮的 CITED_ONLY 改判 SYNTHESIZED。"
               "SI 里另有 TGCl（盐酸胍 + 水合肼，1,4-二氧六环、110 °C/2 h）与 DMTP（1,4-二溴-2,5-二甲氧基苯经正丁基锂/"
               "DMF 甲酰化）两个单体的制备段，它们是单体而非 COF，故未立为材料条目，只作为 TGDM 条目的 monomers。"
               "另外三个对照吸附剂 ZIF-8（MOF）、PAF-1（多孔有机聚合物）、HISL（硅铝磷酸盐分子筛）同样是 'literature "
               "procedure' 引用且非 COF 类，未立条。I2@TGDM（吸碘后的复合物）与回收实验（饱和 NaCl 水溶液/甲醇 1:1）"
               "属吸附/测试步骤而非合成，未提。")})

# =====================================================================
# 2) 10.1021/jacs.5c09922 - enzyme-click PSM of COFs for H2O2 photosynthesis
# =====================================================================
S2 = "10.1021_jacs.5c09922"
Q_ACOF = Q(S2, "Synthesis of ACOF. ACOF was synthesized according to a previously published procedure",
           "Finally, the product was dried under vacuum at 60 °C.")
Q_ACOFSE = Q(S2, "Synthesis of ACOF-S-EtOH. The as-synthesized ACOF (25.0 mg) was dispersed",
             "Finally, the product was dried under vacuum at 60 °C.")
Q_ACOFSET = Q(S2, "Synthesis of ACOF-S-Et. The synthesis of ACOF-S-Et followed a procedure analogous",
              "in the reaction with ACOF.")
Q_DVA = Q(S2, "Synthesis of DVACOF. DVACOF was synthesized according to a previously published",
          "The product was dried under vacuum at 60 °C to afford DVACOF.")
Q_DVASE = Q(S2, "Synthesis of DVACOF-S-EtOH. The synthesis of DVACOF-S-EtOH followed a procedure",
            "with SH-EtOH.")
SECT2 = "Supporting Information, Experimental Section"

C_ACOF = cond(
    solvents=[{"name": "1-butanol", "volume_or_ratio": "3 mL"},
              {"name": "1,2-dichlorobenzene", "volume_or_ratio": "3 mL"}],
    temperature=T(120),
    time=H(72, "hours"),
    catalyst={"name": "aqueous acetic acid (6 M)", "amount": "0.6 mL"},
    method=("solvothermal imine (Schiff-base) polycondensation in a 20 mL Teflon vial: TAPB + BATA with 1-butanol, "
            "1,2-dichlorobenzene and 6 M aq. acetic acid thoroughly mixed and sealed, heated at 120 °C for 72 hours; "
            "dark brown powder collected by filtration, washed with DMF and THF until the filtrate was colorless, "
            "Soxhlet extracted with THF for 24 hours, dried under vacuum at 60 °C (modified literature method)"))
C_DVA = cond(
    solvents=[{"name": "1,2-dichlorobenzene", "volume_or_ratio": "1 mL"},
              {"name": "1-butanol", "volume_or_ratio": "1 mL"}],
    temperature=T(65),
    time=H(72, "h"),
    catalyst={"name": "acetic acid (6 M)", "amount": "0.2 mL"},
    method=("solvothermal imine polycondensation in a 10 mL Pyrex tube: TAPB + 2,5-divinylterephthalaldehyde in "
            "1,2-dichlorobenzene/1-butanol, ultrasonicated 5 min, 6 M acetic acid added and ultrasonicated a further "
            "1 min, flash frozen at 77 K (liquid N2 bath), degassed by three freeze-pump-thaw cycles, sealed under "
            "vacuum and heated at 65 °C for 72 h; orange precipitate filtered, Soxhlet extracted with anhydrous THF "
            "for 24 h, dried under vacuum at 60 °C (modified literature method)"))
C_ASE = cond(
    solvents=[{"name": "phosphate buffer solution (pH 7.0)", "volume_or_ratio": "5 mL"}],
    temperature=T(30),
    time=H(12, "hours"),
    catalyst={"name": "horseradish peroxidase (HRP) stock solution (1.2 mg/mL)", "amount": "250 μL"},
    method=("enzymatic (HRP-catalysed) thiol-ene click postsynthetic modification of the as-synthesized COF in water "
            "- a step separate from the framework synthesis: COF dispersed in phosphate buffer, thiol reagent and HRP "
            "stock added, degassed with argon for 30 minutes, 0.024 M H2O2 (250 μL) injected to initiate, reaction "
            "proceeded at 30 °C for 12 hours; filtered, washed with deionized water/DMF/ethanol, Soxhlet extracted "
            "with THF for 24 hours, dried under vacuum at 60 °C"))
mats2 = [
    M("ACOF", "SYNTHESIZED", SECT2 + " - Synthesis of ACOF", Q_ACOF,
      [mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", "56.2 mg, 0.16 mmol"),
       mono("BATA", "2,5-Bis(allyloxy)terephthalaldehyde", "59.0 mg, 0.24 mmol")],
      copy.deepcopy(C_ACOF), si_only=False, conf="high",
      notes="上一轮无 SI 时 ACOF 只在正文结果段被点名（'a prototype COF containing pendant allyloxy groups ... first "
            "synthesized (denoted as ACOF)'），判 CITED_ONLY；本轮 SI 有逐字的 'Synthesis of ACOF' 制备段：TAPB 56.2 mg/"
            "0.16 mmol + BATA 59.0 mg/0.24 mmol、1-丁醇 3 mL/1,2-二氯苯 3 mL、6 M 醋酸水溶液 0.6 mL、20 mL 四氟瓶 "
            "120 °C/72 hours，两条门槛都满足，改判 SYNTHESIZED。单体化学全名取自 SI 的 Chemicals and Materials 段。"
            "论文给 mg/mmol 但未写摩尔比，molar_ratio 留 null。"),
    M("ACOF-S-EtOH", "SYNTHESIZED", SECT2 + " - Synthesis of ACOF-S-EtOH", Q_ACOFSE,
      [mono("ACOF", None, "25.0 mg"),
       mono("SH-EtOH", "β-Mercaptoethanol (2-hydroxyethylthiol)", "500 μL")],
      copy.deepcopy(C_ASE), share=["ACOF-S-Et", "DVACOF-S-EtOH"], si_only=False, conf="high",
      notes="酶点击后修饰是独立于骨架合成的步骤，单独立条、不抄 ACOF 的溶剂热条件。SI 逐字给出 ACOF 25.0 mg、"
            "pH 7.0 磷酸缓冲液 5 mL、SH-EtOH 500 μL、HRP 储备液（1.2 mg/mL）250 μL、氩气脱气 30 minutes、0.024 M H2O2 "
            "250 μL 引发、30 °C/12 hours。HRP 是论文实验段里的生物催化剂，故填 catalyst；H2O2 是引发用的氧化剂，"
            "写进 method 不作催化剂解读。"),
    M("ACOF-S-Et", "SYNTHESIZED", SECT2 + " - Synthesis of ACOF-S-Et", Q_ACOFSET,
      [mono("ACOF", None, "25.0 mg (the amount stated in the referenced ACOF-S-EtOH procedure)"),
       mono("SH-Et", "ethanethiol", None)],
      copy.deepcopy(C_ASE), share=["ACOF-S-EtOH", "DVACOF-S-EtOH"], si_only=False, conf="high",
      notes="SI 明写 ACOF-S-Et 'followed a procedure analogous to that of ACOF-S-EtOH, with SH-EtOH substituted by "
            "SH-Et'，即同法制备（只是硫醇换成乙硫醇），条件沿用同一段的 30 °C/12 hours、磷酸缓冲液与 HRP/H2O2 用量；"
            "SH-Et 的投料体积论文没有给，amount 留 null，全名取自 SI Chemicals 段的 'ethanethiol (SH-Et)'。"),
    M("DVACOF", "SYNTHESIZED", SECT2 + " - Synthesis of DVACOF", Q_DVA,
      [mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", "42.2 mg, 0.12 mmol"),
       mono("2,5-divinylterephthalaldehyde", "2,5-divinylterephthalaldehyde", "33.5 mg, 0.18 mmol")],
      copy.deepcopy(C_DVA), si_only=False, conf="high",
      notes="正文只说 DVACOF 是 'another vinyl-functionalized COF'并引文献，上一轮判 CITED_ONLY；本轮 SI 有逐字的 "
            "'Synthesis of DVACOF' 制备段（TAPB 42.2 mg/0.12 mmol + 2,5-二乙烯基对苯二甲醛 33.5 mg/0.18 mmol、"
            "1,2-二氯苯 1 mL/1-丁醇 1 mL、6 M 醋酸 0.2 mL、三次冻抽-泵-融封管、65 °C/72 h），改判 SYNTHESIZED。"
            "温度 65 °C 与 ACOF 的 120 °C 不同，故不与 ACOF 共享配方。"),
    M("DVACOF-S-EtOH", "SYNTHESIZED", SECT2 + " - Synthesis of DVACOF-S-EtOH", Q_DVASE,
      [mono("DVACOF", None, "25.0 mg (amount stated in the referenced ACOF-S-EtOH procedure)"),
       mono("SH-EtOH", "β-Mercaptoethanol (2-hydroxyethylthiol)", "500 μL")],
      copy.deepcopy(C_ASE), share=["ACOF-S-EtOH", "ACOF-S-Et"], si_only=False, conf="high",
      notes="SI 明写它 'followed a procedure analogous to that of ACOF-S-EtOH, with ACOF substituted by DVACOF in the "
            "reaction with SH-EtOH'，即酶点击后修饰同法，只是母体 COF 换成 DVACOF；条件取自 ACOF-S-EtOH 那段（DVACOF "
            "投料 25.0 mg 是按同法类比得到的母体用量，论文没有另给数字）。"),
]
write(S2, {"doi": BRIEFS[S2]["doi"], "safe": S2,
           "paper_title_zh": "酶点击后合成修饰共价有机框架用于光催化生产过氧化氢",
           "review_paper": False, "materials": mats2,
           "missed_zh": (
               "本轮把 ACOF 与 DVACOF 从 CITED_ONLY 改判 SYNTHESIZED 并补齐单体投料、溶剂比例、催化剂（6 M 醋酸）、温度与"
               "时间；三条 -S-EtOH/-S-Et 后修饰产物补上酶（HRP）催化剂、30 °C/12 h 与缓冲液体系。"
               "对照样品 T-ACOF-S-EtOH（热引发硫醇-烯点击制得）在论文里只在 Figure S10 图注中被命名，SI 没有它的制备段，"
               "故未立条；其 80-120 °C、AIBN 等信息只出现在 Table S1 的方法对比里。"
               "单体 TAPB、BATA、2,5-二乙烯基对苯二甲醛均为购买（SI Chemicals and Materials 段列出供应商），无制备段；"
               "各材料未给产率与投料摩尔比，相应字段留 null。")})

# =====================================================================
# 3) 10.1021/jacs.6b01244 - heterostructural mixed linker COFs (three pores)
# =====================================================================
S3 = "10.1021_jacs.6b01244"
ETTA_FULL = "4,4',4'',4'''-(ethene-1,1,2,2-tetrayl)tetraaniline"
Q_COFBPDA = Q(S3, "Procedure for the preparation of COF-BPDA:", "Found: C, 84.16; H, 4.92; N, 7.26.")
Q_COFTPDA = Q(S3, "Procedure for the preparation of COF-TPDA:", "Found: C, 86.85; H, 4.89; N, 6.11.")
Q_SIOC1 = Q(S3, "Procedure for the preparation of SIOC-COF-1:", "Found: C, 83.24; H, 5.08; N, 8.10.")
Q_SIOC2 = Q(S3, "Procedure for the preparation of SIOC-COF-2:", "Found: C, 86.09; H, 5.10; N, 6.71.")
Q_COFTPA = Q(S3, "The DP-COF, denoted as COF-TPA, was prepared from the condensation of", "aldehyde (TPA).")
SECT3 = ("Supporting Information, Procedure for the preparation of")
SECT3TAIL = (" (the paragraph is in the complete SI file; the brief's si_excerpt window stops after the "
             "TPDA1 monomer preparation)")
C_DUAL = cond(
    solvents=[{"name": "1,4-dioxane", "volume_or_ratio": "1 mL"}],
    temperature=T(120),
    time=H(3, "days"),
    catalyst={"name": "acetic acid (6 M aq.)", "amount": "0.1 mL"},
    method=("solvothermal imine polycondensation in a sealed glass ampoule: diamine + dialdehyde dissolved in "
            "1,4-dioxane with 6 M aq. acetic acid, ampoule sealed after degassing in a liquid nitrogen bath for "
            "20 min, warmed to room temperature and kept at 120 °C without disturbance for 3 days; yellow solid "
            "decanted, washed with anhydrous 1,4-dioxane for 3 times and dried under dynamic vacuum at 120 °C "
            "for 2 h"))
C_MIX = cond(
    solvents=[{"name": "toluene", "volume_or_ratio": "0.8 mL"},
              {"name": "1,4-dioxane", "volume_or_ratio": "0.2 mL"}],
    temperature=T(120),
    time=H(3, "days"),
    catalyst={"name": "acetic acid (9 M aq.)", "amount": "0.1 mL"},
    method=("solvothermal three-component (heterostructural mixed linker) imine polycondensation in a sealed glass "
            "ampoule: ETTA + two dialdehydes in toluene/1,4-dioxane 0.8/0.2 mL with 9 M aq. acetic acid, ampoule "
            "sealed after degassing in a liquid nitrogen bath for 20 min, warmed to room temperature and kept at "
            "120 °C without disturbance for 3 days; yellow solid washed with anhydrous 1,4-dioxane for 3 times and "
            "dried under dynamic vacuum at 120 °C for 2 h"))
mats3 = [
    M("COF-BPDA", "SYNTHESIZED", SECT3 + " COF-BPDA" + SECT3TAIL, Q_COFBPDA,
      [mono("ETTA", ETTA_FULL, "30 mg, 0.0764 mmol"),
       mono("BPDA", "[1,1'-biphenyl]-4,4'-dicarbaldehyde", "32.1 mg, 0.153 mmol")],
      copy.deepcopy(C_DUAL), share=["COF-TPDA"], si_only=True, conf="high",
      notes="上一轮无 SI，正文只在结果段说 'COFs were assembled from the condensation reaction of ETTA with BPDA or "
            "TPD A ... (see Supporting Information for details)'，判 CITED_ONLY；本轮 SI 有逐字的 'Procedure for the "
            "preparation of COF-BPDA'，给出 ETTA 30 mg/0.0764 mmol + BPDA 32.1 mg/0.153 mmol、1,4-二氧六环 1 mL、"
            "6 M 醋酸水溶液 0.1 mL、120 °C/3 days 与 93.2% 产率，改判 SYNTHESIZED。brief 的 si_excerpt 窗口只截到单体 "
            "TPDA1 一段，本段取自全量 SI 文件，故 si_only=true。论文给 mg/mmol 但未写摩尔比，molar_ratio 留 null。"),
    M("COF-TPDA", "SYNTHESIZED", SECT3 + " COF-TPDA" + SECT3TAIL, Q_COFTPDA,
      [mono("ETTA", ETTA_FULL, "30 mg, 0.0764 mmol"),
       mono("TPDA", "[1,1':4',1''-terphenyl]-4,4''-dicarbaldehyde", "43.8 mg, 0.153 mmol")],
      copy.deepcopy(C_DUAL), share=["COF-BPDA"], si_only=True, conf="high",
      notes="SI 制备段逐字给出 ETTA 30 mg/0.0764 mmol + TPDA 43.8 mg/0.153 mmol、1,4-二氧六环 1 mL、6 M 醋酸 0.1 mL、"
            "120 °C/3 days、91.3% 产率，改判 SYNTHESIZED。它与 COF-BPDA 只有二醛连接体不同、其余条件完全一样，"
            "故互为同法制备（share_recipe_with）。引文同样只在全量 SI 文件里，故 si_only=true。"),
    M("SIOC-COF-1", "SYNTHESIZED", SECT3 + " SIOC-COF-1" + SECT3TAIL, Q_SIOC1,
      [mono("ETTA", ETTA_FULL, "30 mg, 0.0764 mmol"),
       mono("TPA", "terephthalaldehyde", "10.3 mg, 0.0764 mmol", "1"),
       mono("BPDA", "[1,1'-biphenyl]-4,4'-dicarbaldehyde", "16.1 mg, 0.0764 mmol", "1")],
      copy.deepcopy(C_MIX), share=["SIOC-COF-2"], si_only=True, conf="high",
      notes="三组分（异质结构混合连接体）制备段逐字给出 ETTA 30 mg/0.0764 mmol + TPA 10.3 mg/0.0764 mmol + BPDA "
            "16.1 mg/0.0764 mmol、甲苯 0.8 mL/1,4-二氧六环 0.2 mL、9 M 醋酸 0.1 mL、120 °C/3 days、81.1% 产率，"
            "改判 SYNTHESIZED。正文结果段明写 'SIOC-COF-1 was obtained by the condensation of ETTA, TPA and BPDA in a "
            "molar ratio of 1:1:1'，故按论文填 molar_ratio=1（三组分各一份）。"),
    M("SIOC-COF-2", "SYNTHESIZED", SECT3 + " SIOC-COF-2" + SECT3TAIL, Q_SIOC2,
      [mono("ETTA", ETTA_FULL, "30 mg, 0.0764 mmol"),
       mono("BPDA", "[1,1'-biphenyl]-4,4'-dicarbaldehyde", "16.1 mg, 0.0764 mmol"),
       mono("TPDA", "[1,1':4',1''-terphenyl]-4,4''-dicarbaldehyde", "21.9 mg, 0.0764 mmol")],
      copy.deepcopy(C_MIX), share=["SIOC-COF-1"], si_only=True, conf="high",
      notes="SI 制备段逐字给出 ETTA 30 mg/0.0764 mmol + BPDA 16.1 mg/0.0764 mmol + TPDA 21.9 mg/0.0764 mmol、"
            "甲苯 0.8 mL/1,4-二氧六环 0.2 mL、9 M 醋酸 0.1 mL、120 °C/3 days、85.4% 产率，改判 SYNTHESIZED。"
            "论文只对 SIOC-COF-1 明写 1:1:1 摩尔比，本条虽投料 mmol 相等但论文没有写比例，molar_ratio 留 null。"),
    M("COF-TPA", "CITED_ONLY",
      "Introduction/Results (main text, description of the previously reported dual-pore COF) - not a synthesis "
      "paragraph of this paper", Q_COFTPA, [],
      cond(solvents=None, temperature=None, time=None, catalyst=None, method=None),
      si_only=False, conf="high",
      notes="COF-TPA 是本组此前报道的双孔 COF（正文以参考文献 10 引用：'The DP-COF, denoted as COF-TPA, was prepared "
            "from the condensation of ETTA with terephthalaldehyde (TPA)'），本篇 SI 只有 TPDA1 单体与四个 COF 的制备段，"
            "没有 COF-TPA 的操作细节，它只在结果讨论与 Figure S11 里作 PXRD 对照出现，判 CITED_ONLY，条件留 null。"),
]
write(S3, {"doi": BRIEFS[S3]["doi"], "safe": S3,
           "paper_title_zh": "通过异质结构混合连接体策略构筑具有三种不同孔的共价有机框架",
           "review_paper": False, "materials": mats3,
           "missed_zh": (
               "本轮从 SI 补齐四个 COF 的单体投料（mg + mmol）、溶剂配比（双组分：1,4-二氧六环 1 mL；三组分：甲苯/1,4-"
               "二氧六环 0.8/0.2 mL）、催化剂（6 M 或 9 M 醋酸水溶液 0.1 mL）、温度 120 °C、时间 3 days、方法与产率，"
               "全部从上一轮的 CITED_ONLY 改判 SYNTHESIZED。注意 SI 的 si_excerpt 窗口只截到单体 TPDA1 的制备段，"
               "四个 COF 的段落取自全量 SI 文件，因此 si_only=true。"
               "混合连接体用二醛 TPDA1（4-甲酰基苯硼酸 + 1,4-二溴苯经 Pd(PPh3)4 偶联，85 oC/16 h）的合成在 SI 里逐字"
               "给出，但它是单体不是 COF，只作为对应 COF 的 monomers 记录。正文另提到 ETTA 为购买的二胺（未给条件）。")})

# =====================================================================
# 4) 10.1021/jacs.7b10642 - lipase PS infiltrated into COFs
# =====================================================================
S4 = "10.1021_jacs.7b10642"
TAPB_FULL = "1,3,5-tris(4-aminophenyl)benzene"
Q_COFOME = Q(S4, "COF-OMe was synthesized similar to the reference.3 Typically, a Pyrex tube measuring",
             "afford COF-OMe (40.3 mg, 87%).")
Q_COFV = Q(S4, "Synthesis of COF-V COF-V was synthesized according to the literature.1", "the literature.1")
Q_COFOH = Q(S4, "Synthesis of COF-OH A Pyrex tube", "afford COF-OH (38.7 mg, 85%).")
Q_COFONa = Q(S4, "COF-ONa was obtained by the treatment of COF-OH (100 mg)", "dried under vacuum at 50 °C.")
Q_POPO = Q(S4, "Synthesis of POP-OMe To the mixture of 2,5-dimethoxyterephthalaldehyde (46.6 mg, 0.24 mmol)",
           "dried under vacuum at 50 °C.")
Q_POPV = Q(S4, "Synthesis of POP-V To a mixture of 2,5-divinylterephthalaldehyde (44.6 mg, 0.24 mmol)",
           "dried under vacuum at 50 °C.")
Q_PCN = Q(S4, "PCN-128 was synthesized according to the literature with a minor modification.2 In a 4 mL Pyrex vial",
          "to yield PCN-128.")
Q_INF = Q(S4, "As a typical run, to load lipase PS, 50 mg of COF-OMe was suspended fully in 5 mL of H2O",
          "dried under vacuum at room temperature overnight for catalytic evaluation.")
Q_INFO = Q(S4, "Infiltration of lipase PS into other porous materials was performed according to the above procedure",
           "as immobilization medium for PCN-128y.")

COFSOLV = [{"name": "1,2-dichlorobenzene",
            "volume_or_ratio": "5 vol. parts of the 1.1 mL of a 5:5:1 v/v/v solution with n-butylalcohol and "
                               "6 M aqueous acetic acid"},
           {"name": "n-butylalcohol",
            "volume_or_ratio": "5 vol. parts of the same 1.1 mL 5:5:1 v/v/v mixture"}]


def cof_solvothermal(yellow, yld, host_amt=None):
    return cond(solvents=copy.deepcopy(COFSOLV), temperature=T(120), time=H(3, "days"),
                catalyst={"name": "6 M aqueous acetic acid",
                          "amount": "1 vol. part of the 1.1 mL of the 5:5:1 v/v/v 1,2-dichlorobenzene/"
                                    "n-butylalcohol/6 M aqueous acetic acid solution (the SI gives only the "
                                    "5:5:1 ratio, not the individual volumes)"},
                method=("solvothermal imine polycondensation in a flame-sealed Pyrex tube (o.d.xi.d. = 9.5 x 7.5 mm2, "
                        "ca. 15 cm after sealing): aldehyde + TAPB in 1.1 mL of a 5:5:1 v/v/v solution of "
                        "1,2-dichlorobenzene/n-butylalcohol/6 M aqueous acetic acid, flash frozen at 77 K (liquid N2 "
                        "bath), evacuated and flame-sealed, heated at 120 °C for 3 days; %s precipitate isolated by "
                        "filtration, washed with anhydrous tetrahydrofuran by Soxhlet extraction for 2 days, dried "
                        "under vacuum%s" % (yellow, yld)))


def pop_cond(tmp):
    return cond(solvents=[{"name": "DMSO", "volume_or_ratio": "2 mL"}],
                temperature=T(tmp), time=H(48, "h"),
                catalyst=None,
                method=("metal-free solution polycondensation giving the amorphous porous organic polymer analogue "
                        "(Schlenk tube, no sealing under vacuum): aldehyde + TAPB in DMSO 2 mL, stirred at room "
                        "temperature for 12 h and then at %d °C for 48 h; isolated by filtration, washed with THF "
                        "and dried under vacuum at 50 °C" % tmp))


C_INFL = cond(
    solvents=[{"name": "H2O", "volume_or_ratio": "5 mL (suspension) + 5 mL (lipase PS solution)"},
              {"name": "phosphate buffer (50 mM, pH = 7.0)", "volume_or_ratio": "in the 5 mL lipase PS solution"}],
    temperature=T(25),
    time=H(6, "h"),
    catalyst=None,
    method=("physical infiltration (immobilisation) of lipase PS into the mesoporous COF channels - a step distinct "
            "from the COF synthesis: 50 mg of host suspended fully in 5 mL H2O by brief sonication, 5 mL of aqueous "
            "lipase PS (in 50 mM phosphate buffer, pH = 7.0) added, shaken at 500 rpm and 25 °C for 6 h to reach "
            "adsorption equilibrium; biocomposite separated by centrifugation, washed with 3 mL H2O twice, then "
            "ethanol (2 x 5 mL) and hexane (3 x 5 mL), dried under vacuum at room temperature overnight"))
mats4 = [
    M("COF-OMe", "SYNTHESIZED", "Supporting Information, Material synthesis - Synthesis of TPB-DMTP-COF (COF-OMe)",
      Q_COFOME,
      [mono("2,5-dimethoxyterephthalaldehyde", "2,5-dimethoxybenzene-1,4-dicarboxaldehyde (DMTP)",
            "23.3 mg, 0.12 mmol"),
       mono("1,3,5-tris(4-aminophenyl)benzene", TAPB_FULL, "28.0 mg, 0.08 mmol")],
      cof_solvothermal("yellow", " (40.3 mg, 87%)"), share=["COF-OH"], si_only=False, conf="high",
      notes="上一轮无 SI 时 COF-OMe 只在正文结果段被点名，判 CITED_ONLY；本轮 SI 的 'Synthesis of TPB-DMTP-COF "
            "(COF-OMe)' 制备段逐字给出 DMTP 23.3 mg/0.12 mmol + TAPB 28.0 mg/0.08 mmol、1.1 mL 5:5:1 v/v/v 二氯苯/"
            "正丁醇/6 M 醋酸、120 °C/3 days、Soxhlet 洗 2 days 与 40.3 mg (87%) 产率，改判 SYNTHESIZED。"
            "5:5:1 是体积比、论文没给各组分单独体积，溶剂比例照抄原文；催化剂是同一比例里的 6 M 醋酸，故 amount 照比例写。"),
    M("COF-OH", "SYNTHESIZED", "Supporting Information, Material synthesis - Synthesis of COF-OH", Q_COFOH,
      [mono("2,5-dihydroxyterephthalaldehyde",
            "2,5-dihydroxybenzene-1,4-dicarboxaldehyde (named 2,5-dimethoxyterephthalaldehyde in the SI paragraph)",
            "19.9 mg, 0.12 mmol"),
       mono("1,3,5-tris(4-aminophenyl)benzene", TAPB_FULL, "28.0 mg, 0.08 mmol")],
      cof_solvothermal("yellow-brown", " (38.7 mg, 85%)"), share=["COF-OMe"], si_only=False, conf="medium",
      notes="SI 有逐字的 'Synthesis of COF-OH' 制备段（醛 19.9 mg/0.12 mmol + TAPB 28.0 mg/0.08 mmol、1.1 mL 5:5:1 "
            "二氯苯/正丁醇/6 M 醋酸、120 °C/3 days、38.7 mg/85%），条件齐全改判 SYNTHESIZED。该段把醛印成 "
            "'2,5-dimethoxyterephthalaldehyde'，但正文明写 COF-OH 由 1,3,5-tris(4-aminophenyl)benzene 与 "
            "2,5-dihydroxyterephthalaldehyde 缩合而得，且 19.9 mg/0.12 mmol 折合摩尔质量约 166（二羟基醛 164.2），"
            "与二甲氧基醛（194.2，同段 COF-OMe 用 23.3 mg）不符，故按正文的二羟基醛填单体名、引文照抄未改；"
            "因 SI 这段自身有名称笔误，confidence 记 medium。"),
    M("COF-ONa", "SYNTHESIZED", "Supporting Information, Material synthesis - Synthesis of COF-ONa", Q_COFONa,
      [mono("COF-OH", None, "100 mg"),
       mono("NaOH", "sodium hydroxide", "20 mL of 1 M aqueous solution")],
      cond(solvents=[{"name": "H2O (NaOH aqueous solution, 1 M)", "volume_or_ratio": "20 mL"}],
           temperature=None,
           time=H(3, "h"),
           catalyst=None,
           method=("postsynthetic ion exchange (sodiation of the phenolic COF), a step distinct from the framework "
                   "synthesis: COF-OH (100 mg) treated with 1 M NaOH aqueous solution (20 mL) and stirred at room "
                   "temperature for 3 h; isolated by filtration, washed by water and acetone, dried under vacuum "
                   "at 50 °C")),
      share=[], si_only=False, conf="high",
      notes="钠化是独立的后修饰步骤，按规则不与母体 COF-OH 合并、也不抄它的溶剂热条件。SI 给出 COF-OH 100 mg、1 M "
            "NaOH 20 mL、室温搅拌 3 h、50 °C 真空干燥；交换步骤本身只写 'room temperature'、没有数值温度，故 "
            "temperature 留 null，把 50 °C 只当作干燥温度写进 method。催化剂栏无对应试剂，留 null。"),
    M("POP-OMe", "SYNTHESIZED", "Supporting Information, Material synthesis - Synthesis of POP-OMe", Q_POPO,
      [mono("2,5-dimethoxyterephthalaldehyde", "2,5-dimethoxybenzene-1,4-dicarboxaldehyde (DMTP)",
            "46.6 mg, 0.24 mmol"),
       mono("1,3,5-tris(4-aminophenyl)benzene", TAPB_FULL, "56.0 mg, 0.16 mmol")],
      pop_cond(120), share=[], si_only=False, conf="high",
      notes="COF-OMe 的非晶拟体（正文称 'an amorphous analogue of COF-OMe ... synthesized in DMSO'），SI 有自己的制备段："
            "DMTP 46.6 mg/0.24 mmol + TAPB 56.0 mg/0.16 mmol、DMSO 2 mL、室温 12 h 再 120 °C/48 h、50 °C 真空干燥。"
            "它是另一条反应路线（Schlenk 管、DMSO、两步升温），与 COF-OMe 条件不同，单独立条、不共享配方。"),
    M("POP-V", "SYNTHESIZED", "Supporting Information, Material synthesis - Synthesis of POP-V", Q_POPV,
      [mono("2,5-divinylterephthalaldehyde", "2,5-divinylterephthalaldehyde", "44.6 mg, 0.24 mmol"),
       mono("1,3,5-tris(4-aminophenyl)benzene", TAPB_FULL, "56.0 mg, 0.16 mmol")],
      pop_cond(100), share=[], si_only=False, conf="high",
      notes="SI 制备段逐字给出 2,5-二乙烯基对苯二甲醛 44.6 mg/0.24 mmol + TAPB 56.0 mg/0.16 mmol、DMSO 2 mL、室温 12 h "
            "再 100 °C/48 h。固化温度 100 °C 与 POP-OMe 的 120 °C 不同，故两条不互为同法制备。"),
    M("PCN-128", "SYNTHESIZED", "Supporting Information, Material synthesis - Synthesis of PCN-128", Q_PCN,
      [mono("ZrCl4", "zirconium(IV) chloride", "15.0 mg, 0.065 mmol, 3.6 equiv", "3.6 equiv"),
       mono("H4ETTC", "4',4''',4''''',4'''''''-(ethene-1,1,2,2-tetrayl)tetrakis(([1,1'-biphenyl]-4-carboxylic acid))",
            "15.0 mg, 0.018 mmol, 1.0 equiv", "1.0 equiv")],
      cond(solvents=[{"name": "N,N-dimethylformamide (DMF)", "volume_or_ratio": "2.0 mL"},
                     {"name": "trifluoroacetic acid", "volume_or_ratio": "0.2 mL"}],
           temperature=T(120),
           time=H(48, "h"),
           catalyst=None,
           method=("solvothermal growth of the Zr-MOF in a 4 mL Pyrex vial (minor modification of the literature "
                   "method): ZrCl4 + H4ETTC + trifluoroacetic acid ultrasonically dissolved in DMF, heated at "
                   "120 °C for 48 h; white crystals washed thoroughly with DMF and then acetone")),
      si_only=False, conf="high",
      notes="PCN-128 是论文选的 MOF 对照宿主（正文称介孔 MOF PCN-128y），SI 有逐字制备段：ZrCl4 15.0 mg/0.065 mmol/"
            "3.6 equiv + H4ETTC 15.0 mg/0.018 mmol/1.0 equiv、DMF 2.0 mL、三氟乙酸 0.2 mL、120 °C/48 h，故按'本篇"
            "实验段制备的材料'判 SYNTHESIZED（论文虽写 'according to the literature with a minor modification'，"
            "但本篇 SI 自己给了完整投料与条件）。它是 Zr-MOF 不是 COF，条件里的三氟乙酸论文未标注角色，"
            "故 catalyst 留 null、写进 solvents 与 method。"),
    M("lipase@COF-OMe", "SYNTHESIZED",
      "Supporting Information, Infiltration of lipase PS on Various Porous Materials", Q_INF,
      [mono("COF-OMe", None, "50 mg"),
       mono("lipase PS", None, "5 mL of aqueous solution prepared in 50 mM phosphate buffer (pH = 7.0)")],
      copy.deepcopy(C_INFL),
      share=["lipase@COF-V", "lipase@COF-OH", "lipase@COF-ONa", "lipase@POP-OMe", "lipase@POP-V"],
      si_only=False, conf="high",
      notes="酶负载是与骨架合成不同的独立步骤，单独立条。SI 的 typical run 逐字给出 COF-OMe 50 mg、H2O 5 mL、"
            "50 mM 磷酸缓冲液（pH 7.0）配制的脂肪酶 PS 水溶液 5 mL、500 rpm/25 °C/6 h、离心洗涤后真空室温过夜干燥。"
            "lipase PS 的酶源/全名论文没给，full_name 留 null；其 30 mg mL-1 储备浓度只在正文结果段出现，"
            "本条只抄 SI 实验段的用量。吸附等温步骤不是化学催化，catalyst 留 null。"),
]
for host in ["COF-V", "COF-OH", "COF-ONa", "POP-OMe", "POP-V"]:
    mats4.append(
        M("lipase@" + host, "SYNTHESIZED",
          "Supporting Information, Infiltration of lipase PS on Various Porous Materials (generalisation of the "
          "typical run for COF-OMe)", Q_INFO,
          [mono(host, None, "50 mg (per the typical run for COF-OMe)"),
           mono("lipase PS", None, "5 mL of aqueous solution prepared in 50 mM phosphate buffer (pH = 7.0)")],
          copy.deepcopy(C_INFL),
          share=["lipase@COF-OMe"] + ["lipase@" + h for h in ["COF-V", "COF-OH", "COF-ONa", "POP-OMe", "POP-V"]
                                     if h != host],
          si_only=False, conf="medium",
          notes="SI 明写 'Infiltration of lipase PS into other porous materials was performed according to the above "
                "procedure'，即与 lipase@COF-OMe 同法（50 mg 宿主、H2O 5 mL + 酶液 5 mL、500 rpm/25 °C/6 h），"
                "正文与 SI 图表也确实测得 lipase@%s（宿主 %s），故改判 SYNTHESIZED 并按同法填条件；"
                "该条没有单独给出的投料数，宿主用量按同法段的 50 mg 抄录、在括号里注明取自 COF-OMe 的 typical run。"
                % (host, host)))
mats4.append(
    M("COF-V", "CITED_ONLY",
      "Supporting Information, Material synthesis - Synthesis of COF-V (one-sentence literature reference, "
      "no procedure)", Q_COFV, [],
      cond(solvents=None, temperature=None, time=None, catalyst=None, method=None),
      si_only=False, conf="high",
      notes="SI 的 'Synthesis of COF-V' 小节只有一句 'COF-V was synthesized according to the literature'，既没有投料也没有"
            "条件；正文结果段虽点出它由 1,3,5-tris(4-aminophenyl)benzene 与 2,5-divinylterephthalaldehyde 缩合，但那是结果"
            "讨论而非制备段，两条门槛不齐，仍判 CITED_ONLY、条件留 null。它的酶负载复合体 lipase@COF-V 由本篇 SI 的 "
            "浸入 typical procedure 制得，单独成条。"))
write(S4, {"doi": BRIEFS[S4]["doi"], "safe": S4,
           "paper_title_zh": "共价有机框架孔环境调控与渗入其中酶性能的增强（脂肪酶 PS 固定化）",
           "review_paper": False, "materials": mats4,
           "missed_zh": (
               "本轮补齐 COF-OMe/COF-OH 两个骨架的单体投料、5:5:1 溶剂比例、6 M 醋酸、120 °C/3 days 与产率，"
               "补齐 COF-ONa 的钠化后修饰（1 M NaOH 20 mL、3 h）、POP-OMe/POP-V 的 DMSO 非晶路线（室温 12 h + 120 °C 或 "
               "100 °C/48 h）、PCN-128 的溶剂热条件，以及 6 条 lipase@ 复合物的浸入固定化条件（25 °C/6 h、500 rpm）。"
               "COF-V 与单体 1,3,5-tris(4-aminophenyl)benzene、2,5-divinylterephthalaldehyde 在本篇都只写'按文献合成'，"
               "无制备细节，条件留 null；COF-V 因此仍是 CITED_ONLY。"
               "两处未立条：FITC 标记 lipase@COF-OMe 的后修饰段（FITC 2.5 mg、乙醇 5 mL、60 °C/6 h）在 brief 的 "
               "si_excerpt 窗口之外且只是荧光探针标记；购买的 MCM-41 及其 lipase@MCM-41 复合物属无机硅对照，非 COF 类。")})

# =====================================================================
# self-check: chunk coverage against paper_excerpt + si_excerpt + si_text + main_text
# =====================================================================
print()
print("=" * 78)
fails = []
gain = {}
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = ORIG[safe]
    hay = squash(src["paper_excerpt"]) + squash(src["si_excerpt"]) + squash(src["si_text"]) + squash(src["main_text"])
    hay_brief = squash(src["paper_excerpt"]) + squash(src["si_excerpt"])
    hay_si_brief = squash(src["si_excerpt"])
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    counts = {"SYNTHESIZED": 0, "CITED_ONLY": 0, "NOT_IN_PAPER": 0}
    fields = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
    for mat in tr["materials"]:
        q = mat.get("evidence_quote") or ""
        sq = squash(q)
        cs = [sq[i:i + 24] for i in range(0, len(sq), 24)]
        cs = [c for c in cs if len(c) >= 12]
        miss = [c for c in cs if c and c not in hay]
        mb = [c for c in cs if c and c not in hay_si_brief]
        cov = 1 - len(miss) / max(len(cs), 1)
        where = "brief si_excerpt" if not mb else "SI-file/main-text only"
        st = (mat.get("status") or "").upper()
        verdict = "OK"
        if st in ("SYNTHESIZED", "CITED_ONLY") and cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, mat["material_name_in_paper"], "chunk coverage %.0f%%" % (100 * cov), miss[:2]))
        # si_only flag consistency
        flag = mat.get("si_only")
        want = bool(mb)
        if st == "SYNTHESIZED" and flag != want:
            verdict += "/si_only?"
            fails.append((safe, mat["material_name_in_paper"],
                          "si_only=%s but quote_in_brief=%s" % (flag, not mb)))
        counts[st] = counts.get(st, 0) + 1
        if st == "SYNTHESIZED":
            c = mat.get("conditions") or {}
            for k in fields:
                v = c.get(k)
                if v not in (None, [], {}, ""):
                    fields[k] += 1
        print("   [%-11s] %-16s cov=%3.0f%% len=%4d src=%-24s si_only=%-5s -> %s"
              % (st, mat["material_name_in_paper"], 100 * cov, len(q), where, flag, verdict))
    gain[safe] = (counts, fields)

print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)
print()
for safe, (counts, fields) in gain.items():
    print("%-24s %s fields_populated=%s" % (safe, counts, fields))
