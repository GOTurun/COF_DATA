# -*- coding: utf-8 -*-
"""Build traces_SI/<safe>/extract.json for the 4 SI-round papers.

evidence_quote strings are SLICED programmatically from the brief's paper_excerpt /
si_excerpt (or, when the brief window truncates them, the local SI/main text) so they
stay byte-for-byte verbatim; only whitespace runs are collapsed to single spaces, which
is what squash()/quote_coverage() ignore anyway.

A slice is never allowed to cross a '===== ... =====' block marker.
"""
import copy
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
ORIG = {}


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


SOURCES = {}


def Q(safe, a, b):
    q, key = slice_quote(safe, a, b)
    SOURCES.setdefault(safe, []).append((a[:40], key))
    return q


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


def write(safe, obj):
    d = os.path.join(WORK, "traces_SI", safe)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(obj["materials"]), "materials")


SAFES = ["10.1002_adma.202406256", "10.1002_adma.73490",
         "10.1002_advs.201900547", "10.1002_advs.201902988"]
BRIEFS = {}
ORIG = {}
for _s in SAFES:
    _b, _src = load(_s)
    BRIEFS[_s] = _b
    ORIG[_s] = _src

# =====================================================================
# 1) 10.1002/adma.202406256 - COF microspheres by self-limited dynamic linker exchange
# =====================================================================
S1 = "10.1002_adma.202406256"
Q_PCOF = Q(S1, "First, 14 mg of TPB (0.04 mmol) and 12 mg of DMTP (0.06 mmol) were weighed",
           "The solid was washed with THF and acetone and dried under vacuum at 60 °C for 12 h.")
Q_ECOF = Q(S1, "10 mg of PCOF, 10 eq. of EMs (calculated based on 10 times the amount of DMTP in PCOF)",
           "The obtained yellow powder was washed with THF and acetone and dried under vacuum at 60 ℃ for 12 h.")
Q_CD = Q(S1, "400 mg SH-β-CD was dispersed into 2 mL DMF mixed solvent",
         "to obtain a yellow powder.")
Q_AU = Q(S1, "30 mg of PCOF was dispersed sonically into 6 mL MeOH.",
         "which was PCOF@Au NPs.")

TPB_FULL = "1,3,5-tris(4-aminophenyl)benzene"
DMTP_FULL = "2,5-dimethoxyterephthalaldehyde"
SECT_PCOF = "Supporting Information, 2. Synthesis — 2.1 Synthesis of PCOF"
SECT_ECOF = "Supporting Information, 2. Synthesis — 2.2 Synthesis of ECOFs based on linker exchange strategy"

C_PCOF = cond(
    solvents=[{"name": "ACN", "volume_or_ratio": "5 mL"}],
    temperature=None,
    time={"value": 72, "unit": "h"},
    catalyst={"name": "HAc (12 M)", "amount": "60 μl"},
    method=("room-temperature solution imine condensation in a 10 mL glass bottle (not solvothermal): TPB and DMTP "
            "weighed in, 5 mL ACN added, sonicated 1 min, 60 μl of 12 M HAc added, vortexed 10 s, left standing at "
            "room temperature for 72 h; precipitate collected by centrifugation, washed with THF and acetone, "
            "dried under vacuum at 60 °C for 12 h"))
C_ECOF = cond(
    solvents=[{"name": "ACN", "volume_or_ratio": "4 mL"}],
    temperature={"value": 90, "unit": "°C"},
    time={"value": 72, "unit": "h"},
    catalyst={"name": "HAc (12 M)", "amount": "40 μl"},
    method=("'self-limited dynamic linker exchange' (COF-to-COF imine linker substitution, a postsynthesis "
            "modification of the parent PCOF): 10 mg PCOF + 10 eq. of the functional linker sealed in a 10 mL "
            "Schenk bottle with 4 mL ACN and 40 μl 12 M HAc, reacted under vacuum at 90 °C for 72 h; washed with "
            "THF and acetone, dried under vacuum at 60 °C for 12 h"))
EMFULL = {"EM-1": None, "EM-2": "FPBA-Trp-CH3", "EM-3": None,
          "EM-4": None, "EM-5": None, "EM-6": None}
