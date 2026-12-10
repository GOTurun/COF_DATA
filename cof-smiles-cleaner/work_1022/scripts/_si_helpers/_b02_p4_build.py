# -*- coding: utf-8 -*-
"""Build traces_SI/10.1002_anie.201607812/extract.json (SI round, batch 02, paper 4/4).

evidence_quote strings are SLICED from the brief's si_excerpt / the local full SI text /
the local main text so they stay byte-for-byte verbatim; only whitespace runs are collapsed
to single spaces (which squash()/quote_coverage() ignore anyway). A slice never crosses a
'===== ... =====' block marker.
"""
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

SAFE = "10.1002_anie.201607812"
B = json.load(open(os.path.join(WORK, "briefs", SAFE + ".json"), encoding="utf-8"))
SI_FILE = open(os.path.join(WORK, "si_text", SAFE + ".txt"), encoding="utf-8", errors="ignore").read()
MAIN_FILE = open(os.path.join(WORK, "text", SAFE + ".txt"), encoding="utf-8", errors="ignore").read()

SRC = {"si_excerpt": B.get("si_excerpt") or "",
       "paper_excerpt": B.get("paper_excerpt") or "",
       "si_text": SI_FILE,
       "main_text": MAIN_FILE}
FLAT = {k: re.sub(r"\s+", " ", v).strip() for k, v in SRC.items()}
PRIORITY = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
USED = []


def Q(a, b):
    """Verbatim slice from anchor `a` through the end of anchor `b`, single block only."""
    errs = []
    for key in PRIORITY:
        text = FLAT[key]
        i = text.find(a)
        if i < 0:
            errs.append(key + ":start-missing")
            continue
        j = text.find(b, i)
        if j < 0:
            errs.append(key + ":end-missing")
            continue
        out = text[i:j + len(b)]
        if "=====" in out:
            errs.append(key + ":crosses-marker")
            continue
        USED.append((key, a[:46]))
        return out
    raise AssertionError("no clean slice for %r (%s)" % (a[:60], errs))


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def solv(name, vol):
    return {"name": name, "volume_or_ratio": vol}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time,
            "catalyst": catalyst, "method": method}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


# =====================================================================
# 1. DaTp-COF  — the bulk anthracene beta-ketoenamine COF
# =====================================================================
mats = []
mats.append(M("DaTp-COF", "SYNTHESIZED",
              "Supporting Information, Section 2: Synthetic Procedures — DaTp-COF",
              Q("DaTp-COF: The synthesis of DaTp COF was performed by the Schiff base condensation",
                "obtained as DaTp-COF (yield 80%)."),
              [mono("Da", "2,6-diaminoanthracene (SI Section 1: 'synthesized by the reference of reported "
                          "literatures 1, 2', not bought)",
                    "62.4 mg, 0.3 mmol"),
               mono("Tp", "1,3,5-triformylphloroglucinol (SI Section 1 spells it "
                          "'2, 4, 6- triformylphloroglucnol' and the Section-2 procedure "
                          "'1, 3, 5- triformylphloroglucinol'; also prepared by reference to reported literature)",
                    "42 mg, 0.2 mmol")],
              cond(solvents=[solv("mesitylene", "1 ml"), solv("dioxane", "1 ml")],
                   temperature={"value": 120, "unit": "°C"},
                   time={"value": 3, "unit": "days"},
                   catalyst={"name": "8M Acetic acid", "amount": "0.2 ml (stated as a catalytic amount)"},
                   method=("solvothermal Schiff-base condensation (beta-ketoenamine / imine-enol COF): Da + Tp in "
                           "mesitylene–dioxane with 8M acetic acid in a pyrex tube, sonicated 15 minutes, flash frozen "
                           "at 77 K (liquid N2 bath), degassed by three freeze-pump-thaw cycles, sealed, kept at 120 °C "
                           "for 3 days; brownish red precipitate collected by centrifugation, washed with N,N-"
                           "dimethylacetamide (DMA), water and acetone, then dried at 150 °C by degassing; "
                           "dark reddish-brown powder, yield 80%")),
              conf="high", si_only=True,
              notes="SI Section 2 的 'DaTp-COF' 制备段逐字给出两个单体（Da 62.4 mg/0.3 mmol、Tp 42 mg/0.2 mmol）、"
                    "溶剂（均三甲苯 1 ml＋二氧六环 1 ml）、催化剂（8M 醋酸 0.2 ml）、120 ℃/3 days、后处理与 80% 产率，"
                    "两条门槛都满足，判 SYNTHESIZED。正文里 DaTp 只在结果讨论中出现（'an anthracene-based "
                    "covalent organic framework (COF)'、PXRD/吸附讨论），制备段只在本轮的 SI 里，"
                    "故本条证据全部取自 SI、si_only 记 true。"
                    "论文没写 Da:Tp 摩尔比、也没写浓度，molar_ratio 留 null；150 ℃ 是干燥/活化温度，写在 method 里、"
                    "不覆盖 reaction temperature。正文另给 BET 631 m2/g、NLDFT 孔径 2.2 nm、P63/m 晶胞 "
                    "a=b=29.8330 Å, c=3.6214 Å（SI Section 4），属表征结果不进条件字段。"))

