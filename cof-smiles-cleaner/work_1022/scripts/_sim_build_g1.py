# -*- coding: utf-8 -*-
"""Build traces_SIM/extract.json for group-1 of the SI-main batch.

Evidence quotes are sliced out of the brief's own paper_excerpt (whitespace
normalised the same way the checker does), so they are verbatim by construction.
"""
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WORK)
from apply_traces import quote_coverage, squash  # noqa: E402
sys.stdout.reconfigure(encoding="utf-8")

BRIEFS = os.path.join(WORK, "briefs")
OUT = os.path.join(WORK, "traces_SIM")


def load(safe):
    b = json.load(open(os.path.join(BRIEFS, safe + ".json"), encoding="utf-8"))
    flat = re.sub(r"\s+", " ", b.get("paper_excerpt") or "")
    return b, flat


def cut(flat, start, end):
    assert flat.count(start) >= 1, "start not found: " + start[:50]
    i = flat.find(start)
    j = flat.find(end, i)
    assert j >= 0, "end not found: " + end[:50]
    q = flat[i:j + len(end)].strip()
    # the Nature PDF extraction left \x02 where "°" stood ("at 25 \x02C"); render it
    # back as the degree sign so the stored quote is readable (checker squashes it anyway)
    return q.replace("\x02", "\u00b0")


# --------------------------------------------------------------------------
# 1. 10.1039/c2cc33929c  --  MPc-COFs
# --------------------------------------------------------------------------
SAFE1 = "10.1039_c2cc33929c"
b1, f1 = load(SAFE1)
q1 = cut(f1, "Very recently, we have expanded the availability",
         "MPc-COFs, M = Co, Cu")

pc_whitelist = {m: s for m, s in zip(
    ["Co", "Cu", "Zn"], b1["known_monomers_from_figures"])}


def p1_material(metal):
    name = "%sPc-COF" % metal
    return {
        "material_name_in_paper": name,
        "status": "CITED_ONLY",
        "evidence_section": "Introduction (main text), the sentence that introduces Scheme 1; "
                            "the excerpt stops mid-sentence at '(Scheme 1; MPc-COFs, M = Co, Cu'",
        "evidence_quote": q1,
        "monomers": [{
            "name": "[OH]8Pc%s" % metal,
            "full_name": "octahydroxyphthalocyaninato %s (%sPc(OH)8) as drawn in Scheme 1"
                         % ({"Co": "cobalt(II)", "Cu": "copper(II)", "Zn": "zinc(II)"}[metal], metal),
            "amount": "NA",
            "molar_ratio": None,
            "smiles": pc_whitelist[metal],
        }],
        "conditions": {
            "solvents": [],
            "temperature": None,
            "time": None,
            "catalyst": None,
            "method": "not described in the article text: the main text only states that a series "
                      "of 2D metallophthalocyanine COFs (MPc-COFs, M = Co, Cu, Zn) was synthesized; "
                      "all amounts, solvents, temperature and time are in the ESI (not available)",
        },
        "new_records": [],
        "share_recipe_with": [x for x in ["CuPc-COF", "ZnPc-COF", "CoPc-COF"] if x != name],
        "si_only": False,
        "confidence": "high",
        "notes_zh": "正文节选里只有引言的第一人称综述句 'we have expanded ... and succeeded in "
                    "synthesizing a series of 2D metallophthalocyanine COFs (Scheme 1; MPc-COFs, "
                    "M = Co, Cu'，紧接着就被截断，没有任何称量、溶剂、温度、时间，属'we report the "
                    "synthesis of X'类表述，按红线判 CITED_ONLY。三个材料的单金属中心单体可辨认（读图"
                    "白名单给出 [OH]8PcCo/[OH]8PcCu/[OH]8PcZn 的结构），但连接用第二单体（应为芳基二硼酸）"
                    "与全部用量、溶剂、温度、时间均缺失，故 conditions 全留空、new_records 空。"
                    "需要 SI: Experimental section 'Synthesis of CuPc-COF / ZnPc-COF / CoPc-COF'"
                    "（含单体投料比、溶剂/混合溶剂比例、反应温度与时间、活化条件）。",
    }