EMNOTE = {
    "EM-1": "EM-1 的制备在 SI 2.3（DHTP + (S)-2-methylbutyl 4-methylbenzenesulfonate，K2CO3/DMF，100 °C/12 h），"
            "论文只给代号 EM-1、未给化学全名，full_name 留 null。",
    "EM-2": "SI 2.4.4 明写 'Synthesis of FPBA-Trp-CH3 (EM-2)'，故 full_name 照抄 FPBA-Trp-CH3。",
    "EM-3": "EM-3 由 DEG-Br 与 4-formylphenylboronic acid 经 Pd(PPh3)4 偶联合成（SI 2.5.2），论文只给代号。",
    "EM-4": "回收到的 SI 只到 2.5（EM-3）就跳到 2.6（ECOF-6@β-CD），EM-4 的合成段/全名不在 brief 与本地 SI 里，"
            "full_name 与单体用量留 null；SI 1.1 里购买的 2,5-divinylterephthalaldehyde、2,5-dioctoxyterephthalaldehyde "
            "等只是可能对应，论文没有明说，不猜。",
    "EM-5": "同 EM-4：本地 SI 没有 2.5 之后的 EM-5 合成段，full_name/用量留 null，不猜。",
    "EM-6": "本地 SI 没有 EM-6 的合成段；正文只按 'EM-1–EM-6' 列出交换度，full_name/用量留 null。",
}
mats1 = []
mats1.append(M("PCOF", "SYNTHESIZED", SECT_PCOF, Q_PCOF,
               [mono("TPB", TPB_FULL, "14 mg, 0.04 mmol"), mono("DMTP", DMTP_FULL, "12 mg, 0.06 mmol")],
               copy.deepcopy(C_PCOF), conf="high",
               notes="SI 制备段 '2.1 Synthesis of PCOF' 逐字给出两个单体（TPB 胺 + DMTP 醛）的 mg 与 mmol、溶剂 ACN 5 mL、"
                     "催化剂 12 M HAc 60 μl、室温 72 h 与后处理，两条门槛都满足。上一轮无 SI 时只能在正文结果段见到 PCOF 而判"
                     " CITED_ONLY，本轮凭 SI 改判 SYNTHESIZED。论文未给摩尔比，molar_ratio 留 null；'room temperature' 非数值，"
                     "temperature 置 null 并把原文措辞写进 method。TPB/DMTP 全名取自 SI 1.1 Materials。"))
ECOF_NAMES = ["ECOF-1", "ECOF-2", "ECOF-3", "ECOF-4", "ECOF-5", "ECOF-6"]
for nm in ECOF_NAMES:
    em = "EM-" + nm.split("-")[1]
    others = [x for x in ECOF_NAMES if x != nm]
    mats1.append(M(nm, "SYNTHESIZED", SECT_ECOF, Q_ECOF,
                   [mono("PCOF", None, "10 mg"), mono(em, EMFULL[em], "10 eq.")],
                   copy.deepcopy(C_ECOF), share=others, conf="high" if em in ("EM-1", "EM-2", "EM-3") else "medium",
                   notes="SI 通用制备段 '2.2 Synthesis of ECOFs based on linker exchange strategy' 逐字给出母体 PCOF 10 mg、"
                         "功能连接体 10 eq.、ACN 4 mL、12 M HAc 40 μl、真空封管 90 °C/72 h，即 %s 由 PCOF 与 %s 经连接体交换"
                         "（后修饰）制得，母体 PCOF 的单体与条件不抄到本条。六个 ECOF 共用这一段同法制备、只有所用 EM 不同，"
                         "故彼此 share_recipe_with；%s" % (nm, em, EMNOTE[em])))
mats1.append(M("ECOF-6@β-CD", "SYNTHESIZED",
               "Supporting Information, 2. Synthesis — 2.6 Synthesis of ECOF-6@β-CD "
               "(the paragraph is in the complete SI file; it falls outside the brief's si_excerpt window)", Q_CD,
               [mono("ECOF-6", None, "100 mg"), mono("SH-β-CD", None, "400 mg"),
                mono("2,2'-Azobis(2-methylpropionitrile)", "AIBN", "10 mg")],
               cond(solvents=[{"name": "DMF", "volume_or_ratio": "2 mL"}],
                    temperature={"value": 60, "unit": "°C"},
                    time={"value": 48, "unit": "h"},
                    catalyst=None,
                    method=("postsynthetic modification of ECOF-6 (independent step, not merged with ECOF-6): SH-β-CD "
                            "dispersed in 2 mL DMF by sonication, ECOF-6 and AIBN added, stirred and heated at 60 °C "
                            "for 48 h under N2; washed with DMF, H2O, MeOH and THF, dried under vacuum at 60 °C for 12 h")),
               si_only=True, conf="high",
               notes="后修饰（接枝 β-CD）单独成条：SI 2.6 给出 ECOF-6 100 mg、SH-β-CD 400 mg、AIBN 10 mg、DMF 2 mL、"
                     "N2 下 60 °C/48 h，满足门槛。AIBN 是自由基引发剂、论文未标注其角色，故 catalyst 留 null、"
                     "把名称与用量写进 monomers 与 method，不作解读。SH-β-CD 的来处/全名论文没给，full_name 留 null。"
                     "该制备段在完整 SI 文件（si_text）里，brief 的 si_excerpt 窗口截在 EM-3 之前，故 si_only=true。"))
