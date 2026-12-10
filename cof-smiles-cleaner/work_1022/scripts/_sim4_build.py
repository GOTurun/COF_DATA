# -*- coding: utf-8 -*-
"""Build traces_SIM extract.json for group 4 of the SI-main batch.

Quotes are sliced straight out of brief.paper_excerpt so they stay verbatim
(l igatures / soft hyphens / line breaks included).
"""
import json, os, re, sys

WORK = os.path.dirname(os.path.abspath(__file__))
BRIEFS = os.path.join(WORK, "briefs")
OUT = os.path.join(WORK, "traces_SIM")
sys.stdout.reconfigure(encoding="utf-8")

SAFES = ["10.1021_jacs.9b03463", "10.1021_acssuschemeng.8b05373",
         "10.1021_jacs.9b07644", "10.1021_jacs.9b10007",
         "10.1021_jacs.9b13824"]


def load(safe):
    b = json.load(open(os.path.join(BRIEFS, safe + ".json"), encoding="utf-8"))
    return b, b["paper_excerpt"]


def cut(s, start, end, occurrence=0, back=None):
    """Slice excerpt from `start` (optionally pulled back to `back`) through `end`."""
    idx = -1
    for _ in range(occurrence + 1):
        idx = s.find(start, idx + 1)
        if idx < 0:
            raise SystemExit("start anchor not found: %r" % start[:60])
    if back:
        j = s.rfind(back, 0, idx)
        if j >= 0:
            idx = j
    e = s.find(end, idx)
    if e < 0:
        raise SystemExit("end anchor not found: %r" % end[:60])
    return s[idx:e + len(end)]


def cond(solv=None, temp=None, time=None, cat=None, method=None):
    return {"solvents": solv or [], "temperature": temp, "time": time,
            "catalyst": cat, "method": method}


def mono(name, full=None, amount="NA", ratio=None, smi=None):
    return {"name": name, "full_name": full, "amount": amount,
            "molar_ratio": ratio, "smiles": smi}


def CITED_NOTE(si):
    return ("节选内该材料只在摘要/结果讨论或图注中被点名，没有第一人称制备段"
            "（投料/溶剂/温度/时间），按门槛判 CITED_ONLY。"
            "brief 的 si_excerpt 为空；需 SI 的 %s 才能改判 SYNTHESIZED。" % si)