# =====================================================================
# 2. DaTp-CONs — chemically exfoliated / N-hexylmaleimide functionalised
# =====================================================================
mats.append(M("DaTp-CONs", "SYNTHESIZED",
              "Supporting Information, Section 2: Synthetic Procedures — DaTp-CONs",
              Q("DaTp-CONs: DaTp-CONs synthesis was conducted by the thermal pericyclic Diels Alder",
                "yield dark yellow colored product in 40-50% yield."),
              [mono("DaTp", "DaTp-COF (the bulk beta-ketoenamine COF used as the starting material for the "
                            "cycloaddition/exfoliation step)", "15 mg; 0.015 mmol"),
               mono("N-hexylmaleimide", "N-hexylmaleimide (made in this paper from 1-aminohexane + maleic "
                                        "anhydride, SI Section 2)", "8.6 mg; 0.047 mmol")],
              cond(solvents=[solv("mesitylene", "20 ml"),
                             solv("dichloromethane (printed 'dicloromethane')",
                                  "2 ml, added after complete removal of mesitylene (work-up)"),
                             solv("pet ether", "20 ml, added after mesitylene removal; precipitate further washed "
                                               "with pet ether 3-4 times (work-up)")],
                   temperature={"value": 160, "unit": "°C"},
                   time={"value": 24, "unit": "hours"},
                   catalyst=None,
                   method=("post-synthetic / chemical exfoliation: thermal pericyclic Diels–Alder [4+2] cycloaddition "
                           "of N-hexylmaleimide onto the anthracene units of bulk DaTp-COF, 160 °C for 24 hours in "
                           "mesitylene under inert atmosphere; mesitylene removed completely, redissolved/resuspended "
                           "in 2 ml DCM + 20 ml pet ether, precipitate washed with pet ether 3-4 times and dried at "
                           "60 °C; dark yellow product, 40-50% yield")),
              share=[], si_only=True, conf="high",
              notes="SI Section 2 独立给出 DaTp-CONs 的制备段（DaTp 15 mg/0.015 mmol + N-hexylmaleimide "
                    "8.6 mg/0.047 mmol、均三甲苯 20 ml、160 ℃/24 h、惰性气氛、40-50% 产率），"
                    "与 DaTp-COF 是**不同步骤**（后修饰＋化学剥离），条件完全不同，故单独成条且不与 DaTp-COF "
                    "互为 share_recipe_with。catalyst 留 null：这一步论文没写任何催化剂/酸碱。"
                    "SI Section 5 用定量 13C CP MAS NMR 积分推得每个 COF 单元约 66% 的环加成度，"
                    "正文给 DaTp-CONs 的 BET 降到 53 m2/g、AFM 平均厚度约 17 nm，均为表征不是条件。"))

# =====================================================================
# 3. DaTp-CON thin film — air-water interfacial LbL assembly
# =====================================================================
mats.append(M("DaTp-CON thin film", "SYNTHESIZED",
              "Main text (Results), air–water interfacial layer-by-layer assembly of DaTp-CONs "
              "(this Angewandte communication has no separate Experimental section; SI Section 11 "
              "'Thin layer fabrication' carries only the Figure S36 caption)",
              Q("To fabricate a self- standing thin film, a suspension of DaTp-CONs in DCM was added dropwise",
                "leading to the formation of a semi-transparent CON thin film"),
              [mono("DaTp-CONs", "N-hexylmaleimide-functionalized, chemically exfoliated DaTp COF nanosheets "
                                 "(the dispersoid the film is assembled from)",
                    "1 mg (low), 4 mg (medium), or 8 mg (high) per 5 mL DCM")],
              cond(solvents=[solv("DCM (dichloromethane, spreading solvent)",
                                  "5 mL per suspension, holding 1 / 4 / 8 mg of DaTp-CONs "
                                  "(low / medium / high suspensions)"),
                             solv("water (sub-phase)", "water reservoir in a beaker; volume not stated")],
                   temperature=None,
                   time=None,
                   catalyst=None,
                   method=("bottom-up-free film fabrication: conventional air–water interfacial layer-by-layer (LbL) "
                           "assembly — the DCM suspension of DaTp-CONs is added dropwise onto a water reservoir, "
                           "spreads to give a transient DCM–water bilayer, and the DCM evaporates within 60 seconds "
                           "leaving a semi-transparent, centimetre-scale free-standing CON film that can be lifted "
                           "onto a 1 cm wire lasso / glass slide / silicon wafer / polysulfone membrane; "
                           "thickness set by the DaTp-CON loading: 1.2–1.6 nm (low), 5–7 nm (medium), 19 nm (high), "
                           "tunable up to 1–2.5 mm as printed")),
              si_only=False, conf="medium",
              notes="成膜是**独立的一步（膜/粉体算不同材料）**，制备动作写得很具体（DCM 悬浊液滴到水 reservoir、"
                    "气液界面 LbL 组装、DCM 60 秒挥发成膜），并且同段与下一段逐字给了用量与溶剂 "
                    "（1 mg/4 mg/8 mg DaTp-CONs in 5 mL DCM），单体（DaTp-CONs）可读，按规则判 SYNTHESIZED。"
                    "但这段落在正文结果叙述里而不是小标题实验段（本篇 Angew. 通讯没有独立 Experimental Section，"
                    "SI Section 11 'Thin layer fabrication' 只有图注），因此 confidence 记 medium 并把位置写进 "
                    "evidence_section 供复核。温度、反应时间论文都没给（60 秒是 DCM 挥发时间，不是反应时间），"
                    "两个字段留 null、把 60 秒写进 method。"))