mats1.append(M("PCOF@Au NPs", "SYNTHESIZED",
               "Supporting Information, 2. Synthesis — 2.7 Synthesis of PCOF@Au NPs "
               "(the paragraph is in the complete SI file; it falls outside the brief's si_excerpt window)", Q_AU,
               [mono("PCOF", None, "30 mg"),
                mono("HAuCl4·4H2O", "hydrogen tetrachloroaurate(III) hydrate", "3.2 mg, 7.65 μmol"),
                mono("NaBH4", "sodium borohydride", "75.7 mg, 2 mmol")],
               cond(solvents=[{"name": "MeOH", "volume_or_ratio": "6 mL"},
                              {"name": "MeOH", "volume_or_ratio": "1 mL (for the NaBH4 solution)"}],
                    temperature=None,
                    time={"value": "24 h (HAuCl4 contact) + 2 h (NaBH4 reduction)", "unit": None},
                    catalyst=None,
                    method=("in-situ growth of Au nanoparticles on the as-made PCOF (separate step from PCOF): PCOF "
                            "dispersed sonically in 6 mL MeOH, HAuCl4·4H2O added and stirred 24 h at room temperature, "
                            "NaBH4 in 1 mL MeOH added dropwise, reacted 2 h; centrifuged, washed with MeOH, DCM and H2O, "
                            "dried under vacuum at 60 °C for 12 h; used as the probe for the surface-reconstruction study")),
               si_only=True, conf="high",
               notes="金属化/负载步骤单独成条，不抄母体 PCOF 的条件。SI 2.7 给出 PCOF 30 mg、MeOH 6 mL、"
                     "HAuCl4·4H2O 3.2 mg (7.65 μmol)、室温 24 h、NaBH4 75.7 mg (2 mmol) 再反应 2 h。"
                     "'room temperature' 非数值故 temperature 留 null；两步时间合并写在 time/method。"
                     "该段同样在完整 SI 文件里、超出 brief 的 si_excerpt 窗口，故 si_only=true。"))
write(S1, {"doi": BRIEFS[S1]["doi"], "safe": S1,
           "paper_title_zh": "自限制动态连接体交换合成功能化共价有机框架微球及其作为色谱固定相",
           "review_paper": False, "materials": mats1,
           "missed_zh": (
               "本轮补上 PCOF（母体）、ECOF-1–ECOF-6（连接体交换后修饰）、ECOF-6@β-CD（接枝 β-CD）与 PCOF@Au NPs（Au 负载）"
               "共 8 条制备条件；单体全名只在 SI 1.1 列出，未列出的 EM-1/EM-3–EM-6 一律留 null。"
               "EM-4–EM-6 与 SH-β-CD 的合成/规格不在回收到的 SI 里（SI 从 2.5 EM-3 直接跳到 2.6 ECOF-6@β-CD）。"
               "两处对照产物没有正式名称、故未单独立条：正文/SI 27 提到以无侧链的对苯二甲醛 TP 作连接体交换（交换度 70.8%，"
               "Figure S33 只称 'ECOF'），以及 SI 2.2 末尾 'TPB 直接与各种 EM 反应' 的控制样品（Figure S25/S26）。"
               "各 ECOF 的交换度、粒径（1/0.5/0.2 μm）等属于结果而非条件。")})