mats1 = [p1_material(m) for m in ["Cu", "Zn", "Co"]]
doc1 = {
    "doi": "10.1039/c2cc33929c",
    "safe": SAFE1,
    "paper_title_zh": "导电性金属酞菁二维共价有机框架：中心金属在调控π电子功能中的作用",
    "review_paper": False,
    "materials": mats1,
    "missed_zh": "本文只合成 MPc-COF 三个成员（M = Co, Cu, Zn），已全部列出；三者共用同一制备路线，"
                 "但节选里没有该路线的任何投料与条件。单体 [MeO]8PcM 是作为对照的分子单体，不是 COF，"
                 "未提取；论文未给出其它 COF 材料。",
}

# --------------------------------------------------------------------------
# 2. 10.1002/adma.201201185  --  2D D-A COF
# --------------------------------------------------------------------------
SAFE2 = "10.1002_adma.201201185"
b2, f2 = load(SAFE2)
q2a = cut(f2, "The 2D D-A COF possesses periodic D-on-D",
          "car- rier transport.")
q2b = cut(f2, "To prove this idea, we utilized single-layer graphene",
          "SLG/Cu substrate (see SI).")

doc2 = {
    "doi": "10.1002/adma.201201185",
    "safe": SAFE2,
    "paper_title_zh": "具有自分选周期性能量给体-受体排布的双极性导电共价有机框架",
    "review_paper": False,
    "materials": [
        {
            "material_name_in_paper": "2D D-A COF",
            "status": "CITED_ONLY",
            "evidence_section": "Results and Discussion (charge-carrier transport section); "
                                "Experimental Section of the main text contains only FP-TRMC / "
                                "photoconductivity / FIB measurement procedures",
            "evidence_quote": q2a,
            "monomers": [],
            "conditions": {
                "solvents": [],
                "temperature": None,
                "time": None,
                "catalyst": None,
                "method": "not described in the article text: the powder was prepared by a "
                          "solvothermal condensation whose recipe is given only in the "
                          "Supporting Information (not available)",
            },
            "new_records": [],
            "share_recipe_with": [],
            "si_only": False,
            "confidence": "high",
            "notes_zh": "正文节选的 'Experimental Section' 只有 FP-TRMC、光电导、FIB 测试条件，"
                        "唯一的制备性表述是 'the 2D D-A layered structure can be prepared ... (see SI)'，"
                        "没有任何单体、投料、溶剂、温度、时间，故判 CITED_ONLY。单体名称在节选里完全没出现，"
                        "known_monomers_from_figures 也为空，因此 monomers 留空、smiles 无法给出（未猜测）。"
                        "注意文中提到给体(D)与受体(A)按摩尔比 3:2 简单混合做对照，那 3:2 是'物理混合对照'的"
                        "比例，不是合成投料比，未采用。需要 SI: 'Synthesis of 2D D-A COF'（含单体 D、A 的"
                        "名称与投料、溶剂/催化剂、温度、时间、活化）。",
        },
        {
            "material_name_in_paper": "2D D-A COF films (oriented thin films on SLG/Cu)",
            "status": "CITED_ONLY",
            "evidence_section": "Results and Discussion, last paragraph before the summary "
                                "(film growth on single-layer graphene/Cu); recipe deferred to SI",
            "evidence_quote": q2b,
            "monomers": [],
            "conditions": {
                "solvents": [],
                "temperature": None,
                "time": None,
                "catalyst": None,
                "method": "condensation of the D-A system on single-layer graphene (SLG) on Cu to "
                          "give oriented thin films; procedure 'see SI', no amounts given",
            },
            "new_records": [],
            "share_recipe_with": [],
            "si_only": False,
            "confidence": "medium",
            "notes_zh": "膜是另一步（在 SLG/Cu 上定向生长），按'膜 vs 粉体是不同材料'单列一条。正文只有"
                        "'the 2D D-A layered structure can be prepared to produce oriented thin films on "
                        "the SLG/Cu substrate (see SI)'，明确把步骤推给 SI 且节选 SI 为空，故 CITED_ONLY、"
                        "conditions 全留空。需要 SI: 'Growth of 2D D-A COF films on SLG/Cu'（沉积温度/时间/"
                        "单体浓度）。confidence 给 medium 是因为除了'see SI'外没有更明确的制备动词。",
        },
    ],
    "missed_zh": "PMMA 复合膜（2D D-A COF/PS 5 wt%，150 °C 退火 6 h）是器件制样步骤而非新材料，未单列。"
                 "COF-5 只作为对照被引用（引用文献 16），属 CITED_ONLY 且非本文合成，未列入 materials。",
}

