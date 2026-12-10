# -*- coding: utf-8 -*-
"""Build traces_B/<safe>/extract.json for the 4 papers assigned to this B-queue agent.

evidence_quote strings are SLICED programmatically from the brief / local full text so
they are byte-for-byte verbatim (only whitespace runs collapsed to single spaces).
"""
import copy
import json
import os
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def norm(s):
    import re
    return re.sub(r"\s+", " ", s or " ").strip()


def brief_norm(safe):
    p = os.path.join(WORK, "briefs", safe + ".json")
    return norm(json.load(open(p, encoding="utf-8"))["paper_excerpt"])


def full_norm(safe):
    p = os.path.join(WORK, "text", safe + ".txt")
    return norm(open(p, encoding="utf-8", errors="ignore").read())


def cut(src, a, b):
    """Verbatim slice from `a` through the end of `b`.

    A paragraph duplicated by the brief's segmentation must never be sliced across a
    '===== ... =====' marker, so the first occurrence that stays inside one block wins.
    """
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


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


def write(safe, obj):
    d = os.path.join(WORK, "traces_B", safe)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(obj["materials"]), "materials")


# =====================================================================
# 1) 10.1002/smll.202003970  - single- vs dual-pore bipyridine COFs
# =====================================================================
E1 = brief_norm("10.1002_smll.202003970")
Q_MAIN = cut(E1, "Synthesis of [(BPyDC)]25%-ETTA COFs:", "before subjected to any characterization.")
Q_SIM = cut(E1, "Similar procedure was used to prepare", "100% (32.14 mg)).")
Q_PD = cut(E1, "Synthesis of Pd(II)", "dried under vacuum for 12 h.")
Q_CIT = cut(E1, "PyTTA,[91] ETTA,[92]", "as per the reported procedures.")
Q_PDPY = cut(E1, "Similar procedure was performed", "amount of Pd(OAc)2 in dichloromethane.")

ETTA_FULL = "4,4′,4″,4‴-(ethene-1,1,2,2-tetrayl)tetraaniline"
BPy_FULL = "2,2′-bipyridyl-5,5′-dialdehyde"
BPH_FULL = "4,4′-biphenyldialdehyde"
SECT1 = "4. Experimental Section (brief '===== experimental =====' block)"
BASE = {"solvents": [{"name": "1,4-dioxane", "volume_or_ratio": "1 mL"}],
        "temperature": {"value": 120, "unit": "°C"},
        "time": {"value": 3, "unit": "d"},
        "catalyst": {"name": "6 m acetic acid", "amount": "0.1 mL"},
        "method": ("solvothermal imine condensation in a Pyrex tube (o.d. x i.d. = 9.5 mm x 7.5 mm), "
                   "flash frozen at 77 K (liquid N2 bath) for 5 min, evacuated and flame sealed, "
                   "heated at 120 °C without disturbance for 3 d; washed with dry THF and dry acetone")}

mats = []
mats.append(M("[(BPyDC)]25%-ETTA COFs", "SYNTHESIZED", SECT1, Q_MAIN,
              [mono("ETTA", ETTA_FULL, "0.0764 mmol, 30 mg"),
               mono("2,2′-BPyDCA", BPy_FULL, "X = 25% (8.11 mg)"),
               mono("4,4′-BPhDCA", BPH_FULL, "X = 75% (24.11 mg)")],
              copy.deepcopy(BASE), conf="high",
              notes="实验段小标题 'Synthesis of [(BPyDC)]25%-ETTA COFs' 逐字给出三组分单体、1,4-dioxane/6 m 醋酸、"
                    "120 °C/3 d 与冻封操作，两条门槛都满足，判 SYNTHESIZED。X% 指两种二醛中二联吡啶二醛的摩尔百分数，"
                    "论文没有给出 ETTA:二醛的总摩尔比，molar_ratio 留 null。"))
PERX = {"0%": ("0 mg", "0 mg (as printed in the paper)"),
        "50%": ("16.22 mg", "16.07 mg"),
        "75%": ("24.33 mg", None),
        "100%": ("32.44 mg", "32.14 mg")}
EXTRA = {"0%": " 注意论文把 4,4′-BPhDCA 的 x=0% 档也印成 \"0 mg\"（与 25% 档里 BPyDCA 25%/BPhDCA 75% 互补的写法自相矛盾），"
                "此处按照抄原文印刷值处理，不做修正、不猜真实投料量。",
        "75%": " 论文给出的 4,4′-BPhDCA 用量列表只有 0%/25%/50%/100% 四档，缺 75% 档，因此该单体 amount 留 null。",
        "100%": " 论文把 4,4′-BPhDCA 的 100% 档也印成 32.14 mg（按 X% 定义此时应为 0 mg），按照抄原文值，不猜。"}