# =====================================================================
# 4. DaTp-ethylmaleimide cyclo adduct — made but no procedure paragraph
# =====================================================================
mats.append(M("DaTp-ethylmaleimide cyclo adduct", "CITED_ONLY",
              "Supporting Information, Section 5: NMR Spectroscopy — 'Comparison of DaTp COF & "
              "DaTp-Ethylmaleimide cyclo adduct' (results/characterisation text, not a synthetic procedure)",
              Q("In order to get more insight about the cycloaddition of N-alkylmaleimide with DaTp-COF, we",
                "we performed Diels Alder reaction between DaTp and N-ethylmaleimide."),
              [mono("DaTp", "DaTp-COF", None),
               mono("N-ethylmaleimide", "N-ethylmaleimide (not synthesised in this paper; SI Section 1 says "
                                        "'All other chemicals were commercially available and used as such')", None)],
              cond(solvents=None, temperature=None, time=None, catalyst=None,
                   method="Diels–Alder cycloaddition of N-ethylmaleimide onto bulk DaTp-COF; the SI sentence names "
                          "the two reactants only — no amounts, solvent, temperature or time are given"),
              si_only=True, conf="medium",
              notes="论文确实做了这个环加成物（Figure S12 的 13C CP MAS NMR 对比样），但 SI 里只有结果讨论的一句 "
                    "'we performed Diels Alder reaction between DaTp and N-ethylmaleimide'，Section 2 的合成步骤里没有它，"
                    "拿不到用量/温度/时间，按门槛（必须落在制备段且能读出投料）判 CITED_ONLY、条件留 null，"
                    "不当它是有据可查的自制材料。它是**未剥离的块体功能化 COF**，与 DaTp-CONs 不是同一个东西。"))

# =====================================================================
# 5-6. DaTp-CONs made by the two reference exfoliation routes
# =====================================================================
Q_SONIC = Q("It is important to note that DaTp-CONs synthesized by sonication and mechanochemical methods",
            "fail to form self- standing thin films upon LbL assembly (Figure S36d).")
mats.append(M("DaTp-CONs synthesized by sonication", "CITED_ONLY",
              "Main text (Results), comparison sentence on alternative exfoliation routes "
              "(SI Figure S36d caption)", Q_SONIC,
              [mono("DaTp", "DaTp-COF (bulk COF that would be sonication-exfoliated)", None)],
              cond(method="sonication (ultrasonication-assisted liquid-phase exfoliation) — the paper only refers to "
                          "the method by name; no solvent, power, time or amounts are given"),
              si_only=False, conf="high",
              notes="正文只在结果讨论里点名 'DaTp-CONs synthesized by sonication ... methods'（说这类样品不能成膜），"
                    "正文与 SI 都没有它的制备段与条件，判 CITED_ONLY、条件留 null。"
                    "它与化学剥离的 DaTp-CONs 是不同制备路线的同类材料，按'不同步骤算不同材料'单独立条而不合并。"))

mats.append(M("DaTp-CONs synthesized by mechanochemical methods", "CITED_ONLY",
              "Main text (Results), comparison sentence on alternative exfoliation routes "
              "(SI Figure S36d caption, 'irregular assembly of grinded DaTp on water')", Q_SONIC,
              [mono("DaTp", "DaTp-COF (bulk COF that would be ground/exfoliated)", None)],
              cond(method="mechanochemical (grinding/ball-milling type) exfoliation — named only in passing; "
                          "no reagents, solvent, time or amounts given"),
              si_only=False, conf="high",
              notes="同上一句里的另一条路线（'mechanochemical methods'，SI 图注写 'grinded DaTp'），"
                    "论文只点名、没有制备段与条件，判 CITED_ONLY。"))