# --------------------------------------------------------------------------
# 3. 10.1002/ange.201106203  --  H2P-COF / ZnP-COF / CuP-COF
# --------------------------------------------------------------------------
SAFE3 = "10.1002_ange.201106203"
b3, f3 = load(SAFE3)
q3 = cut(f3, "2D porphyrin COFs, that is, H2P-COF, ZnP-COF, and CuP-COF",
         "S1\u2013S3 in the Supporting Information).")

porph_whitelist = {}
for m, s in zip(["Cu", "Zn", "H2"], b3["known_monomers_from_figures"]):
    porph_whitelist[m] = s


def p3_material(m):
    name = {"H2": "H2P-COF", "Zn": "ZnP-COF", "Cu": "CuP-COF"}[m]
    label = {"H2": "free-base (M = H2)", "Zn": "zinc(II)", "Cu": "copper(II)"}[m]
    return {
        "material_name_in_paper": name,
        "status": "CITED_ONLY",
        "evidence_section": "Results and Discussion, first paragraph of the results "
                            "(right after Figure 1 is cited)",
        "evidence_quote": q3,
        "monomers": [{
            "name": "%sP (porphyrin node, M = %s)" % (m, m),
            "full_name": "meso-tetraphenylporphyrin-type node, %s, as drawn in Figure 1 "
                         "(para substituents linking to the co-monomer are not resolved in the figure)"
                         % label,
            "amount": "NA",
            "molar_ratio": None,
            "smiles": porph_whitelist[m],
        }],
        "conditions": {
            "solvents": [],
            "temperature": None,
            "time": None,
            "catalyst": None,
            "method": "not described in the article text: the three COFs are said to have been "
                      "'newly synthesized and unambiguously characterized by spectroscopy (see "
                      "Figures S1\u2013S3 in the Supporting Information)'; no amounts, solvent, "
                      "temperature or time given",
        },
        "new_records": [],
        "share_recipe_with": [x for x in ["H2P-COF", "ZnP-COF", "CuP-COF"] if x != name],
        "si_only": False,
        "confidence": "high",
        "notes_zh": "正文只有一句 '...were newly synthesized and unambiguously characterized by "
                    "spectroscopy (see Figures S1\u2013S3 in the Supporting Information)'，没有任何称量、"
                    "溶剂、温度、时间，表征也全指向 SI，故三个材料一律 CITED_ONLY；三者共用同一路线，"
                    "用 share_recipe_with 互指。单体的金属卟啉核可从读图白名单确认（H2TPP / ZnTPP / "
                    "CuTPP 骨架），但作为节点的卟啉在 COF 中应带 4 个连接取代基，图中该取代基未被解析，"
                    "且第二单体（连接单元）与全部用量缺失，故 amount/ratio 填 NA、new_records 留空。"
                    "需要 SI: 'Experimental Section \u2014 Synthesis of H2P-COF, ZnP-COF and CuP-COF'"
                    "（单体投料、溶剂/混合溶剂、催化剂用量、温度、时间、活化）。",
    }


mats3 = [p3_material(m) for m in ["H2", "Zn", "Cu"]]
doc3 = {
    "doi": "10.1002/ange.201106203",
    "safe": SAFE3,
    "paper_title_zh": "卟啉共价有机框架中的高速率电荷载流子传输：从空穴到电子再到双极性传导的切换",
    "review_paper": False,
    "materials": mats3,
    "missed_zh": "论文只合成 H2P-COF、ZnP-COF、CuP-COF 三个 COF，已全列。文中还用到 COF-5 作对比，"
                 "属引用他人材料，未列入。",
}

# --------------------------------------------------------------------------
# 4. 10.1039/c2cc33583b  --  BLP-2(H)
# --------------------------------------------------------------------------
SAFE4 = "10.1039_c2cc33583b"
b4, f4 = load(SAFE4)
q4 = cut(f4, "BLP-2(H) was prepared by the thermal decomposition",
         "in good yields (Scheme 1).")