for x in ["0%", "50%", "75%", "100%"]:
    a_bpy, a_bph = PERX[x]
    c = copy.deepcopy(BASE)
    mats.append(M("[(BPyDC)]%s-ETTA COFs" % x, "SYNTHESIZED", SECT1, Q_SIM,
                  [mono("ETTA", ETTA_FULL,
                        "0.0764 mmol, 30 mg (inherited from the 25% recipe via 'Similar procedure ... except the amount of ...')"),
                   mono("2,2′-BPyDCA", BPy_FULL, a_bpy),
                   mono("4,4′-BPhDCA", BPH_FULL, a_bph)],
                  c, share=["[(BPyDC)]25%-ETTA COFs"], conf="high",
                  notes="实验段逐字 'Similar procedure was used to prepare [(BPyDC)]x%-ETTA COFs (x = 0%, 50%, 75%, 100%) "
                        "except the amount of 2,2′-BPyDCA ... and 4,4′-BPhDCA ...'：单体、溶剂、催化剂、温度、时间与 25% 档相同，"
                        "只有二醛投料量按 x% 改写，故判 SYNTHESIZED 并把 x% 档的实测用量写进 monomers。" + EXTRA.get(x, "")))
C_PD = {"solvents": [{"name": "dichloromethane", "volume_or_ratio": "5 mL"}],
        "temperature": None,
        "time": {"value": "overnight", "unit": None},
        "catalyst": None,
        "method": ("post-synthetic Pd(II) immobilisation: as-made (BPyDC)x%-ETTA COF (0.04 mmol) suspended in a "
                   "solution of Pd(OAc)2 in CH2Cl2 (5 mL), stirred overnight at ambient temperature, filtered, "
                   "washed with excess CH2Cl2, dried under vacuum for 12 h")}
mats.append(M("Pd(II) @ (BPyDC)x%-ETTA COFs", "SYNTHESIZED", SECT1, Q_PD,
              [mono("(BPyDC)]x%-ETTA COFs", None, "0.04 mmol"),
               mono("Pd(OAc)2", "palladium acetate", None)],
              C_PD, conf="high",
              notes="金属化是独立一步（按规则不与母体 COF 合并）；实验段 'Synthesis of Pd(II) @ (BPyDC)x%-ETTA COFs' "
                    "给出 COF 用量 0.04 mmol、CH2Cl2 5 mL、室温搅拌过夜。Pd(OAc)2 用量论文没写，amount 留 null；"
                    "'ambient temperature' 非数值，temperature 置 null 并把原文措辞写进 method。"))
mats.append(M("Py-2,2′-BPyPh COF", "CITED_ONLY", SECT1, Q_CIT,
              [mono("PyTTA", "4,4′,4″,4‴-(pyrene-1,3,6,8-tetrayl)tetraaniline"),
               mono("2,2′-BPyDCA", BPy_FULL)],
              {"solvents": None, "temperature": None, "time": None,
               "catalyst": {"name": "acetic acid", "amount": None},
               "method": "imine condensation of PyTTA with 2,2′-BPyDCA in the presence of acetic acid (as described in ref. 95)"},
              si_only=False, conf="high",
              notes="实验段明写 'Py-2,2′-BPyPh COF[95] were synthesized as per the reported procedures'；正文结果段虽点名 "
                    "PyTTA + 2,2′-BPyDCA/醋酸，但本篇没有自己的操作描述，按门槛判 CITED_ONLY（单体名取自结果段的逐字句，"
                    "见正文 'Py-2,2′-BPyPh COF is synthesized by condensation of ...'，无用量/温度/时间）。"))
mats.append(M("Pd(II) @ Py-2,2′-BPyPh COF", "CITED_ONLY", SECT1, Q_PDPY,
              [mono("Py-2,2′-BPyPh COF", None), mono("Pd(OAc)2", "palladium acetate")],
              {"solvents": [{"name": "dichloromethane", "volume_or_ratio": None}],
               "temperature": None, "time": None, "catalyst": None,
               "method": "post-synthetic Pd(II) immobilisation, same procedure as Pd(II) @ (BPyDC)x%-ETTA COFs except the amount of Pd(OAc)2"},
              si_only=False, conf="medium",
              notes="母体骨架按文献[95]制备，本篇只重复了 Pd 负载步骤且 Pd(OAc)2 用量'except the amount'未给，"
                    "COF 本体的合成证据不在本篇，判 CITED_ONLY。"))