# ---------------------------------------------------------------- 9b03463
def do_03463():
    b, s = load("10.1021_jacs.9b03463")
    q_py = cut(s, "line and porous Py-COFs can be easily prepared by the self-",
               "dimethylacetamide, etc.", back="Highly crystal-")
    q_film = cut(s, "Highly crystalline Py-COF thin",
                 "in hole transporting layers for perovskite solar cells.")
    q_two = cut(s, "these two COFs built", "(Figure S31).", back="Interestingly,")
    q_ctrl = cut(s, "However, the co-", "(Figure S37).")

    mats = []
    mats.append({
        "material_name_in_paper": "Py-COF",
        "status": "CITED_ONLY",
        "evidence_section": "Abstract（正文实验段未进入节选；brief 的 experimental 块实为结果段）",
        "evidence_quote": q_py,
        "monomers": [mono("BFBAPy", "1,6-bis(4-formylphenyl)-3,8-bis(4-aminophenyl)pyrene",
                          "NA", None,
                          "Nc1ccc(C2=CC(c3ccc(C=O)cc3)=C3C=CC4=C(c5ccc(N)cc5)C=C(c5ccc(C=O)cc5)C5=CC=C2C3C54)cc1")],
        "conditions": cond(),
        "new_records": [],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "high",
        "notes_zh": ("摘要给出唯一制备线索：BFBAPy 自缩合，可在 CH2Cl2、CHCl3、THF、甲醇、乙醇、乙腈、DMAc 等"
                     "单一溶剂中进行；但无投料量/温度/时间，且摘要不算制备段，故 CITED_ONLY。"
                     "正文结果段只讨论 Py-COF 的正交结构与薄膜，" +
                     CITED_NOTE("'Experiment details and characterization of the monomer and Py-COFs' 与正文 Experimental Section（含 Py-COF 在不同溶剂中的投料、温度、时间、催化剂）"))
    })
    mats.append({
        "material_name_in_paper": "Py-COF thin film",
        "status": "CITED_ONLY",
        "evidence_section": "Abstract / Conclusions（薄膜制备步骤在 SI）",
        "evidence_quote": q_film,
        "monomers": [mono("BFBAPy", "1,6-bis(4-formylphenyl)-3,8-bis(4-aminophenyl)pyrene",
                          "NA", None,
                          "Nc1ccc(C2=CC(c3ccc(C=O)cc3)=C3C=CC4=C(c5ccc(N)cc5)C=C(c5ccc(C=O)cc5)C5=CC=C2C3C54)cc1")],
        "conditions": cond(),
        "new_records": [],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "medium",
        "notes_zh": ("薄膜作为钙钛矿电池空穴传输层（0.03 cm2 器件），节选只说在多种基底上 fabricate，无溶剂/温度/时间，"
                     "判 CITED_ONLY。属与粉末不同的成膜步骤，应单独成条。需 SI 的 'fabrication of Py-COF thin films' 小节"
                     "（溶剂、基底、温度、时间、膜厚）。")
    })
    mats.append({
        "material_name_in_paper": "BFBAEB-COF",
        "status": "CITED_ONLY",
        "evidence_section": "Results and Discussion（Figure 6a 图注与 PXRD 讨论）",
        "evidence_quote": q_two,
        "monomers": [mono("BFBAEB", None, "NA", None,
                          "Nc1ccc(C#Cc2cc(-c3ccc(C=O)cc3)c(C#Cc3ccc(N)cc3)cc2-c2ccc(C=O)cc2)cc1")],
        "conditions": cond(),
        "new_records": [],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "medium",
        "notes_zh": ("仅 Figure 6a 图注 'Self-condensation of two new bifunctional monomers BFBAEB and BFBAEPy' 与结果段"
                     "点名为双孔 Kagome 结构；无任何投料/溶剂/温度/时间，判 CITED_ONLY。"
                     "SMILES 取自 known_monomers_from_figures 第 2 条（苯核 + 炔基臂，2 醛 2 胺），按核结构对应；"
                     "需 SI 的 'Synthesis of BFBAEB and BFBAEB-COF' 与 Figure S28/S29 条件表。")
    })
    mats.append({
        "material_name_in_paper": "BFBAEPy-COF",
        "status": "CITED_ONLY",
        "evidence_section": "Results and Discussion（Figure 6a 图注与 PXRD 讨论）",
        "evidence_quote": q_two,
        "monomers": [mono("BFBAEPy", None, "NA", None,
                          "Nc1ccc(C#CC2=CC(c3ccc(C=O)cc3)C3=CCc4c(C#Cc5ccc(N)cc5)cc(-c5ccc(C=O)cc5)c5ccc2c3c45)cc1")],
        "conditions": cond(),
        "new_records": [],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "medium",
        "notes_zh": ("同 BFBAEB-COF：只有图注与 PXRD/FI-IR/N2 吸附讨论，无制备叙述，判 CITED_ONLY。"
                     "SMILES 取白名单第 1 条（芘核 + 炔基臂）。需 SI 的 'Synthesis of BFBAEPy and BFBAEPy-COF'。")
    })
    mats.append({
        "material_name_in_paper": "TAEPy-COF",
        "status": "CITED_ONLY",
        "evidence_section": "Results and Discussion（对照实验，Figure S36/S37）",
        "evidence_quote": q_ctrl,
        "monomers": [mono("TAEPy", None, "NA", None, None),
                     mono("Py(CHO)4", None, "NA", None, None)],
        "conditions": cond(),
        "new_records": [],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "low",
        "notes_zh": ("作者确实在对照实验里做出了 TAEPy-COF（TAEPy + Py(CHO)4 共缩合），但节选只有这一句结果描述，"
                     "'only in specific solvent combinations' 未给出任何溶剂/温度/时间，也没有摩尔比，"
                     "按门槛判 CITED_ONLY（对比 CD-COF-1′ 那句至少给出了 DA:DBA=1:1 才判 SYNTHESIZED）。"
                     "两个单体都不在 known_monomers_from_figures 白名单内，SMILES 留 null。"
                     "需 SI 对照实验小节（Figure S35–S37 的条件筛选表）。")
    })
    return {
        "doi": "10.1021/jacs.9b03463", "safe": "10.1021_jacs.9b03463",
        "paper_title_zh": "二维共价有机框架的从头设计与简便合成：二合一（two-in-one）策略",
        "review_paper": False, "materials": mats,
        "missed_zh": ("本篇 brief 的 paper_excerpt 只含摘要 + 结果段尾部 + 结论 + 参考文献（22k 截断），"
                      "'===== experimental =====' 块实际是结果段，正文 Experimental Section 完全缺失；论文把制备细节放在 SI"
                      "（'Experiment details and characterization of the monomer and Py-COFs'）。"
                      "缺：BFBAPy 用量、各溶剂（CH2Cl2/CHCl3/THF/MeOH/EtOH/MeCN/DMAc）下的温度与时间、乙酸等催化剂用量、"
                      "薄膜制备条件、BFBAEB/BFBAEPy 的合成与缩合条件、TEAB+TFPB 与 TAEPy+Py(CHO)4 对照条件。")
    }