# =====================================================================
# 2) 10.1002/adma.73490 - thiophene-bipyridine COFs for H2O2 photosynthesis
# =====================================================================
S2 = "10.1002_adma.73490"
BTT_FULL = "Benzo[1,2-b:3,4-b':5,6-b'']trithiophene-2,5,8-tricarbaldehyde"
START2 = "Benzo[1,2-b:3,4-b\u2019:5,6-b\u201d] trithiophene-2,5,8-tricarbaldehyde (BTT, 33 mg, 0.1 mmol)"
BT = [
    ("BT-Ben-COF", "1,4-diaminobenzene", "1,4-diaminobenzene", "16.2 mg, 0.15 mmol",
     [{"name": "o-dichlorobenzene (o-DCB)", "volume_or_ratio": "co-solvent with n-butanol, V/V=1:1, 2 ml"},
      {"name": "n-butanol", "volume_or_ratio": "co-solvent with o-DCB, V/V=1:1, 2 ml"}],
     0.15, 3, "days", "93", "brown", "3 min", "THF for three times",
     "Section S1.2.1 Synthesis of BT-Ben-COF",
     ["BT-Bph-COF"]),
    ("BT-Bph-COF", "benzidine", "benzidine (1,1'-biphenyl-4,4'-diamine)", "27.7 mg, 0.15 mmol",
     [{"name": "o-dichlorobenzene (o-DCB)", "volume_or_ratio": "co-solvent with n-butanol, V/V=1:1, 2 ml"},
      {"name": "n-butanol", "volume_or_ratio": "co-solvent with o-DCB, V/V=1:1, 2 ml"}],
     0.15, 3, "days", "85", "yellow", "3 min", "THF for three times",
     "Section S1.2.2 Synthesis of BT-Bph-COF",
     ["BT-Ben-COF"]),
    ("BT-Bpy-COF", "2,2'-bipyridine-5,5'-diamine", "2,2'-bipyridyl-5,5'-diamine", "37.2 mg, 0.2 mmol",
     [{"name": "o-dichlorobenzene (o-DCB)", "volume_or_ratio": "co-solvent with n-butanol, V/V=1:1, 2 ml"},
      {"name": "n-butanol", "volume_or_ratio": "co-solvent with o-DCB, V/V=1:1, 2 ml"}],
     0.1, 5, "days", "72", "yellow", "15 min", "THF and DMF for three times",
     "Section S1.2.3 Synthesis of BT-Bpy-COF",
     ["BT-CO-COF"]),
    ("BT-CO-COF", "2,7-diamino-9-fluorenone", "2,7-diamino-9-fluorenone", "42 mg, 0.2 mmol",
     [{"name": "o-dichlorobenzene (o-DCB)", "volume_or_ratio": "co-solvent with n-butanol, V/V=1:1, 2 ml"},
      {"name": "n-butanol", "volume_or_ratio": "co-solvent with o-DCB, V/V=1:1, 2 ml"}],
     0.1, 7, "days", "87", "red", "15 min", "THF and acetone three times",
     "Section S1.2.4 Synthesis of BT-CO-COF",
     ["BT-Bpy-COF"]),
    ("BT-SO-COF", "3,7-diaminodibenzo[b,d]thiophene 5,5-dioxide",
     "3,7-diaminodibenzo[b,d]thiophene 5,5-dioxide", "49.2 mg, 0.2 mmol",
     [{"name": "1,4-Dioxane", "volume_or_ratio": "co-solvent with o-DCB, V/V=1:1, 2 ml"},
      {"name": "o-DCB", "volume_or_ratio": "co-solvent with 1,4-dioxane, V/V=1:1, 2 ml"}],
     0.2, 7, "days", "67", "yellow", "15 min", "tetrahydrofuran and acetone three times",
     "Section S1.2.4 (second occurrence) Synthesis of BT-SO-COF",
     []),
]
mats2 = []
for (nm, diam_name, diam_full, diam_amt, solv, hacc, days, dunit, yld, colour, son, wash, sect, share) in BT:
    q = Q(S2, START2 + ", " + diam_name, "isolated yield of %s%%." % yld)
    c = cond(
        solvents=solv,
        temperature={"value": 120, "unit": "°C"},
        time={"value": days, "unit": "days"},
        catalyst={"name": "acetic acid aqueous solution (6 M)", "amount": "%s ml" % ("%.2f" % hacc).rstrip("0").rstrip(".")},
        method=("solvothermal imine (Schiff-base) condensation in a 10 ml Pyrex tube: BTT + %s dissolved in the mixed "
                "solvent, sonicated %s, 6 M aq. acetic acid added and sonicated again, degassed by three "
                "freeze-pump-thaw cycles, tube sealed off and heated at 120 °C for %d days; powder washed with %s, "
                "Soxhlet extracted by THF (overnight for the 3-day samples, until the effluent was colorless for the "
                "longer ones), dried under vacuum at 120 °C; %s powder, isolated yield %s%%"
                % (diam_name, son, days, wash, colour, yld)))
    mats2.append(M(nm, "SYNTHESIZED",
                   "Supporting Information, Section S1.2 Synthesis of BTCOFs — " + sect, q,
                   [mono("BTT", BTT_FULL, "33 mg, 0.1 mmol"), mono(diam_name, diam_full, diam_amt)],
                   c, share=share, si_only=False, conf="high",
                   notes="上一轮本地无 SI、正文只有结果段的方法概述句，五个 BT-COF 全判 CITED_ONLY；本轮 brief 带上真实 SI，"
                         "Section S1.2 有逐字的 'Synthesis of %s' 制备段（BTT 33 mg/0.1 mmol + %s，o-DCB/n-butanol 或 "
                         "dioxane/o-DCB 1:1 2 ml、6 M 醋酸水溶液 %s ml、三次冻抽-泵-融封管、120 °C %d 天、产率 %s%%），"
                         "两条门槛都满足，改判 SYNTHESIZED。论文给 mg/mmol 但没写摩尔比，molar_ratio 留 null。"
                         "注意 SI 五段末尾都把产物名印成 'BT-Ben-COF'（只有 BT-SO-COF 段写对），这是 SI 的笔误，引文照抄未改，"
                         "材料名按各自小节标题填写。" % (nm, diam_amt, ("%s ml" % hacc), days, yld)))
