# -*- coding: utf-8 -*-
"""One-off helper (unique name, my 4 papers): build traces_SI/<safe>/extract.json.

evidence_quote strings are SLICED programmatically from the brief's paper_excerpt /
si_excerpt (or the complete local SI/main text when the brief window truncates them),
so they stay byte-for-byte verbatim; only whitespace runs are collapsed to single spaces.
A slice never crosses a '===== ... =====' block marker.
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
ORIG = {}
SOURCES = {}


def Q(safe, a, b):
    src = ORIG[safe]
    for key in PRIORITY:
        text = src.get(key) or ""
        if not text:
            continue
        try:
            q = cut(text, a, b)
            SOURCES.setdefault(safe, []).append((a[:48], key))
            return q
        except AssertionError:
            continue
    raise AssertionError("anchors found in no source for %s: %r" % (safe, a[:60]))


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


def solv(name, vol):
    return {"name": name, "volume_or_ratio": vol}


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


SAFES = ["10.1021_acsami.0c04957", "10.1021_acsami.0c15789",
         "10.1021_acsami.4c19321", "10.1021_acscatal.4c00278"]
BRIEFS = {}
for _s in SAFES:
    _b, _src = load(_s)
    BRIEFS[_s] = _b
    ORIG[_s] = _src

# =====================================================================
# 1) 10.1021/acsami.0c04957 - (Thio)urea-based COF as H-bond-donating catalyst
#    SI 2.5: COF-TpU (Tp + APU), COF-TpTU (Tp + APTU)
# =====================================================================
S1 = "10.1021_acsami.0c04957"
Q_TPU = Q(S1, "Synthesis of COF-TpU. 1,3-bis(4-aminophenyl)urea (APU, 726.8 mg, 3 mmol)", "Yield: 0.86 g, 83%.")
Q_TPTU = Q(S1, "Synthesis of COF-TpTU. Similar procedure to the synthesis of COF-TpU", "Yield: 0.76 g, 70%.")
SECT_TPU = "Supporting Information, 2. Synthesis — 2.5 Synthesis of COF-TpU and COF-TpTU (Synthesis of COF-TpU)"
SECT_TPTU = "Supporting Information, 2. Synthesis — 2.5 Synthesis of COF-TpU and COF-TpTU (Synthesis of COF-TpTU)"

C_TPU = cond(
    solvents=[solv("EtOH/o-Dichlorobenzene", "10 mL, v/v = 1/1"),
              solv("DMF", "washing, 20 mL x 3 times/day x 3 days"),
              solv("MeOH", "washing, 20 mL x 3 times/day x 3 days")],
    temperature=None,
    time=H(1, "h"),
    catalyst=None,
    method=("room-temperature polycondensation of a tri-aldehyde with a di-amine (Tp-type beta-ketoenamine COF): APU and Tp "
            "vortex mixed, 10 mL EtOH/o-dichlorobenzene (v/v 1/1) added, sonicated briefly, then left undisturbed for 1 h at "
            "room temperature (no heating step stated); yellow powder filtered, washed with DMF and MeOH "
            "(20 mL x 3 times/day x 3 days), dried under vacuum at 60 oC overnight; 0.86 g, 83%. Equimolar Tp:APU was "
            "required for good crystallinity"))
C_TPTU = copy.deepcopy(C_TPU)
C_TPTU["method"] = ("same room-temperature polycondensation as COF-TpU (SI: 'Similar procedure to the synthesis of "
                    "COF-TpU was used except that the amount of Tp is 2 mmol'), i.e. the thiourea di-amine APTU replaces "
                    "APU and Tp is used at 2 mmol instead of 3 mmol; 10 mL EtOH/o-dichlorobenzene (v/v 1/1), sonicated "
                    "briefly, left undisturbed 1 h at room temperature; washed with DMF and MeOH, dried under vacuum at "
                    "60 oC overnight; 0.76 g, 70%")
mats1 = []
mats1.append(M("COF-TpU", "SYNTHESIZED", SECT_TPU, Q_TPU,
               [mono("APU", "1,3-bis(4-aminophenyl)urea", "726.8 mg, 3 mmol"),
                mono("Tp", "1,3,5-triformylphloroglucinol", "630 mg, 3 mmol")],
               copy.deepcopy(C_TPU), conf="high",
               notes="SI 2.5 的 'Synthesis of COF-TpU' 制备段逐字给出两个单体（脲基二胺 APU 726.8 mg/3 mmol + 三醛 Tp "
                     "630 mg/3 mmol）、溶剂 EtOH/邻二氯苯 10 mL (v/v 1:1)、室温静置 1 h 与后处理、产率 83%，两条门槛都满足，"
                     "判 SYNTHESIZED。上一轮无 SI 时只能在正文结果段看到 COF-TpU 而判 CITED_ONLY，本轮由 SI 改判并补上 "
                     "solvents/time/method。全程没有加热反应步骤（'room temperature' 非数值，60 oC 只是干燥温度），故 "
                     "temperature 留 null；该段未用任何酸/碱催化剂，catalyst 留 null。单体只给 mg/mmol，未写比例数值 "
                     "（正文只说 equimolar），molar_ratio 留 null。"))
mats1.append(M("COF-TpTU", "SYNTHESIZED", SECT_TPTU, Q_TPTU,
               [mono("APTU", "1,3-bis(4-aminophenyl)thiourea", None),
                mono("Tp", "1,3,5-triformylphloroglucinol", "2 mmol")],
               C_TPTU, share=["COF-TpU"], conf="high",
               notes="SI 2.5 明写 'Similar procedure to the synthesis of COF-TpU was used except that the amount of Tp is "
                     "2 mmol'，属论文自己说的同法制备，故 share_recipe_with 记 COF-TpU，但因硫脲二胺 APTU 取代 APU、Tp 由 "
                     "3 mmol 改为 2 mmol，条件并不完全相同，所以单独成条、不合并。改判 SYNTHESIZED 并补上溶剂/时间/方法。"
                     "APTU 的投料量 SI 只写 'similar procedure'、没有复述具体数值，按'没写就留 null'规则 amount 留 null，"
                     "不推测。该段同样无加热步骤与催化剂，temperature/catalyst 留 null。"))
write(S1, {"doi": BRIEFS[S1]["doi"], "safe": S1,
           "paper_title_zh": "基于脲/硫脲的共价有机框架作为氢键给体催化剂",
           "review_paper": False, "materials": mats1,
           "missed_zh": (
               "本轮从 SI 2.5 补上 COF-TpU 与 COF-TpTU 的溶剂（EtOH/邻二氯苯 10 mL, 1:1）、时间（1 h）与方法，两个 COF 均由 "
               "CITED_ONLY 改判 SYNTHESIZED；两篇制备段都没有加热步骤、没有用催化剂，故 temperature 与 catalyst 仍为 null（这"
               "是论文本身没写，不是遗漏）。单体全名取自 SI 2.1-2.3 的小节标题。SI 2.1-2.4 还逐字给出三个单体/模型物 "
               "（Tp、APU、APTU）与 M1、M2 的制备（Tp：六亚甲基四胺/苯三酚/三氟乙酸 100 oC；APU：脲+对苯二胺回流 36 h；"
               "APTU：CS2+硫粉回流 6 h），它们是单体或分子模型而非 COF，未立为材料条目。COF-TpTU 的 APTU 投料量论文未复述，"
               "留 null。")})

# =====================================================================
# 2) 10.1021/acsami.0c15789 - polyimide COF powder + film (resistive memory)
# =====================================================================
S2 = "10.1021_acsami.0c15789"
Q_POWDER = Q(S2, "The PI-NT-COF powder was synthesized via a solvothermal method. Typically,",
             "and then was washed by THF and dried under vacuum.")
Q_FILM = Q(S2, "The interfacial growth of PI-NT-COF films on the ITO surface was carried out via a",
           "was sealed in a stainless-steel container and heated to 200 oC for a certain time.")
TAPA_FULL = "4,4',4''-triaminotriphenylamine"
NTCDA_FULL = "naphthalene-1,4,5,8-tetracarboxylic dianhydride"
mats2 = []
mats2.append(M("PI-NT COF powder", "SYNTHESIZED",
               "Supporting Information, S1. Synthesis and characterization of PI-NT COF powder "
               "(the paragraph is in the complete SI file; the brief's si_excerpt window starts after it)",
               Q_POWDER,
               [mono("TAPA", TAPA_FULL, "58 mg, 0.2 mmol"), mono("NTCDA", NTCDA_FULL, "80.4 mg, 0.3 mmol")],
               cond(solvents=[solv("mesitylene", "1.5 mL"), solv("NMP", "1.5 mL, NMP/mesitylene = 1:1")],
                    temperature=T(200),
                    time=H(3, "days"),
                    catalyst={"name": "isoquinoline", "amount": "0.2 mL"},
                    method=("solvothermal imide polycondensation (dianhydride + triamine) in a PTFE autoclave "
                            "(25 mL total capacity) sealed in a stainless-steel container: monomers + mesitylene/NMP (1:1) "
                            "+ isoquinoline charged, ultrasonically treated 15 min, deaerated with N2 15 min, heated at "
                            "200 oC for 3 days; brown precipitate collected by centrifugation after cooling, washed by THF, "
                            "dried under vacuum")),
               si_only=True, conf="high",
               notes="粉末的制备段在 SI S1（brief 的 si_excerpt 窗口截在 S3 之后，故按规则 si_only=true；完整 SI 文件里逐字可查），"
                     "正文 4.1-4.2 与结果段只定性提到 'NMP/mesitylene (1:1 v/v) ... isoquinoline as the catalyst at 200 oC'。"
                     "改判 SYNTHESIZED 并从 SI 补齐 solvents（mesitylene 1.5 mL + NMP 1.5 mL）、time（3 days）、"
                     "catalyst（isoquinoline 0.2 mL）与单体投料（TAPA 58 mg/0.2 mmol、NTCDA 80.4 mg/0.3 mmol）。"
                     "温度 200 oC 上一轮正文已有。论文给 mg/mmol 但没写摩尔比，molar_ratio 留 null。"))
mats2.append(M("PI-NT-COF film", "SYNTHESIZED",
               "Main text, Experimental Methods 4.2 Synthesis of PI-NT-COF films on ITO substrate", Q_FILM,
               [mono("TAPA", TAPA_FULL, "4 mM, 6 mL in NMP/mesitylene v/v = 1:1"),
                mono("NTCDA", NTCDA_FULL, "6 mM, 6 mL in NMP/mesitylene v/v = 1:1")],
               cond(solvents=[solv("NMP/mesitylene", "v/v = 1:1, 6 mL of each monomer solution")],
                    temperature=T(200),
                    time=None,
                    catalyst={"name": "isoquinoline", "amount": "0.6 mL"},
                    method=("interfacial/surface solvothermal growth of the polyimide COF film on an ITO-coated glass "
                            "substrate (a different form and setup from the bulk powder): TAPA and NTCDA solutions plus "
                            "isoquinoline charged in a liner PTFE autoclave (38 mL), ultrasonicated 5 min, deaerated with "
                            "N2 15 min; cleaned ITO slices mounted conductive-side-down in a homemade Pi-shaped PTFE "
                            "holder and submerged in the precursor solution; autoclave sealed in a stainless-steel container "
                            "and heated to 200 oC 'for a certain time'; films rinsed with NMP, activated in THF overnight, "
                            "dried under vacuum")),
               si_only=False, conf="high",
               notes="成膜与成粉是两个不同形态、不同装置（ITO 基片 + Pi 形 PTFE 支架 vs 直接 autoclave 沉淀）、不同浓度"
                     "（膜用 mM 浓度、粉用 mg/mmol）的独立制备，按规则分别成条、不合并、不互抄条件。正文实验段 4.2 逐字给出"
                     "单体、溶剂、催化剂（isoquinoline 0.6 mL）与 200 oC，判 SYNTHESIZED；本轮新补的是 catalyst 与溶剂表述。"
                     "4.2 只写 'heated to 200 oC for a certain time'、没给该典型制备的固定时长（图注里 1d/2d/3d 是优化变量），"
                     "故 time 留 null。单体只给浓度（4 mM / 6 mM）没给物质的量或质量，amount 照抄浓度、molar_ratio 留 null。"))
write(S2, {"doi": BRIEFS[S2]["doi"], "safe": S2,
           "paper_title_zh": "二维聚酰亚胺共价有机框架薄膜的阻变存储性能",
           "review_paper": False, "materials": mats2,
           "missed_zh": (
               "本轮把粉末（SI S1）与薄膜（正文 4.2）两条制备分开补齐：粉末补 solvents/time/catalyst 与单体 mg/mmol 投料，"
               "薄膜补 catalyst（isoquinoline 0.6 mL）与溶剂比例；薄膜典型时长论文未给、单体无物质的量，均留 null。"
               "SI 结果部分还提到对照的 'PI-NT amorphous films'（Figure S14/S15：在 DMF 中 180 oC 制备），论文称其为无定形"
               "对照膜、不是结晶 COF，且只有一句条件，故未立为 COF 条目。正文 4.1 写的 'TAPA (4 mM, 97%)' 把浓度与纯度混排，"
               "属论文笔误，照抄未改。")})

# =====================================================================
# 3) 10.1021/acsami.4c19321 - COF-QA-4 membrane for EC gas sensor
# =====================================================================
S3 = "10.1021_acsami.4c19321"
Q_QA4 = Q(S3, "The COF-QA-4 membrane was prepared by phase-transfer polymerization in an organic-aqueous two-",
          "onto the top of the aqueous phase for a 7-day reaction at room temperature.")
mats3 = []
mats3.append(M("COF-QA-4 membrane", "SYNTHESIZED",
               "Supporting Information, 5. Synthesis procedure — 5.2 Synthesis of the COF-QA-4 membrane", Q_QA4,
               [mono("QA-4 functionalized group", "2-hydroxy-5-(trimethylammonio-butoxy)-terephthalohydrazide (P3)",
                     "0.10 mmol"),
                mono("TFB", "1,3,5-triformylbenzene", "0.07 mmol, 10.8 mg")],
               cond(solvents=[solv("water", "19 mL (aqueous phase)"), solv("mesitylene", "20 mL (organic phase)")],
                    temperature=None,
                    time=H(7, "days"),
                    catalyst={"name": "acetic acid", "amount": "1 mL"},
                    method=("phase-transfer (interfacial) polymerization in an organic-aqueous two-phase system at room "
                            "temperature: the QA-4 hydrazide monomer dissolved in 19 mL water + 1 mL acetic acid (catalyst) "
                            "as the aqueous phase, TFB dissolved in 20 mL mesitylene as the organic phase, organic phase "
                            "layered on top of the aqueous phase and reacted for 7 days at room temperature; the COF-QA-4 "
                            "colloidal suspension forms in the aqueous phase, then collected and dried at 60 °C for 24 h "
                            "and washed with water, DMF, ethanol and acetone to give the COF-QA-4 membrane")),
               si_only=False, conf="high",
               notes="SI 5.2 'Synthesis of the COF-QA-4 membrane' 逐字给出两个单体（季铵功能化二酰肼 QA-4 0.10 mmol + 三醛 "
                     "TFB 0.07 mmol/10.8 mg）、水/均三甲苯两相、催化剂醋酸 1 mL 与 7 天反应时间，满足两条门槛，判 "
                     "SYNTHESIZED；上一轮无 SI 时正文只说 'phase-transfer polymerization, using a Schiff-base reaction "
                     "between TFB and QA-4'，只能判 CITED_ONLY。本轮从 SI 新补 solvents、time、catalyst 与单体用量。"
                     "反应本身写 'at room temperature'（60 °C 只是后处理干燥温度），非数值温度故 temperature 留 null。"
                     "单体给 mmol、没写比例数值，molar_ratio 留 null。"))
write(S3, {"doi": BRIEFS[S3]["doi"], "safe": S3,
           "paper_title_zh": "计算筛选指导用于锂电池电解液泄漏早期检测的共价有机框架气体传感器",
           "review_paper": False, "materials": mats3,
           "missed_zh": (
               "本篇真正合成的 COF 只有 COF-QA-4 一种；COF-QA-2、COF-QA-6、COF-QA-EO 以及 TFB-COF、JUC-505-COOH 等只出现在 "
               "GCMC/DFT 计算筛选表与吸附能对比中（SI 2-4 节），论文没有任何这些材料的制备段，属计算模型或文献对比对象，"
               "故未立为 SYNTHESIZED 条目。SI 5.1 逐字给出 QA-4 功能化基团（P1/P2/P3 三步）的合成，它是单体的制备而非 COF，"
               "未立条目。气体传感平台（光刻叉指电极、旋涂成膜）属器件制作而非 COF 合成，未提取。")})

# =====================================================================
# 4) 10.1021/acscatal.4c00278 - isomeric TB-COF / TA-COF for H2O2
# =====================================================================
S4 = "10.1021_acscatal.4c00278"
Q_TB = Q(S4, "Synthesis of TB-COF. TTB (0.04 mmol, 15.75 mg)", "A dark red powder was obtained with a yield of 70.5%.")
Q_TA = Q(S4, "Synthesis of TA-COF. TTA (0.05 mmol, 17.72 mg)", "After being heated at 120 °C for 5 days")
mats4 = []
mats4.append(M("TB-COF", "SYNTHESIZED",
               "Supporting Information, Experimental Details — Synthesis of TB-COF", Q_TB,
               [mono("TTB", "1,3,5-tris(4-formyl-phenyl) triazine", "0.04 mmol, 15.75 mg"),
                mono("DHB", "3,3'-dihydroxybenzidine", "0.06 mmol, 12.97 mg")],
               cond(solvents=[solv("dioxane", "0.25 mL"), solv("mesitylene", "0.75 mL")],
                    temperature=T(120),
                    time=H(5, "days"),
                    catalyst={"name": "HAc (6 M)", "amount": "0.1 mL"},
                    method=("solvothermal imine (Schiff-base) condensation in a 10 mL ampoule tube: TTB + DHB with dioxane "
                            "and mesitylene, sonicated, 6 M HAc added, tube sealed off after three freeze-pump-thaw cycles, "
                            "heated at 120 °C for 5 days; dark red precipitate collected by centrifugation, washed with "
                            "tetrahydrofuran and acetone, dried under vacuum at 60 °C for 24 h; dark red powder, 70.5% yield")),
               conf="high",
               notes="SI 'Experimental Details' 有逐字的 'Synthesis of TB-COF' 制备段：三醛 TTB 0.04 mmol/15.75 mg + 二胺 "
                     "DHB 0.06 mmol/12.97 mg、二氧六环 0.25 mL/均三甲苯 0.75 mL、6 M HAc 0.1 mL、三次冻抽-泵-融封管、"
                     "120 °C/5 days、产率 70.5%，两条门槛都满足，判 SYNTHESIZED（上一轮无 SI 只能凭正文结果段判 "
                     "CITED_ONLY）。本轮从 SI 新补 solvents/time/catalyst 与单体用量；120 °C 正文亦未给具体值。"
                     "单体给 mg/mmol 未写摩尔比，molar_ratio 留 null。单体全名取自 SI 'Materials' 段。"))
mats4.append(M("TA-COF", "SYNTHESIZED",
               "Supporting Information, Experimental Details — Synthesis of TA-COF", Q_TA,
               [mono("TTA", "2,4,6-tris(4-aminophenyl)-1,3,5-triazine", "0.05 mmol, 17.72 mg"),
                mono("DHA", "4,4'-biphenyldicarboxaldehyde", "0.075 mmol, 18.17 mg")],
               cond(solvents=[solv("o-DCB (o-dichlorobenzene)", "1 mL")],
                    temperature=T(120),
                    time=H(5, "days"),
                    catalyst={"name": "HAc (6 M)", "amount": "0.2 mL"},
                    method=("solvothermal imine (Schiff-base) condensation in a 10 mL ampoule tube (the linkage-orientation "
                            "isomer of TB-COF, made from the reversed aldehyde/amine pair): TTA + DHA in o-DCB, sonicated, "
                            "6 M HAc added, tube sealed off after three freeze-pump-thaw cycles, heated at 120 °C for "
                            "5 days; orange precipitate washed with tetrahydrofuran and ethanol, dried under vacuum at "
                            "60 °C for 24 h; orange powder, 80.5% yield")),
               conf="high",
               notes="同篇 SI 有独立的 'Synthesis of TA-COF' 制备段：TTA 0.05 mmol/17.72 mg + DHA 0.075 mmol/18.17 mg、"
                     "o-DCB 1 mL、6 M HAc 0.2 mL、120 °C/5 days、产率 80.5%，判 SYNTHESIZED。TA-COF 与 TB-COF 是一对连接取向"
                     "相反的同分异构体，但单体（胺/醛对调）、溶剂（o-DCB vs 二氧六环+均三甲苯）与催化剂用量都不同，"
                     "属不同条件，故两条独立、share_recipe_with 不互填。正文只写 'a pair of isomeric COFs ... was fabricated'，"
                     "本轮 solvents/catalyst/time 全部来自 SI。注：该制备段跨 SI 分页，引文切到 '... 120 °C for 5 days' "
                     "为止以避开页脚的下载水印行，洗涤/干燥/产率仍在 method 里按原文描述。"))
write(S4, {"doi": BRIEFS[S4]["doi"], "safe": S4,
           "paper_title_zh": "通过连接取向调控共价有机框架的过氧化氢光合活性",
           "review_paper": False, "materials": mats4,
           "missed_zh": (
               "本篇合成的 COF 只有 TB-COF 与 TA-COF 两种（一对连接取向异构体），本轮已从 SI Experimental Details 补齐两者的"
               "单体投料、溶剂、催化剂用量、温度与时间。DPBF（•O2− 捕获剂）、TEMP、DMPO、TiO2/浓硫酸制硫酸钛显色液、"
               "以及 H2O2 光合测试（COF 1 mg + 水 8 mL、白光 LED 400-700 nm）都属于探针合成与性能测试，不是 COF 制备，未立条目。"
               "两个 COF 都没有给单体摩尔比（只有 mg/mmol），molar_ratio 留 null。")})

# =====================================================================
# self-check: 24-char chunk coverage against paper_excerpt + si_excerpt + si_text + main_text
# =====================================================================
print()
print("=" * 78)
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
        print("   [%-11s] %-24s cov=%3.0f%% src=%-26s -> %s"
              % (st, mat["material_name_in_paper"], 100 * cov, where, verdict))

print()
print("quote sources per slice:")
for safe in SAFES:
    for a, key in SOURCES[safe]:
        print("   %-26s %-14s %s" % (safe, key, a))
print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)

print()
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
            if c.get(k) not in (None, [], {}, ""):
                f[k] += 1
    print("%-26s total=%d %s fields=%s" % (safe, len(tr["materials"]), n, f))