# ------------------------------------------------------- 8b05373
def do_05373():
    b, s = load("10.1021_acssuschemeng.8b05373")
    q_abs = cut(s, "In this work, we", "Mannich-type reactions.")
    q_scheme = cut(s, "Scheme 2. Schematic Representation", "COF Synthesis")
    q_exp = cut(s, "Materials. All solvents and deuterated solvents",
                "used as received without any further")

    def parent(name, dhta_note):
        return {
            "material_name_in_paper": name,
            "status": "CITED_ONLY",
            "evidence_section": "Scheme 2（合成示意）与 Experimental Section 起始行（正文节选在此截断）",
            "evidence_quote": q_scheme,
            "monomers": [mono(name.split("-2,3-DHTA")[0],
                              None, "NA", None, None),
                         mono("2,3-DHTA", "2,3-dihydroxyterephthalaldehyde", "NA", None, None)],
            "conditions": cond(),
            "new_records": [],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "low",
            "notes_zh": ("仅 Scheme 2 标题点名该 2D COF；节选到 '■EXPERIMENTAL SECTION / Materials.' 一句即截断，"
                         "没有任何缩合叙述（单体缩写亦未在节选中展开，故 full_name 只对 2,3-DHTA 给出）。判 CITED_ONLY。"
                         "该母体 COF 可能引自作者此前工作（Scheme 2 中 VO-TAPT-2,3-DHTA 后有引文号 89）。" + dhta_note +
                         "需 SI 的 'Materials and methods' 及 Experimental Section 中 'Synthesis of %s' 段。" % name)
        }

    mats = [parent("TAPT-2,3-DHTA COF", "TAPT 全名需 SI 的 Materials 段确认。"),
            parent("PyTTA-2,3-DHTA COF", "PyTTA 全名需 SI 的 Materials 段确认。")]
    for nm, par in (("VO-TAPT-2,3-DHTA", "TAPT-2,3-DHTA COF"),
                    ("VO-PyTTA-2,3-DHTA", "PyTTA-2,3-DHTA COF")):
        mats.append({
            "material_name_in_paper": nm,
            "status": "CITED_ONLY",
            "evidence_section": "Abstract（钒锚定步骤在 Experimental Section，节选已截断）",
            "evidence_quote": q_abs,
            "monomers": [mono(par, None, "NA", None, None),
                         mono("vanadium source", None, "NA", None, None)],
            "conditions": cond(),
            "new_records": [],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "low",
            "notes_zh": ("摘要只说 'we demonstrate the successful synthesis ... of two stable vanadium docked COFs'，"
                         "属摘要层面的笼统表述，无投料/溶剂/温度/时间，按红线判 CITED_ONLY。引言只列出可能的钒源"
                         "（V2O5、VO(acac)2、VOSO4·2H2O），实际用哪一种、用量、溶剂、温度均未在节选中出现，全部留 null。"
                         "需 SI 的 'Synthesis of %s'（钒锚定/后金属化段）与 ICP 载量段。" % nm)
        })
    return {
        "doi": "10.1021/acssuschemeng.8b05373", "safe": "10.1021_acssuschemeng.8b05373",
        "paper_title_zh": "钒锚定的共价有机框架：改性 Mannich 型反应的高效多相催化剂",
        "review_paper": False, "materials": mats,
        "missed_zh": ("节选在 '■EXPERIMENTAL SECTION / Materials. All solvents ...' 处即被 22k 上限截断，"
                      "四段制备（TAPT-2,3-DHTA COF、PyTTA-2,3-DHTA COF、VO-TAPT-2,3-DHTA、VO-PyTTA-2,3-DHTA）"
                      "以及 Mannich 反应催化条件全部不可见；TAPT/PyTTA 全名与钒源（VOSO4·2H2O 等）也无从确认。"
                      "brief 的 known_monomers_from_figures 为空（n_body_mols=0），故所有 smiles 留 null。")
    }