write(S2, {"doi": BRIEFS[S2]["doi"], "safe": S2,
           "paper_title_zh": "把光生电子空间限域在共价有机框架催化位点上实现高效光催化合成过氧化氢",
           "review_paper": False, "materials": mats2,
           "missed_zh": ("五个 BT-COF 的单体投料、溶剂比例、催化剂用量、温度与时间全部来自 SI Section S1.2，本轮补齐；"
                         "论文未给单体摩尔比与 BET 之外的合成产率以外的量。正文还提到 'the corresponding amorphous polymers "
                         "were also synthesized' 作为对照，但这些无定形聚合物没有命名、SI 也没有对应制备段，故未提取。"
                         "SI 里 1,2-dichlorobenzene 与 o-DCB、以及 '3 ml … mixed solution (V/V=1:1, 2 ml)' 的体积写法自相矛盾，"
                         "照抄原文比例、不修正。")})

# =====================================================================
# 3) 10.1002/advs.201900547 - ammoniating COF for uranium extraction
# =====================================================================
S3 = "10.1002_advs.201900547"
Q_COFSO3H = Q(S3, "Synthesis of COF-SO3H. 0.3 mmol (63mg) of 2,4,6-Triformylphloroglucinol",
              "The resulting dark red powder was dried at 120 °C under vacuum for 12 hours.")
Q_NH4 = Q(S3, "with 10 mL (1%) ammonium hydroxide and stir for 30 hours",
          "The resulting dark red powder was dried at 60 °C under vacuum for 12 hours.")
Q_TPDO = Q(S3, "which is comparable with some outstanding adsorbents",
           "MIPAFs-11c with Kd = 6.98 × 105 mL g−1,[11c] and COF-TpDb-AO with Kd = 3.6 × 108 mL g−1.[11b]")