write("10.1002_smll.202003970",
      {"doi": "10.1002/smll.202003970", "safe": "10.1002_smll.202003970",
       "paper_title_zh": "单孔与双孔联吡啶基共价有机框架：选择性C-H官能化多相催化活性的认识",
       "review_paper": False, "materials": mats,
       "missed_zh": "五档双孔 COF 只有 25% 档写出 ETTA 投料量，其余档位由 'Similar procedure ... except the amount of ...' 继承；"
                    "论文未给 ETTA 与二醛的摩尔比、各档产率，也未给 Pd(OAc)2 的投料量（Pd 负载系列 9.3 wt% 等含量在结果段）。"
                    "Py-2,2′-BPyPh COF 及其 Pd 负载体的完整制备在文献[95]与本文 SI 中，brief 的 has_si=false、本地无 SI 文本，只能判 CITED_ONLY。"
                    "论文印刷的 BPhDCA 用量列表与 X%（bipyridine 含量）定义在 x=0%/100% 两档自相矛盾，按照抄原则保留原值并在 notes_zh 标注。"})

# =====================================================================
# 2) 10.1002/adma.73490  - spatial confinement of photogenerated electrons
#    No synthesis procedure in the main text: all experimental detail is in
#    the (locally unavailable) SI file adma73490-sup-0001-SuppMat.docx.
# =====================================================================
F2 = full_norm("10.1002_adma.73490")
Q2 = cut(F2, "As shown in Figure 1a, five thiophene-based imine COFs",
         "BT-CO-COF, BT-SO-COF, respectively.")
ALD = "benzo[1,2-b:3,4-b':5,6-b'']trithiophene-2,5,8-tricarbaldehyde"
DIAM = {"BT-Ben-COF": ("1,4-diaminobenzene", None),
        "BT-Bph-COF": ("1,1'-biphenyl-4,4'-diamine", None),
        "BT-Bpy-COF": ("2,2'-bipyridine-5,5'-diamine", None),
        "BT-CO-COF": ("2,7-diamino-9-fluorenone", None),
        "BT-SO-COF": ("3,7-diaminodibenzo[b,d]thiophene 5,5-dioxide", None)}
mats2 = []
for nm in ["BT-Bpy-COF", "BT-Ben-COF", "BT-Bph-COF", "BT-CO-COF", "BT-SO-COF"]:
    diam = DIAM[nm][0]
    mats2.append(M(nm, "CITED_ONLY",
                   "2.1 Structural Characterization (Results and Discussion, main text) — not an experimental/methods paragraph",
                   Q2,
                   [mono("BTT", ALD), mono(diam, diam)],
                   {"solvents": None, "temperature": None, "time": None,
                    "catalyst": {"name": "acid (Schiff-based acid-catalysed condensation)", "amount": None},
                    "method": "Schiff-based acid-catalysed condensation under solvothermal condition (details in SI)"},
                   si_only=True, conf="high",
                   notes="证据取自本地全文正文，非 brief 节选（brief 的 experimental 块只有结果讨论的片段，这句概述句也不在其内）。"
                         "%s 只在结果讨论 §2.1 的方法概述句里被点名（'five thiophene-based imine COFs are synthesized via "
                         "Schiff-based acid-catalyzed condensation reaction of ... under solvothermal condition'），"
                         "全文正文没有 Experimental/General Procedure 制备段：通篇检索不到任何投料量、溶剂名、温度或时间；"
                         "文末 'Supporting Information ... SupportingFile: adma73490-sup-0001-SuppMat.docx' 说明实验细节在 SI，"
                         "而 brief 的 has_si=false，本地没有 SI 文本，因此按门槛判 CITED_ONLY 且 si_only=true。" % nm))
write("10.1002_adma.73490",
      {"doi": "10.1002/adma.73490", "safe": "10.1002_adma.73490",
       "paper_title_zh": "将光生电子空间限域在共价有机框架催化位点上以实现高效光催化生产过氧化氢",
       "review_paper": False, "materials": mats2,
       "missed_zh": "本地正文（含 brief 全文）没有任何制备操作描述：无单体投料量、无溶剂、无温度/时间，"
                    "五个 BT-COF（BT-Bpy/Ben/Bph/CO/SO）全部只能判 CITED_ONLY，细节在 SI 文档 adma73490-sup-0001-SuppMat.docx（本地缺失）。"
                    "结果段还提到 'the corresponding amorphous polymers were also synthesized'，但这些对照无定形聚合物没有命名也没有步骤，未提取。"})