# ------------------------------------------------------- 9b07644
def do_07644():
    b, s = load("10.1021_jacs.9b07644")
    q = cut(s, "Figure 1. Design and synthesis", "to form the pyrazine linkages.")
    smi = b["known_monomers_from_figures"]
    smi_tbu = smi[0]
    smi_cu = [x for x in smi if "[Cu]" in x][0]
    smi_zn = [x for x in smi if "[Zn]" in x][0]
    mats = []
    for cof, pc, pc_smi in (("ZnPc-pz", "OAPcZn", smi_zn), ("CuPc-pz", "OAPcCu", smi_cu)):
        mats.append({
            "material_name_in_paper": cof,
            "status": "CITED_ONLY",
            "evidence_section": "Figure 1 图注（Design and synthesis）；SI 'Synthetic details' 未进节选",
            "evidence_quote": q,
            "monomers": [mono(pc, "metal 2,3,9,10,16,17,23,24-octaaminophthalocyanine (%s)" % cof[:2],
                              "NA", None, pc_smi),
                         mono("tBu-PT", "2,7-di-tert-butylpyrene-4,5,9,10-tetraone", "NA", None, smi_tbu)],
            "conditions": cond(),
            "new_records": [],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "medium",
            "notes_zh": ("节选为可自存档 postprint，只保留图注与 PXRD 讨论；Figure 1a 图注给出缩合关系（OAPcM + tBu-PT → 吡嗪键），"
                         "但没有任何投料/溶剂/温度/时间，按门槛判 CITED_ONLY。SMILES 直接取白名单："
                         "'[Zn]'/'[Cu]' 标记可确定对应 OAPcZn/OAPcCu，tBu-PT 为白名单余下那条（含 4 个 C=O 的 tBu 取代芘二酮）。"
                         "需 SI 的 'Synthetic details / Experimental Section'（ZnPc-pz、CuPc-pz 的合成段）。")
        })
    return {
        "doi": "10.1021/jacs.9b07644", "safe": "10.1021_jacs.9b07644",
        "paper_title_zh": "揭示金属酞菁基吡嗪连接共轭二维共价有机框架中的电子性质",
        "review_paper": False, "materials": mats,
        "missed_zh": ("该 safe 的节选由 postprint 封面页 + 参考文献 + 单段结果组成，实验部分完全没有进节选；"
                      "ZnPc-pz/CuPc-pz 的溶剂、温度、时间、催化剂以及导电率测量的制样条件都缺。"
                      "brief has_si=False、si_excerpt 为空，需补 SI 'Synthetic details' 一节。")
    }