TP_FULL = "2,4,6-triformylphloroglucinol (phloroglucinol-1,3,5-tricarbaldehyde, Tp)"
DBSA_FULL = "2,5-diaminobenzenesulfonic acid"
mats3 = []
mats3.append(M("COF-SO3H", "SYNTHESIZED",
               "Supporting Information, Experimental Section — Synthesis of COF-SO3H", Q_COFSO3H,
               [mono("2,4,6-Triformylphloroglucinol", TP_FULL, "0.3 mmol (63mg)"),
                mono("2,5-diaminobenzenesulfonic acid", DBSA_FULL, "0.45 mmol (84.7mg)")],
               cond(solvents=[{"name": "butyl alcohol", "volume_or_ratio": "1.5 mL"},
                              {"name": "1,2-dichlorobenzene", "volume_or_ratio": "1.5mL"}],
                    temperature={"value": 120, "unit": "°C"},
                    time={"value": 3, "unit": "days"},
                    catalyst={"name": "aqueous acetic acid (3 M)", "amount": "0.5 mL"},
                    method=("solvothermal β-ketoenamine (imine/enamine-keto tautomerisation) polycondensation in a Pyrex "
                            "tube: sonicated 20 min, 3 M aq. acetic acid added, degassed by three freeze-pump-thaw cycles, "
                            "sealed under vacuum and heated at 120 °C for 3 days; cooled, washed with deionized water, "
                            "dimethylacetamide and acetone, dried at 120 °C under vacuum for 12 hours; dark red powder")),
               si_only=False, conf="high",
               notes="上一轮无 SI 时只能凭正文 'we first deliberately prepared the SO3H-anchored COF (COF-SO3H)' 判 "
                     "CITED_ONLY；本轮 SI 实验段逐字给出两个单体投料（0.3 mmol/63 mg 与 0.45 mmol/84.7 mg）、"
                     "丁醇 1.5 mL/o-DCB 1.5 mL、3 M 醋酸 0.5 mL、120 °C/3 days 与纯化步骤，改判 SYNTHESIZED。"
                     "该句把第二个单体也印成 '2,4,6-Triformylphloroglucinol'（与第一个同名，两个三醛无法成框），"
                     "但其 84.7 mg/0.45 mmol 折合摩尔质量 188.2 g·mol−1，与同段上文刚制备的 2,5-diaminobenzenesulfonic acid "
                     "(C6H8N2O3S, 188.2) 完全一致，故按该二胺填写；所有数值照抄原文、未改动。63 mg/0.3 mmol（折合 210）"
                     "与三醛 178 不符，同样按原文抄录、不猜真实投料。论文没写摩尔比，molar_ratio 留 null。"))
mats3.append(M("[NH4]+[COF-SO3−]", "SYNTHESIZED",
               "Supporting Information, Experimental Section — Synthesis of [NH4]+[COF-SO3-]", Q_NH4,
               [mono("COF-SO3H", None, "50 mg"),
                mono("ammonium hydroxide", "NH3·H2O (1%)", "10 mL (1%)")],
               cond(solvents=[{"name": "1% ammonium hydroxide (aq.)", "volume_or_ratio": "10 mL"}],
                    temperature=None,
                    time={"value": 30, "unit": "hours"},
                    catalyst=None,
                    method=("postsynthetic ion exchange (ammoniation of the as-prepared COF-SO3H, a step distinct from "
                            "the framework synthesis): COF-SO3H added to a 20 mL glass bottle with 10 mL 1% ammonium "
                            "hydroxide and stirred for 30 hours; washed by deionized water, acetone and methanol, "
                            "dried at 60 °C under vacuum for 12 hours; dark red powder")),
               si_only=False, conf="high",
               notes="胺化是独立的离子交换后修饰步骤，按规则不与母体 COF-SO3H 合并、也不抄它的溶剂热条件。SI 给出 "
                     "COF-SO3H 50 mg、1% 氨水 10 mL、搅拌 30 hours、60 °C 真空干燥 12 hours；交换步骤本身没有给温度，"
                     "temperature 留 null（60 °C 只是干燥温度，已写进 method 不误当作反应温度）。催化剂栏无对应试剂，留 null。"))
mats3.append(M("COF-TpDb-AO", "CITED_ONLY",
               "Results discussion (main text, Kd comparison sentence) — not a synthesis paragraph", Q_TPDO,
               [],
               cond(solvents=None, temperature=None, time=None, catalyst=None,
                    method=None),
               si_only=False, conf="high",
               notes="正文结果段只把它当作文献[11b]的对比吸附剂点名（Kd = 3.6 × 108 mL g−1），SI Table S2 也只列它的吸附量"
                     "408 mg/g 与文献出处；本篇没有任何 COF-TpDb-AO 的制备描述，按门槛判 CITED_ONLY，单体一律留 null。"))