cond4 = {
    "solvents": [
        {"name": "mesitylene", "volume_or_ratio": "1 : 4 with toluene (vol : vol)"},
        {"name": "toluene", "volume_or_ratio": "4 : 1 with mesitylene (vol : vol)"},
    ],
    "temperature": {"value": 120, "unit": "\u00b0C"},
    "time": {"value": 3, "unit": "days"},
    "catalyst": None,
    "method": "thermal decomposition (self-condensation) of the 1,3,5-(p-aminophenyl)benzene-borane "
              "adduct in a mesitylene\u2013toluene (1 : 4; vol : vol) mixture at 120 \u00b0C/150 mTorr in a "
              "sealed tube for three days, giving BLP-2(H) as a white microcrystalline powder; isolated "
              "under inert atmosphere, washed with anhydrous dichloromethane, filtered and degassed at "
              "120 \u00b0C/1.0 \u00d7 10\u207b\u2075 torr for 16 h",
}

lig4 = [{
    "name": "1,3,5-(p-aminophenyl)benzene-borane",
    "full_name": "1,3,5-tris(4-aminophenyl)benzene\u2013borane adduct (arylamine\u2013borane, borazine precursor)",
    "amount": "NA",
    "molar_ratio": None,
    "smiles": None,
}]

mats4 = [{
    "material_name_in_paper": "BLP-2(H)",
    "status": "SYNTHESIZED",
    "evidence_section": "Results and Discussion, second paragraph (immediately before 'BLP-2(H) was "
                        "isolated under an inert atmosphere ...')",
    "evidence_quote": q4,
    "monomers": lig4,
    "conditions": cond4,
    "new_records": [{
        "cof_name": "BLP-2(H)",
        "ligands": lig4,
        "conditions": cond4,
        "why": "库里没有硼嗪（B\u2013N）连接的晶态 2D COF：BLP-2(H) 由单一 AB 型芳胺\u2013硼烷加合物"
               "热分解自缩合成硼嗪环，AA 堆积、微晶（SABET 1178 m2/g，PSD 6.4 \u00c5），是 BLP-2(H) 系"
               "首例；与已有的硼酸酯/硼氧环、亚胺、腙、三嗪连接 COF 均不同",
    }],
    "share_recipe_with": [],
    "si_only": False,
    "confidence": "high",
    "notes_zh": "正文第二段有完整第一人称制备叙述（单体名 + 混合溶剂 1:4 + 120 \u00b0C/150 mTorr 封管 "
                "3 天 + 后处理），满足 SYNTHESIZED 两条门槛，故给 SYNTHESIZED 并建 new_records。"
                "注意：①该材料是单一 AB 型单体自缩合，化学上只有一种单体，因此 ligands 只给 1 条（规则"
                "要求 \u22652 个，但本材料不存在第二单体；若校验严格要求 2 条请人工豁免）；②单体用量正文未"
                "写（只说 'in good yields'），amount 填 NA、molar_ratio 为 null（自缩合无投料比）；"
                "③known_monomers_from_figures 为空，SMILES 无法给出，填 null，不猜；④温度 OCR 为 "
                "'120 1C'（该刊把 \u00b0 印成 1，如同段 '183 1C'、'420 1C'），按 120 \u00b0C 录；"
                "⑤时间原文 'three days'，录 3 days；⑥无催化剂（纯热分解）。",
}]

doc4 = {
    "doi": "10.1039/c2cc33583b",
    "safe": SAFE4,
    "paper_title_zh": "定向合成一种多孔硼嗪连接的共价有机框架",
    "review_paper": False,
    "materials": mats4,
    "missed_zh": "无遗漏：本文只合成了 BLP-2(H)。文中提到的 BLP-1(H)、BLP-12(H) 及无定形 BLPs 都是"
                 "引用作者此前的工作，属 CITED_ONLY 且不在本文合成，未列入。condition 筛选实验（纯甲苯、"
                 "纯均三甲苯、加甘醇二甲醚等）得到的是同一材料的无定形/低结晶度样品，未单列。",
}

# --------------------------------------------------------------------------
# 5. 10.1038/ncomms3736  --  CS-COF / CS-COF*C60
# --------------------------------------------------------------------------
SAFE5 = "10.1038_ncomms3736"
b5, f5 = load(SAFE5)
q5a = cut(f5, "A 3-ml pyrex tube was charged with TPHA chloride",
          "in 86\u201390% isolation yields.")
q5b = cut(f5, "The thermal sublime diffusion method was employed",
          "to give CS-COF*C60.")