# ------------------------------------------------------- 9b10007
def do_10007():
    b, s = load("10.1021_jacs.9b10007")
    q_core = cut(s, "By imine condensations of a C3-symmetric trialdehyde",
                 "stacking of layered hexagonal networks.")
    q_cd = cut(s, "After postmodi", "selectively transport amino")
    q_cd1p = cut(s, "To probe the role of uniform 1D channels", "(Figures S22 and S23).")
    mats = []
    for cof in ("COF-1", "COF-2"):
        mats.append({
            "material_name_in_paper": cof,
            "status": "CITED_ONLY",
            "evidence_section": "Abstract + Scheme 1（Synthesis of the COFs）；正文制备段未进节选",
            "evidence_quote": q_core,
            "monomers": [mono("C3-symmetric trialdehyde", None, "NA", None, None),
                         mono("DA", "diamine without divinyl groups", "NA", None, None),
                         mono("DBA", "diamine with divinyl groups", "NA", None, None)],
            "conditions": cond(),
            "new_records": [],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "low",
            "notes_zh": ("节选只保留摘要、Scheme 1 标题与表征/传输讨论；两条 COF 的合成段（C3 三醛 + DA/DBA 混合二胺、"
                         "以及 DA:DBA 比例决定 AA/AB 堆叠）在缺失部分。按红线摘要不算，判 CITED_ONLY。"
                         "单体全名（三醛与两种二胺的具体结构）节选未给，SMILES 留 null（known_monomers_from_figures 为空）。"
                         "需 SI 的 'Synthesis of COF-1 / COF-2'（含 DA:DBA 投料比、溶剂、催化剂、温度、时间）。")
        })
    for cof, par in (("CD-COF-1", "COF-1"), ("CD-COF-2", "COF-2")):
        mats.append({
            "material_name_in_paper": cof,
            "status": "CITED_ONLY",
            "evidence_section": "Abstract（β-CD 后修饰，thiol-ene click）；具体步骤在 SI",
            "evidence_quote": q_cd,
            "monomers": [mono(par, None, "NA", None, None),
                         mono("β-CD", "β-cyclodextrin (thiol-functionalised, for thiol-ene click)", "NA", None, None)],
            "conditions": cond(),
            "new_records": [],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "low",
            "notes_zh": ("后修饰产物（COF + 巯基 β-CD 的 thiol-ene 点击加合），摘要只给方法名，无引发剂/溶剂/时间/温度，"
                         "判 CITED_ONLY。β-CD 载量约 5 wt%（CD-COF-1′ 处提到，TGA/1H NMR 定量）。"
                         "需 SI 的 'Post-modification with β-CD' 与 MMM 制备小节；膜（CD-COF-1 MMM / CD-COF-2 MMM）"
                         "属另一复合步骤，此处未单列，建议下一轮按膜条目补。")
        })
    mats.append({
        "material_name_in_paper": "CD-COF-1′",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion（对照样品段，Figure S22–S23）",
        "evidence_quote": q_cd1p,
        "monomers": [mono("C3-symmetric trialdehyde", None, "NA", None, None),
                     mono("DA", "diamine without divinyl groups", "NA", "1", None),
                     mono("DBA", "diamine with divinyl groups", "NA", "1", None)],
        "conditions": cond(method=("imine condensation of the C3-symmetric trialdehyde with a DA/DBA (1:1) diamine "
                                   "mixture, then β-CD thiol-ene post-modification; solvent/temperature/time not "
                                   "given in the excerpt")),
        "new_records": [{
            "cof_name": "CD-COF-1′",
            "ligands": [{"name": "C3-symmetric trialdehyde", "amount": "NA", "molar_ratio": "NA", "smiles": None},
                        {"name": "DA", "amount": "NA", "molar_ratio": "1", "smiles": None},
                        {"name": "DBA", "amount": "NA", "molar_ratio": "1", "smiles": None}],
            "conditions": cond(method=("trialdehyde + DA/DBA (1:1) imine condensation followed by β-CD thiol-ene "
                                       "click; all other parameters NA")),
            "why": "库中只有 COF-1/COF-2 母体与 CD-COF-1/2；DA:DBA = 1:1 的 CD-COF-1′ 是本文为验证通道均一性新做的类似物，无既有记录"
        }],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "low",
        "notes_zh": ("正文有第一人称制备句 'we synthesized CD-COF-1′ (DA:DBA = 1:1)'，可读出单体与摩尔比，故判 SYNTHESIZED；"
                     "但溶剂、温度、时间、催化剂一概没有（条件见表 S22/S23 与 SI），全部留 null，confidence=low。"
                     "需 SI 的 'Synthesis of CD-COF-1′'（Figures S22–S23）。")
    })
    return {
        "doi": "10.1021/jacs.9b10007", "safe": "10.1021_jacs.9b10007",
        "paper_title_zh": "共价有机框架纳米通道用于氨基酸的手性选择性跨膜传输",
        "review_paper": False, "materials": mats,
        "missed_zh": ("节选的 '===== experimental =====' 块实为传输机理讨论，正文 Experimental Section 与 Scheme 1 说明都缺失；"
                      "COF-1/COF-2 的三醛与 DA/DBA 结构、投料、溶剂（多为 mesitylene/dioxane + 乙酸）、温度时间，"
                      "以及 β-CD 后修饰与 MMM 制膜条件均需 SI。known_monomers_from_figures 为空，故无 SMILES 可填。")
    }