# =====================================================================
# 3) 10.1039/c2ce26371h  - star-shaped 2D COFs (HPCT + 3 C2 diboronic acids)
#    The brief truncated the synthesis paragraph -> quote from local full text.
# =====================================================================
F3 = full_norm("10.1039_c2ce26371h")
Q3 = cut(F3, "1,4-benzene diboronic acid (BDBA)", "88% isolation yields, respectively (ESI3).")
HPCT = "9,10-hydroxyphenanthrene cyclotrimer"
C3 = {"solvents": [{"name": "dioxane–mesitylene", "volume_or_ratio": "2 mL, 1 : 1 by vol."}],
      "temperature": {"value": 120, "unit": "°C"},
      "time": {"value": 7, "unit": "days"},
      "catalyst": None,
      "method": ("solvothermal boronate-ester polycondensation: HPTC + C2-symmetric diboronic acid in a 10 mL Pyrex tube, "
                 "degassed via three freeze–pump–thaw cycles, sealed, heated at 120 °C for 7 days; precipitate collected "
                 "by centrifugation, washed with anhydrous acetone, dried under vacuum at 120 °C")}
STARS = [("Star-COF-1", "BDBA", "1,4-benzene diboronic acid", "84%"),
         ("Star-COF-2", "PDBA", "pyrene-2,7-diboronic acid", "92%"),
         ("Star-COF-3", "BPDA", "biphenyldiboronic acid", "88%")]
mats3 = []
for nm, abbr, full, yld in STARS:
    others = [s[0] for s in STARS if s[0] != nm]
    mats3.append(M(nm, "SYNTHESIZED",
                   "Main-text synthesis paragraph ('A typical protocol is shown as follows ...'), local full text body "
                   "(the same paragraph is truncated away in the brief, so it is not inside the title/abstract block)",
                   Q3,
                   [mono("HPCT", HPCT), mono(abbr, full)],
                   copy.deepcopy(C3), share=others, conf="medium",
                   notes="证据取自本地全文正文，非 brief 节选（brief 的 title/abstract 块正好在 'pyrene-2,7-dibo' 处被切断，"
                         "制备段整体缺失）。该段逐字给出单体（HPCT 与 BDBA/PDBA/BPDA 三种 C2 单体对应 Star-COF-1/2/3）、"
                         "溶剂 dioxane–mesitylene (2 mL, 1:1)、120 °C/7 days、三次冻抽-泵-融与封管操作，以及 "
                         "%s 的分离产率 %s，因此判 SYNTHESIZED；论文没给任何 mg/mmol 投料量与摩尔比，amount/molar_ratio 留 null；"
                         "引文起点在全文正文 13.5%% 处（>12%%），不在题名/摘要块。" % (nm, yld)))
write("10.1039_c2ce26371h",
      {"doi": "10.1039/c2ce26371h", "safe": "10.1039_c2ce26371h",
       "paper_title_zh": "星形二维共价有机框架（菲三聚体C3节点与三种C2二硼酸缩合）",
       "review_paper": False, "materials": mats3,
       "missed_zh": "论文只给了 'typical protocol'，HPCT 与三种二硼酸的投料量、摩尔比、浓度均未在主文列出（在 ESI 里，本地缺失）；"
                    "C3 单体 HPCT 自身的合成步骤也在 ESI，未在 brief/本地正文给出。三个 Star-COF 共用同一段通用操作，"
                    "彼此以 share_recipe_with 关联。"})

# =====================================================================
# 4) 10.1016/j.apcatb.2023.122691 - substoichiometric Bpy-TAPT COFs
# =====================================================================
E4 = brief_norm("10.1016_j.apcatb.2023.122691")
Q4 = cut(E4, "A Pyrex tube of 20", "Yield: 75 %.")
Q4CN = cut(E4, "2.2. Synthesis of Bpy-TAPT-CN", "Yield: 87 %.")
SECT4 = "2. Experimental — 2.1 Synthesis of Bpy-TAPT and Bpy-TAPB (main text, not the abstract)"
C4 = {"solvents": [{"name": "1-Butanol", "volume_or_ratio": "0.2 mL"},
                   {"name": "1, 2-Dichlorobenzene", "volume_or_ratio": "1.8 mL"}],
      "temperature": {"value": 120, "unit": "°C"},
      "time": {"value": 72, "unit": "h"},
      "catalyst": {"name": "aqueous acetic acid (6 M)", "amount": "0.2 mL"},
      "method": ("solvothermal imine condensation in a 20 x 60 mm Pyrex tube, sonication 10 min before/after adding "
                 "6 M aq. AcOH, flash frozen at 77 K (liquid N2 bath), evacuated to 50 mTorr and flame sealed, "
                 "120 °C for 72 h; centrifuged, washed with DMF, Soxhlet extracted with THF (24 h), "
                 "evacuated at 120 °C overnight; yield 75 %")}