write(S3, {"doi": BRIEFS[S3]["doi"], "safe": S3,
           "paper_title_zh": "胺化磺酸功能共价有机框架通过离子交换与配位协同高效选择性萃取铀离子",
           "review_paper": False, "materials": mats3,
           "missed_zh": ("本轮补齐 COF-SO3H 的溶剂热条件（丁醇/1,2-二氯苯 1.5 mL+1.5 mL、3 M 醋酸 0.5 mL、120 °C/3 days）"
                         "与 [NH4]+[COF-SO3−] 的胺化后修饰条件（1% 氨水 10 mL、30 hours）。"
                         "2,4,6-Triformylphloroglucinol 与 2,5-diaminobenzenesulfonic acid 两个单体的合成本身也在 SI 实验段"
                         "（三氟乙酸/100 ℃ 与发烟硫酸/145 ℃），它们是单体而非 COF，故未立为材料条目。"
                         "两个 COF 都没有给产率；活化（CH3OH 三天、110 °C/24 h）与铀吸附批次/穿透实验条件属测试而非合成，未提。")})

# =====================================================================
# 4) 10.1002/advs.201902988 - alkene/imide/imine-linked COFs for PHE
# =====================================================================
S4 = "10.1002_advs.201902988"
Q_ALK = Q(S4, "A pyrex tube was charged with 1,3,5-tris(4-formylphenyl)benzene (TFPB, 0.25 mmol)",
          "to obtain the final product in 86 % isolated yield.")
Q_IMI = Q(S4, "A Pyrex tube was charged with 1,3,5-tris(4-aminophenyl)benzene (TAPB, 0.1 mmol)",
          "to obtain the final product in 85 % isolated yield.")
Q_IMN = Q(S4, "A Pyrex tube was charged with 1,3,5-tris(4-aminophenyl)benzene (TAPB, 0.20 mmol)",
          "to obtain the final product in 81 % isolated yield.")
mats4 = []
mats4.append(M("COF-alkene", "SYNTHESIZED",
               "Supporting Information, Materials Synthesis — Synthesis of COF-alkene (Scheme S1, Table S1)", Q_ALK,
               [mono("TFPB", "1,3,5-tris(4-formylphenyl)benzene", "0.25 mmol"),
                mono("PDAN", "p-phenylenediacetonitrile", "0.4 mmol")],
               cond(solvents=[{"name": "mesitylene/1,4-dioxane", "volume_or_ratio": "8 ml, 1/5 by vol."}],
                    temperature={"value": 90, "unit": "°C"},
                    time={"value": 3, "unit": "days"},
                    catalyst={"name": "aqueous NaOH solution", "amount": "1.6 mL, 6 M"},
                    method=("solvothermal Knoevenagel-type condensation giving the cyano-substituted alkene linkage "
                            "(modifed literature method): degassed by three freeze-pump-thaw cycles and sealed under "
                            "vacuum, heated at 90 ℃ for 3 days; precipitate isolated by filtration, Soxhlet extracted "
                            "by THF, ethanol and water, freeze-dried for 24 h; 86 % isolated yield")),
               conf="high",
               notes="上一轮无 SI，正文只说 'three structurally related COFs with different linkages are constructed'，"
                     "无法给出制备段；本轮 SI 逐字给出 TFPB 0.25 mmol + PDAN 0.4 mmol、mesitylene/1,4-dioxane 8 ml (1/5)、"
                     "6 M NaOH 水溶液 1.6 mL 作催化剂、90 ℃/3 days 与 86% 产率，改判 SYNTHESIZED。"
                     "论文给 mmol 但没写摩尔比，molar_ratio 留 null。正文/图中写作 'COF–alkene'（长破折号），SI 写作 "
                     "'COF-alkene'，另名 2DPPV；单体投料没有 mg 数（SI 里对应 Table S1，未展开）。"))
mats4.append(M("COF-imide", "SYNTHESIZED",
               "Supporting Information, Materials Synthesis — Synthesis of COF-imide (Scheme S2, Table S2)", Q_IMI,
               [mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", "0.1 mmol"),
                mono("PMDA", "pyromellitic dianhydride", "0.15 mmol")],
               cond(solvents=[{"name": "N-methyl pyrrolidone (NMP)", "volume_or_ratio": "2 ml"},
                              {"name": "mesitylene", "volume_or_ratio": "2 mL"},
                              {"name": "isoquinoline", "volume_or_ratio": "0.4 ml"},
                              {"name": "water", "volume_or_ratio": "0.2 mL"}],
                    temperature={"value": 200, "unit": "°C"},
                    time={"value": 5, "unit": "days"},
                    catalyst=None,
                    method=("solvothermal imide-linkage polycondensation (reported method, PI-COF-2): TAPB + PMDA in the "
                            "four-component solvent mixture, degassed by three freeze-pump-thaw cycles, sealed under "
                            "vacuum, placed in an oven at 200 ℃ for 5 days; precipitate filtered, Soxhlet extracted by "
                            "acetone, ethanol and water, freeze-dried 24 h; 85 % isolated yield")),
               conf="high",
               notes="SI 制备段逐字给出 TAPB 0.1 mmol + PMDA 0.15 mmol、NMP 2 ml/均三甲苯 2 mL/异喹啉 0.4 ml/水 0.2 mL、"
                     "200 ℃/5 days、85% 产率，虽然句子开头写 'synthesized according to the reported method[4]'（另名 PI-COF-2），"
                     "但本篇 SI 自己给了完整操作，满足两条门槛，判 SYNTHESIZED。isoquinoline 在论文里与溶剂并列、"
                     "未被标注为催化剂，故 catalyst 留 null、把它连同体积写进 solvents 与 method，不作解读。"))