# ------------------------------------------------------- 9b13824
def do_13824():
    b, s = load("10.1021_jacs.9b13824")
    q2d = cut(s, "After condensation\nreaction of BPTA and 1,2", "organic solvents and water.")
    q3d = cut(s, "Scheme 1. Schematic Representation", "Figure 2. Powder X-ray")[:-len("Figure 2. Powder X-ray")]
    mats = [{
        "material_name_in_paper": "2D-BPTA-COF",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion（2D-BPTA-COF 制备段，Scheme 1 / Figure S3）",
        "evidence_quote": q2d,
        "monomers": [mono("BPTA", "3,3′,5,5′-tetra(p-aminophenyl)-biphenyl", "NA", None, None),
                     mono("TPB-H", "1,2,4,5-tetrakis(4-formylphenyl)benzene", "NA", None, None)],
        "conditions": cond(solv=[{"name": "o-dichlorobenzene", "volume_or_ratio": "NA"},
                                 {"name": "n-butanol", "volume_or_ratio": "NA"},
                                 {"name": "aqueous acetic acid", "volume_or_ratio": "NA"}],
                           temp=None, time={"value": 7, "unit": "d"},
                           cat={"name": "aqueous acetic acid", "amount": "NA"},
                           method=("solvothermal imine condensation of BPTA and TPB-H in an o-dichlorobenzene/"
                                   "n-butanol/aqueous acetic acid mixture for 7 days; yellow powder insoluble in "
                                   "common solvents and water")),
        "new_records": [{
            "cof_name": "2D-BPTA-COF",
            "ligands": [{"name": "BPTA", "amount": "NA", "molar_ratio": "NA", "smiles": None},
                        {"name": "TPB-H", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
            "conditions": cond(solv=[{"name": "o-dichlorobenzene", "volume_or_ratio": "NA"},
                                     {"name": "n-butanol", "volume_or_ratio": "NA"},
                                     {"name": "aqueous acetic acid", "volume_or_ratio": "NA"}],
                               temp="NA", time={"value": 7, "unit": "d"},
                               cat={"name": "aqueous acetic acid", "amount": "NA"},
                               method=("o-DCB/n-BuOH/aq. AcOH condensation of BPTA + TPB-H, 7 d; "
                                       "temperature and amounts NA")),
            "why": "库中无 BPTA（3,3′,5,5′-四(4-氨基苯基)联苯）与 TPB-H 的 [4+4] 亚胺 COF，本文首次报道该 AB 堆叠 2D 结构"
        }],
        "share_recipe_with": [],
        "si_only": False,
        "confidence": "medium",
        "notes_zh": ("正文结果段有完整第一人称制备句：BPTA + TPB-H 在 o-二氯苯/n-丁醇/ aqueous acetic acid 混合溶剂中缩合 7 天，"
                     "得黄色粉末。时间与溶剂确定，故写 time=7 d、三种溶剂；但温度、投料量、溶剂比例、乙酸浓度均未给，"
                     "全部 null/NA（不许估 120 °C）。需 SI 'Synthetic procedures'（2D-BPTA-COF 段的 mg 数、溶剂体积、温度）。")
    }, {
        "material_name_in_paper": "3D-BMTA-COF",
        "status": "CITED_ONLY",
        "evidence_section": "Scheme 1 与 Figure 1/2 图注（3D-BMTA-COF 制备段在节选之外）",
        "evidence_quote": q3d,
        "monomers": [mono("BMTA", "3,3′,5,5′-tetra(p-aminophenyl)-bimesitylene", "NA", None, None),
                     mono("TPB-H", "1,2,4,5-tetrakis(4-formylphenyl)benzene", "NA", None, None)],
        "conditions": cond(),
        "new_records": [],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "low",
        "notes_zh": ("节选到 2D-BPTA-COF 的 N2 吸附即被 22k 上限截断，3D-BMTA-COF 只剩 Scheme 1 标题"
                     "（'Schematic Representation of the Synthesis of 2D-BPTA-COF and 3D-BMTA-COF'）与 Figure 1/2 图注，"
                     "无投料/溶剂/温度/时间，按门槛判 CITED_ONLY。"
                     "注意：本地全文 text/10.1021_jacs.9b13824.txt 里有 'After condensation with TPB-H, 3D-BMTA-COF was "
                     "finally isolated (Figure S4) as a gray powder'，以及 'by adding aniline as a modulator under optimized "
                     "conditions (section S4)' 培养 cRED 大晶体；本轮按 brief 节选边界不动它，建议正文轮补录后改判 SYNTHESIZED。"
                     "单体 BMTA/TPB-H 取自该句（不在节选内，故此处只作参考）。")
    }]
    return {
        "doi": "10.1021/jacs.9b13824", "safe": "10.1021_jacs.9b13824",
        "paper_title_zh": "从平面到四面体扭曲构筑单元以合成共价有机框架",
        "review_paper": False, "materials": mats,
        "missed_zh": ("两种 COF 的投料量、溶剂比例、温度、乙酸浓度，以及 BMTA/BPTA/TPB-H 的合成步骤都在 SI（'Synthetic procedures'）"
                      "未进节选；cRED 大晶体样品的 aniline 调控条件在 SI section S4。")
    }


BUILDERS = {"10.1021_jacs.9b03463": do_03463,
            "10.1021_acssuschemeng.8b05373": do_05373,
            "10.1021_jacs.9b07644": do_07644,
            "10.1021_jacs.9b10007": do_10007,
            "10.1021_jacs.9b13824": do_13824}

for safe in SAFES:
    d = BUILDERS[safe]()
    p = os.path.join(OUT, safe)
    os.makedirs(p, exist_ok=True)
    with open(os.path.join(p, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(d["materials"]))