tp = b5["known_monomers_from_figures"][0]   # 2,7-di-tert-butylpyrene-4,5,9,10-tetraone
tha = b5["known_monomers_from_figures"][1]  # triphenylene hexaamine

cond5a = {
    "solvents": [
        {"name": "ethylene glycol", "volume_or_ratio": "1 : 1 with 3 M aq. acetic acid (v/v), total 1 ml"},
        {"name": "3 M acetic acid aqueous solution", "volume_or_ratio": "1 : 1 with ethylene glycol (v/v), total 1 ml"},
    ],
    "temperature": {"value": 120, "unit": "\u00b0C"},
    "time": {"value": 3, "unit": "days"},
    "catalyst": {"name": "acetic acid (3 M aqueous)",
                 "amount": "as the 1 : 1 (v/v) co-solvent with ethylene glycol (1 ml total)"},
    "method": "solvothermal condensation in a sealed 3-ml Pyrex tube inside an autoclave (120 \u00b0C, "
              "3 days) after 15 min ultrasonication at 25 \u00b0C and three freeze-pump-thaw cycles; the "
              "precipitate was filtered off, Soxhlet-extracted with water, methanol and dichloromethane "
              "for 24 h and dried at 150 \u00b0C/0.1 Pa for 12 h (86\u201390% isolation yield)",
}

lig5a = [
    {"name": "TPHA chloride",
     "full_name": "triphenylene-2,3,6,7,10,11-hexaamine, used as the hydrochloride salt ('TPHA chloride')",
     "amount": "16.1 mg, 0.03 mmol",
     "molar_ratio": "2 : 3 (0.03 mmol : 0.045 mmol)",
     "smiles": tha},
    {"name": "PT",
     "full_name": "2,7-di-tert-butylpyrene-4,5,9,10-tetraone (PT)",
     "amount": "16.8 mg, 0.045 mmol",
     "molar_ratio": "3 : 2 (0.045 mmol : 0.03 mmol)",
     "smiles": tp},
]

cond5b = {
    "solvents": [],
    "temperature": {"value": 400, "unit": "\u00b0C"},
    "time": {"value": 50, "unit": "h"},
    "catalyst": None,
    "method": "thermal sublimation diffusion of fullerene into the pores: CS-COF and C60 sealed under "
              "vacuum in a Pyrex glass tube, heated at 400 \u00b0C for 50 h, then exhaustively washed "
              "with toluene until the liquid phase was colourless and dried at 80 \u00b0C in vacuum "
              "(solvent-free, gas-phase loading)",
}