mats4 = []
mats4.append(M("Bpy-TAPT", "SYNTHESIZED", SECT4, Q4,
               [mono("Bpy", None, "16.8 mg, 0.04 mmol"), mono("TAPT", None, "21.24 mg, 0.06 mmol for Bpy-TAPT")],
               copy.deepcopy(C4), share=["Bpy-TAPB"], conf="high",
               notes="§2.1 'Synthesis of Bpy-TAPT and Bpy-TAPB' 给出四醛 Bpy 与三醛 TAPT 的投料量、混合溶剂、6 M 醋酸催化剂、"
                     "120 °C/72 h 与纯化步骤，满足两条门槛。Bpy/TAPT/TAPB 的化学全名只在 Supporting Information（'A complete "
                     "description of chemicals, materials, and instrumentations is available in the Supporting Information'），"
                     "本文与本地正文都没有展开，故 full_name 留 null，不猜。"))
mats4.append(M("Bpy-TAPB", "SYNTHESIZED", SECT4, Q4,
               [mono("Bpy", None, "16.8 mg, 0.04 mmol"), mono("TAPB", None, "21.06 mg, 0.06 mmol for Bpy-TAPB")],
               copy.deepcopy(C4), share=["Bpy-TAPT"], conf="high",
               notes="同一段（§2.1）里 TAPB 与 TAPT 平行给出：'TAPT (21.24 mg, 0.06 mmol for Bpy-TAPT) or TAPB (21.06 mg, "
                     "0.06 mmol for Bpy-TAPB)'，其余条件完全相同，故与 Bpy-TAPT 互为同法制备；产物元素分析 C100N10O2H62 也在该段。"))
mats4.append(M("Bpy-TAPT-CN", "SYNTHESIZED",
               "2. Experimental — 2.2 Synthesis of Bpy-TAPT-CN (main text, not the abstract)", Q4CN,
               [mono("Bpy-TAPT", None, "30 mg"), mono("malononitrile", None, "30 mg"),
                mono("triethylamine", None, "20 mg")],
               {"solvents": [{"name": "DMF", "volume_or_ratio": "15 mL"}],
                "temperature": {"value": 70, "unit": "°C"},
                "time": {"value": 24, "unit": "h"},
                "catalyst": {"name": "triethylamine", "amount": "20 mg"},
                "method": ("postsynthetic Knoevenagel condensation on the as-prepared Bpy-TAPT: disperse in DMF with "
                           "malononitrile and triethylamine (sonication 10 min), stir 24 h at 70 °C, filter, wash with DMF, "
                           "evacuate at 120 °C overnight; yield 87 %")},
               si_only=False, conf="high",
               notes="§2.2 是独立的后修饰步骤（消耗未缩合醛基），按规则不与母体 Bpy-TAPT 合并；给出 Bpy-TAPT 30 mg、"
                     "间苯三腈 30 mg、三乙胺 20 mg、DMF 15 mL、70 °C/24 h，满足门槛，判 SYNTHESIZED。"))
write("10.1016_j.apcatb.2023.122691",
      {"doi": "10.1016/j.apcatb.2023.122691", "safe": "10.1016_j.apcatb.2023.122691",
       "paper_title_zh": "含未缩合醛基的亚化学计量共价有机框架用于纯水中高效光合成过氧化氢",
       "review_paper": False, "materials": mats4,
       "missed_zh": "单体 Bpy、TAPT、TAPB 的化学全名与试剂规格只在 Supporting Information（本地无 SI），full_name 全部留 null；"
                    "论文给出 mg 与 mmol 但没有显式摩尔比，molar_ratio 留 null；除 Bpy-TAPT、Bpy-TAPB、Bpy-TAPT-CN 外没有其它命名 COF"
                    "（正文只称 'three COFs'），§2.3 是光催化测试而非 COF 制备。"})