# =====================================================================
# 7. partially functionalized DaTp (FT-IR comparison sample)
# =====================================================================
mats.append(M("partially functionalized DaTp", "CITED_ONLY",
              "Supporting Information, Section 6: FT-IR analysis — Figure S19 caption",
              Q("Comparison of DaTp-CONs with partially functionalized DaTp:",
                "Figure S19: FT-IR comparison of DaTp-CONs and partially functionalized DaTp"),
              [mono("DaTp", "DaTp-COF", None),
               mono("N-hexylmaleimide", "N-hexylmaleimide", None)],
              cond(method="partially cycloaddition-functionalised DaTp shown only as an FT-IR comparison trace; "
                          "no procedure or conditions given"),
              si_only=True, conf="medium",
              notes="只在 SI 图注里点名（Figure S19），没有任何制备段与条件，判 CITED_ONLY。"
                    "它是 DaTp 的部分功能化样品，介于 DaTp-COF 与 DaTp-CONs 之间，论文没有给它的 N-hexylmaleimide "
                    "投料比，monomers 只列名、amount 留 null。"))

# =====================================================================
# write
# =====================================================================
out = {"doi": B["doi"], "safe": SAFE,
       "paper_title_zh": "化学剥离的自立式超薄共价有机纳米片（蒽基 β-酮亚胺 COF DaTp 经 N-己基马来酰亚胺 "
                         "Diels–Alder 剥离成 CON，并在气液界面层层组装成膜）",
       "review_paper": False,
       "materials": mats,
       "missed_zh": (
           "本轮 SI（anie_201607812_sm_miscellaneous_information.pdf，Section 2: Synthetic Procedures）给出 DaTp-COF 与 "
           "DaTp-CONs 的逐字制备段，两条都判 SYNTHESIZED，并补齐单体投料量、溶剂、催化剂（8M 醋酸 0.2 ml）、"
           "温度（120 ℃／160 ℃）、时间（3 days／24 h）与产率；另新增 DaTp-CON thin film（气液界面 LbL 成膜，"
           "1/4/8 mg DaTp-CONs in 5 mL DCM）一条。仍缺：DaTp 与 DaTp-CONs 的单体没有克级放大或浓度信息，"
           "成膜一步没有温度与反应时间（论文只给 DCM 60 秒挥发），DaTp-ethylmaleimide cyclo adduct、"
           "sonication／mechanochemical 剥离的 DaTp-CONs、partially functionalized DaTp 四个样品论文只点名、"
           "没有制备段，只能判 CITED_ONLY。SI Section 2 还逐字给出四个非 COF 的小分子合成——DaTp monomer "
           "(2,4,6-tris((anthracen-2-ylamino)methylene)cyclohexane-1,3,5-trione：Tp 0.05 g/0.23 mmol + 2-aminoanthracene "
           "0.27 g/1.428 mmol，25 ml 乙醇回流 24 h，75%)、model compound 1 (2,6-diaminoanthracene 0.032 g/0.55 mmol + "
           "N-ethylmaleimide 0.019 g/0.55 mmol，15 ml 甲苯回流 24 h，75%)、model compound 2 (2-aminoanthracene "
           "0.030 g/0.155 mmol + N-ethylmaleimide 0.019 g/0.155 mmol，15 ml 甲苯回流 24 h，80-85%) 以及 "
           "N-hexylmaleimide (1-aminohexane 3.85 g，原文印成 '0.038 mmol' + maleic anhydride 4.47 g，原文印成 "
           "'0.0456 mmol'，30 ml 醋酸 0 ℃ 10 min→加酸酐后再搅 6 h→回流 24 h)——"
           "它们是配体/模型分子而不是 COF，按字段结构没有单列为材料条目。"
           "引文说明：DaTp-COF 与 DaTp-CONs 两段出自 brief 的 si_excerpt 窗口；DaTp-ethylmaleimide cyclo adduct、"
           "partially functionalized DaTp 两句在 si_excerpt 窗口之外，取自同源的本地 SI 全文 si_text/"
           "10.1002_anie.201607812.txt；成膜三句取自本地正文全文 text/10.1002_anie.201607812.txt"
           "（brief 的 paper_excerpt 只截到引言与图注）。")}

path = os.path.join(WORK, "traces_SI", SAFE, "extract.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("wrote", path, os.path.getsize(path), "bytes;", len(mats), "materials")
for k, a in USED:
    print("   quote sliced from %-12s %s" % (k, a))