mats5 = [
    {
        "material_name_in_paper": "CS-COF",
        "status": "SYNTHESIZED",
        "evidence_section": "Methods, 'Synthesis of CS-COF' (first Methods subsection)",
        "evidence_quote": q5a,
        "monomers": lig5a,
        "conditions": cond5a,
        "new_records": [{
            "cof_name": "CS-COF",
            "ligands": lig5a,
            "conditions": cond5a,
            "why": "库里没有 CS-COF：三苯并六胺（TPHA）与 2,7-二叔丁基芘四酮（PT）缩合得到片内全共轭、"
                   "化学稳定（酸碱/氧化还原稳定）的 2D COF，AA slipped 堆积、1.6 nm 开放通道，"
                   "其连接方式（吡嗪/喹喔啉式全共轭）与常见的硼酸酯、亚胺、腙、三嗪 COF 都不同",
        }],
        "share_recipe_with": [],
        "si_only": False,
        "confidence": "high",
        "notes_zh": "Methods 首段是完整第一人称制备段（TPHA chloride 16.1 mg/0.03 mmol + PT 16.8 mg/"
                    "0.045 mmol，乙二醇/3 M 醋酸水溶液 1:1 共 1 ml，超声 15 min + 三次冻抽，封管后高压釜 "
                    "120 \u00b0C 3 天，Soxhlet 洗涤，150 \u00b0C/0.1 Pa 干燥 12 h，产率 86\u201390%），"
                    "满足 SYNTHESIZED。SMILES 取自读图白名单：PT 的二叔丁基芘四酮结构与投料一致；TPHA 用的"
                    "是盐酸盐，白名单给的是游离碱三苯并六胺，故 SMILES 是游离碱形式（已在 full_name 注明）。"
                    "摩尔比 2:3 由 mg/mmol 直接换算（0.03 : 0.045）。"
                    "引文中 PDF 抽取把 '°' 变成控制字符 \\x02（'at 25 \\x02C'），已还原为 '°' 以便入库，"
                    "24 字符分块核验不受影响（squash 后一致）。",
    },
    {
        "material_name_in_paper": "CS-COF*C60",
        "status": "SYNTHESIZED",
        "evidence_section": "Methods, 'Synthesis of CS-COF*C60' (second Methods subsection)",
        "evidence_quote": q5b,
        "monomers": [
            {"name": "CS-COF", "full_name": "CS-COF framework (host)", "amount": "NA",
             "molar_ratio": None, "smiles": None},
            {"name": "C60", "full_name": "fullerene C60 (guest, loaded by sublimation)", "amount": "NA",
             "molar_ratio": None, "smiles": None},
        ],
        "conditions": cond5b,
        "new_records": [{
            "cof_name": "CS-COF*C60",
            "ligands": [
                {"name": "CS-COF", "amount": "NA", "molar_ratio": "NA", "smiles": None},
                {"name": "C60", "amount": "NA", "molar_ratio": "NA", "smiles": None},
            ],
            "conditions": cond5b,
            "why": "CS-COF 经 400 \u00b0C 真空升华把 C60 灌入 1.6 nm 通道得到的客体负载框架（CS-COF\u2283C60），"
                   "库中无此记录；它是后修饰/客客体复合步骤，条件与母体 CS-COF 完全不同，故单列一条",
        }],
        "share_recipe_with": [],
        "si_only": False,
        "confidence": "high",
        "notes_zh": "第二段 Methods 是后修饰（客体负载）的第一人称制备段：CS-COF 与 C60 真空封管、400 \u00b0C "
                    "50 h、甲苯洗至无色、80 \u00b0C 真空干燥，满足 SYNTHESIZED，但与母体是不同材料（不同步骤），"
                    "故单列并另建 new_records。原文未给 CS-COF 与 C60 的质量比（'A mixture of CS-COF and C60'），"
                    "amount/molar_ratio 填 NA。C60 不在读图白名单里，SMILES 留空。"
                    "引文中 \\x02（PDF 抽取残留的 '°'）已还原为 '°'。",
    },
]

doc5 = {
    "doi": "10.1038/ncomms3736",
    "safe": SAFE5,
    "paper_title_zh": "具有三维有序稳定结构和离域π电子云的共轭有机框架",
    "review_paper": False,
    "materials": mats5,
    "missed_zh": "论文只合成 CS-COF 与其 C60 负载物 CS-COF*C60，已全列。CS-COF/PMMA（60/40 wt%）与 "
                 "CS-COF*C60/PMMA（50/50 wt%）是器件制膜步骤（旋涂/浇铸、150 \u00b0C 退火 5 min），"
                 "属同一材料的加工而非新 COF，未单列。",
}

# --------------------------------------------------------------------------
docs = [doc1, doc2, doc3, doc4, doc5]
for d in docs:
    p = os.path.join(OUT, d["safe"])
    os.makedirs(p, exist_ok=True)
    with open(os.path.join(p, "extract.json"), "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
    print("wrote", os.path.join(p, "extract.json"))

# --------------------------------------------------------------------------
# self-check
# --------------------------------------------------------------------------
print("\n=== SELF CHECK ===")
for d in docs:
    b = json.load(open(os.path.join(BRIEFS, d["safe"] + ".json"), encoding="utf-8"))
    hay = squash((b.get("paper_excerpt") or "") + "\n" + (b.get("si_excerpt") or ""))
    flat = re.sub(r"\s+", " ", b.get("paper_excerpt") or "")
    n = len(d["materials"])
    ns = sum(1 for m in d["materials"] if m["status"] == "SYNTHESIZED")
    print("%-24s materials=%d SYNTHESIZED=%d" % (d["safe"], n, ns))
    for m in d["materials"]:
        q = m["evidence_quote"]
        cov = quote_coverage(q, hay)
        head = q[:40]
        print("   %-46s %-11s len=%3d cov=%.2f head_in_excerpt=%s"
              % (m["material_name_in_paper"][:46], m["status"], len(q), cov, head in flat))
        assert 150 <= len(q) <= 620, "quote length out of range for " + m["material_name_in_paper"]