mats4.append(M("COF-imine", "SYNTHESIZED",
               "Supporting Information, Materials Synthesis — Synthesis of COF-imine (Scheme S3, Table S3)", Q_IMN,
               [mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", "0.20 mmol"),
                mono("TPAL", "terephthalaldehyde (spelled 'terephthaladehyde' in the SI)", "0.24 mmol")],
               cond(solvents=[{"name": "o-DCB (o-dichlorobenzene)", "volume_or_ratio": "4 mL"},
                              {"name": "n-butanol", "volume_or_ratio": "4 ml"}],
                    temperature={"value": 120, "unit": "°C"},
                    time={"value": 3, "unit": "days"},
                    catalyst={"name": "aqueous acetic acid (6 M)", "amount": "1 mL"},
                    method=("solvothermal imine condensation (literature method with some modification, TPB-TP-COF): "
                            "degassed by three freeze-pump-thaw cycles, sealed under vacuum, heated at 120 ℃ for 3 days; "
                            "precipitate filtered, Soxhlet extracted by THF, ethanol and water, freeze-dried 24 h; "
                            "81 % isolated yield")),
               conf="high",
               notes="SI 制备段逐字给出 TAPB 0.20 mmol + TPAL 0.24 mmol、o-DCB 4 mL/n-butanol 4 ml、6 M 醋酸水溶液 1 mL、"
                     "120 ℃/3 days、81% 产率，判 SYNTHESIZED（另名 TPB-TP-COF）。TPAL 的化学全名论文印成 "
                     "'terephthaladehyde'（疑似漏字母），照抄并注明。三个 COF 的连接体不同、条件各异，不互为同法制备，"
                     "share_recipe_with 留空。"))
write(S4, {"doi": BRIEFS[S4]["doi"], "safe": S4,
           "paper_title_zh": "腈基取代烯烃连接的共价有机框架借高效电荷分离与转移促进光催化产氢",
           "review_paper": False, "materials": mats4,
           "missed_zh": ("本轮把三个 COF（COF-alkene/COF-imide/COF-imine）从 CITED_ONLY 改判 SYNTHESIZED 并补齐溶剂、"
                         "催化剂、温度、时间与产率；单体只给 mmol、没有 mg 与摩尔比，amount 里的质量与 molar_ratio 留 null。"
                         "SI 还逐字给出 TPAL-polymer 与 BPDA-polymer 的制备（与 COF-alkene 同法：TPAL 或 BPDA 0.4 mmol + PDAN "
                         "0.4 mmol，mesitylene/1,4-dioxane 8 ml 1/5，6 M NaOH 1.6 ml，90 ℃/3 days），但论文明确称它们为 "
                         "'alkene-linked conjugated polymers' 而非 COF，故未立为 COF 条目。")})

# =====================================================================
# self-check (mirrors _b4_check.py, but adds si_text/si_excerpt to the haystack)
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
        print("   [%-11s] %-20s cov=%3.0f%% src=%-26s -> %s"
              % (st, mat["material_name_in_paper"], 100 * cov, where, verdict))

print()
print("quote sources per slice:")
for safe in SAFES:
    for a, key in SOURCES[safe]:
        print("   %-24s %-13s %s" % (safe, key, a))
print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)

# round-2 gain report: which condition fields are now populated
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    n = {"SYNTHESIZED": 0, "CITED_ONLY": 0, "NOT_IN_PAPER": 0}
    f = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0}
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
    print("%-24s total=%d %s fields=%s" % (safe, len(tr["materials"]), n, f))
