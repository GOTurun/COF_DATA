# -*- coding: utf-8 -*-
"""Build traces_SIM extract.json for SI-main batch group 5 (6 safes)."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIEFS = os.path.join(ROOT, "briefs")
OUT = os.path.join(ROOT, "traces_SIM")

SAFES = ["10.1021_acsami.0c06022", "10.1039_d1sc01742j", "10.1002_ange.202015130",
         "10.1021_acs.chemmater.1c00671", "10.1021_jacs.1c06238", "10.1021_jacs.1c13012"]


def brief(safe):
    with open(os.path.join(BRIEFS, safe + ".json"), encoding="utf-8") as f:
        return json.load(f)


def cut(t, a, b):
    i = t.find(a)
    assert i >= 0, "start not found: %r" % a[:60]
    j = t.find(b, i)
    assert j >= 0, "end not found: %r" % b[:60]
    s = t[i:j + len(b)]
    assert 150 <= len(s) <= 600, "%r -> %d chars" % (a[:40], len(s))
    return s


SM_ZN_TAPP = "Nc1ccc(/C2=C3\\C=CC(=N3)/C(c3ccc(N)cc3)=c3/cc/c4[n]3[Zn][n]3c2ccc3/C(c2ccc(N)cc2)=C2/C=CC(=N2)\\C=4c2ccc(N)cc2)cc1"
SM_ZN_TFPP = "O=Cc1ccc(/C2=C3\\C=CC(=N3)/C(c3ccc(C=O)cc3)=c3/cc/c4[n]3[Zn][n]3c2ccc3/C(c2ccc(C=O)cc2)=C2/C=CC(=N2)\\C=4c2ccc(C=O)cc2)cc1"
SM_CUPCF16 = "FC1=C(F)C2=C3N=C4c5c(F)c(F)c(F)c(F)c5C5=[N]4->[Cu]46<-[N]7=C(N=C(C2C(F)=C1F)[N]34)c1c(F)c(F)c(F)c(F)c1C7N=c1c2c(F)c(F)c(F)c(F)c2c([n]16)=N5"
SM_COPCF16 = "FC1=C(F)C2=C3N=C4c5c(F)c(F)c(F)c(F)c5C5=[N]4->[Co]46<-[N]7=C(N=C(C2C(F)=C1F)[N]34)c1c(F)c(F)c(F)c(F)c1C7N=c1c2c(F)c(F)c(F)c(F)c2c([n]16)=N5"
SM_COPCOH8 = "OC1=CC2=C3N=C4c5cc(O)c(O)cc5C5=[N]4->[Co]46<-[N]7=C(N=C(C2C=C1O)[N]34)c1cc(O)c(O)cc1C7N=c1c2cc(O)c(O)cc2c([n]16)=N5"
SM_CONPCOH8 = "Oc1cc2c(cc1O)=CC1C3=NC4=[N]5->[Co]67<-[N]8=C(N=c9c%10cc%11cc(O)c(O)cc%11cc%10c([n]96)=NC5c5cc6cc(O)c(O)cc6cc54)c4cc5cc(O)c(O)cc5cc4C8=NC(=C1C=2)[N]37"
SM_NIPCNH2_8 = "NC1=CC2=C3N=C4c5cc(N)c(N)cc5C5=[N]4->[Ni]46<-[N]7=C(N=C(C2C=C1N)[N]34)c1cc(N)c(N)cc1C7N=c1c2cc(N)c(N)cc2c([n]16)=N5"

NULLCOND = {"solvents": [], "temperature": None, "time": None, "catalyst": None, "method": None}

docs = []

# ------------------------------------------------------------------ paper 1
b = brief(SAFES[0]); t = b["paper_excerpt"]
Q1 = cut(t, "Synthesis of the TAPP", "120 °C for 72 h.")
Q2 = cut(t, "Synthesis of the I2-Doped", "isolated yield of 95%")
Q3 = cut(t, "Furthermore, the nanometer-thick", "of up to 2.8 × 104")

cof1_cond = {
    "solvents": [
        {"name": "n-butanol (n-BuOH)", "volume_or_ratio": "part of n-BuOH/o-DCB/6 M AcOH = 5/5/1 by volume, total 1.1 mL"},
        {"name": "o-dichlorobenzene (o-DCB)", "volume_or_ratio": "part of n-BuOH/o-DCB/6 M AcOH = 5/5/1 by volume, total 1.1 mL"},
    ],
    "temperature": {"value": 120, "unit": "°C"},
    "time": {"value": 72, "unit": "h"},
    "catalyst": {"name": "6 M aqueous acetic acid", "amount": "1 volume part of the 5/5/1 (n-BuOH/o-DCB/AcOH) mixture, total 1.1 mL"},
    "method": "solvothermal Schiff-base condensation in a sealed 10 mL Pyrex tube after three freeze-pump-thaw cycles; precipitates centrifuged, washed with acetone and THF (3 x 10 mL each), vacuum-dried at 120 °C for 12 h; deep-brown powder, isolated yield 82%",
}
d1 = {
    "doi": b["doi"], "safe": SAFES[0],
    "paper_title_zh": "半导体卟啉基共价有机框架用于灵敏近红外探测",
    "review_paper": False,
    "materials": [
        {
            "material_name_in_paper": "TAPP−TFPP−COF",
            "status": "SYNTHESIZED",
            "evidence_section": "EXPERIMENTAL SECTION, Synthesis of the TAPP−TFPP−COF",
            "evidence_quote": Q1,
            "monomers": [
                {"name": "Zn-TAPP", "full_name": "zinc 5,10,15,20-tetra(4-aminophenyl)porphyrin",
                 "amount": "0.02 mmol, 14.7 mg", "molar_ratio": "1:1 (Zn-TAPP:Zn-TFPP)", "smiles": SM_ZN_TAPP},
                {"name": "Zn-TFPP", "full_name": "zinc 5,10,15,20-tetra(4-formylphenyl)porphyrin",
                 "amount": "0.02 mmol, 15.8 mg", "molar_ratio": "1:1 (Zn-TAPP:Zn-TFPP)", "smiles": SM_ZN_TFPP},
            ],
            "conditions": cof1_cond,
            "new_records": [{
                "cof_name": "TAPP-TFPP-COF",
                "ligands": [
                    {"name": "Zn-TAPP", "amount": "0.02 mmol, 14.7 mg", "molar_ratio": "1", "smiles": SM_ZN_TAPP},
                    {"name": "Zn-TFPP", "amount": "0.02 mmol, 15.8 mg", "molar_ratio": "1", "smiles": SM_ZN_TFPP},
                ],
                "conditions": cof1_cond,
                "why": "库中该论文 db_records 为空，没有这条 C4+C4 双锌卟啉亚胺 COF（TAPP-TFPP）记录，正文实验段给出了完整投料与溶剂热条件，需新建",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "high",
            "notes_zh": "正文 EXPERIMENTAL SECTION 有逐字 'Synthesis of the TAPP−TFPP−COF' 段：Zn-TAPP 0.02 mmol/14.7 mg 与 Zn-TFPP 0.02 mmol/15.8 mg（1:1，两单体各 0.02 mmol，论文只给等摩尔投料，未写比值故按 1:1 记述）、n-BuOH/o-DCB/6 M AcOH = 5/5/1 共 1.1 mL、三次冻抽-泵-融封管、120 °C 72 h、丙酮与 THF 各洗 3×10 mL、120 °C 真空干燥 12 h、产率 82%，两条门槛均满足。两个单体 SMILES 取自 known_monomers_from_figures 白名单前两条（Zn-TAPP 四氨基卟啉、Zn-TFPP 四甲酰基卟啉），可直接对应。",
        },
        {
            "material_name_in_paper": "I2-doped TAPP−TFPP−COF",
            "status": "SYNTHESIZED",
            "evidence_section": "EXPERIMENTAL SECTION, Synthesis of the I2-Doped TAPP−TFPP−COF",
            "evidence_quote": Q2,
            "monomers": [
                {"name": "TAPP-TFPP-COF", "full_name": "activated TAPP-TFPP-COF (parent framework used as substrate)",
                 "amount": "10 mg", "molar_ratio": None, "smiles": None},
                {"name": "I2", "full_name": "molecular iodine (dopant)", "amount": "2 mL of 0.1 M solution in n-hexane",
                 "molar_ratio": None, "smiles": None},
            ],
            "conditions": {
                "solvents": [{"name": "n-hexane", "volume_or_ratio": "2 mL (0.1 M iodine solution)"}],
                "temperature": None,
                "time": {"value": 36, "unit": "h"},
                "catalyst": None,
                "method": "post-synthetic iodine doping: activated COF (10 mg) immersed in 0.1 M I2/n-hexane (2 mL) for 36 h, filtered, washed with n-hexane until the filtrate was colorless, dried in an oven at 80 °C overnight; black powder, isolated yield 95%",
            },
            "new_records": [{
                "cof_name": "I2-doped TAPP-TFPP-COF",
                "ligands": [
                    {"name": "TAPP-TFPP-COF", "amount": "10 mg", "molar_ratio": "NA", "smiles": None},
                    {"name": "I2", "amount": "2 mL of 0.1 M in n-hexane", "molar_ratio": "NA", "smiles": None},
                ],
                "conditions": {
                    "solvents": [{"name": "n-hexane", "volume_or_ratio": "2 mL (0.1 M iodine)"}],
                    "temperature": None, "time": {"value": 36, "unit": "h"}, "catalyst": None,
                    "method": "post-synthetic iodine doping (immersion 36 h in 0.1 M I2/n-hexane), dried 80 °C overnight; isolated yield 95%",
                },
                "why": "碘掺杂后修饰产物，库中既无母体 TAPP-TFPP-COF 也无掺杂条；后修饰条件（0.1 M I2/正己烷、36 h、95% 产率）本篇独立给出，需单独建档",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "high",
            "notes_zh": "后修饰（掺杂）步骤单独成条，不与母体 COF 合并：10 mg 活化 COF 浸入 2 mL 0.1 M 碘/正己烷 36 h，过滤后用正己烷洗至滤液无色，80 °C 烘箱过夜，产率 95%。掺杂温度论文未给（只给干燥温度 80 °C），故 temperature=null；催化剂量与摩尔比论文未给。",
        },
        {
            "material_name_in_paper": "TAPP−TFPP−COF film (nanometer-thick thin film)",
            "status": "CITED_ONLY",
            "evidence_section": "Abstract / Supporting Information contents (preparation of TAPP-TFPP-COF films; flow diagram for the preparation of TAPP-TFPP-COF thin films)",
            "evidence_quote": Q3,
            "monomers": [],
            "conditions": {
                "solvents": [], "temperature": None, "time": None, "catalyst": None,
                "method": "liquid-air interface growth strategy giving nanometer-thick films (only named in the abstract and in the SI contents list; no amounts, solvent, temperature or time in the text excerpt)",
            },
            "new_records": [],
            "share_recipe_with": [], "si_only": True, "confidence": "high",
            "notes_zh": "薄膜是与粉末不同的独立步骤，须单列。节选只在摘要一句与 SI 目录（'preparation of TAPP-TFPP-COF ﬁlms'、'ﬂow diagram for the preparation of TAPP-TFPP-COF thin ﬁlms'）点名，无任何投料/溶剂/温度/时间，故判 CITED_ONLY、si_only=true。需 SI 小节：'Preparation of TAPP-TFPP-COF films'（含 liquid-air interface 流程与 Figure S 中的 flow diagram）。",
        },
    ],
    "missed_zh": "薄膜（liquid-air interface 法）的制备细节全部在 SI 的 'Preparation of TAPP-TFPP-COF films' 与对应 flow diagram，节选无 si_excerpt；另 Zn-TAPP/Zn-TFPP 单体自身的合成（SI 'Synthesis of TNPP, TAPP, Zn-TAPP, TDPP, TFPP, and Zn-TFPP'）也仅在 SI，未作为 COF 材料计入。",
}
docs.append(d1)

# ------------------------------------------------------------------ paper 2
b = brief(SAFES[1]); t = b["paper_excerpt"]
Q = cut(t, "substantially improved total iodine capacity", "interaction between functionalized units and iodine.")
d2 = {
    "doi": b["doi"], "safe": SAFES[1],
    "paper_title_zh": "四硫富瓦烯基共价有机框架用于超高碘捕获",
    "review_paper": False,
    "materials": [
        {
            "material_name_in_paper": "JUC-561",
            "status": "CITED_ONLY",
            "evidence_section": "Conclusion (only naming the 3D TTF-COF); no experimental section in the paper excerpt",
            "evidence_quote": Q,
            "monomers": [],
            "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                          "method": "TTF-based COF (3D, JUC-561) obtained by solvothermal synthesis; no first-person preparation narrative, monomer amounts, solvent, temperature or time in the paper excerpt"},
            "new_records": [],
            "share_recipe_with": [], "si_only": True, "confidence": "high",
            "notes_zh": "节选（含 '===== experimental =====' 窗口）里没有任何 'Synthesis of JUC-561/JUC-560' 制备段，只有结论段一句点名其为本篇的 3D COF，按红线只能判 CITED_ONLY，条件全 null。摘要/引言另提到另一支 2D TTF-COF（JUC-560），该名字不在节选窗口内，未单列。需 SI 小节：'Experimental section — Synthesis of JUC-560 and JUC-561'（含 TMB/TTF-四醛投料、溶剂比例、催化剂、温度与时间）。",
        },
    ],
    "missed_zh": "Chem. Sci. 本文属 RSC 体例，全部制备在 ESI；brief 的 paper_excerpt 只截到摘要、部分引言与文末，si_excerpt 为空。JUC-560（2D）与 JUC-561（3D）两个 TTF-COF 的配方都在 SI 'Experimental section'，需要该小节才能补溶剂/温度/时间/投料。",
}
docs.append(d2)

# ------------------------------------------------------------------ paper 3
b = brief(SAFES[2]); t = b["paper_excerpt"]
Qgen = cut(t, "TetPB-\nCOFs were synthesized as light-yellow", "Figures S1, S5 and S9).")
QKM = cut(t, "crystalline kgm p-TetPB-COF-K", "(1208C) in n-")
Qo = cut(t, "TetPB-COFs with different topologies", "configuration.")
QM9 = cut(t, "However, it required at least 9 h to form", "faster than that of TetPB-COF-M.")


def tetpb(name, iso):
    return [{"name": name, "full_name": "A2B2 tetraphenylbenzene monomer, %s-substituted isomer (2 amino + 2 formyl groups)" % iso,
             "amount": None, "molar_ratio": None, "smiles": None}]


def cond3(solv, meth):
    return {
        "solvents": ([{"name": solv, "volume_or_ratio": None}] if solv else []),
        "temperature": ({"value": 120, "unit": "°C"} if solv else None),
        "time": None, "catalyst": None, "method": meth,
    }


d3 = {
    "doi": b["doi"], "safe": SAFES[2],
    "paper_title_zh": "二维亚胺共价有机框架的多晶型现象",
    "review_paper": False,
    "materials": [
        {
            "material_name_in_paper": "p-TetPB-COF-K",
            "status": "SYNTHESIZED",
            "evidence_section": "Results and Discussion, influence of solvent/temperature on the polymorph (kgm vs sql); detailed procedures in Supporting Information (Figures S1, S3, S4)",
            "evidence_quote": QKM,
            "monomers": tetpb("p-TetPB", "para"),
            "conditions": cond3("tetrahydrofuran (THF)",
                                "self-condensation of the A2B2 monomer p-TetPB in THF giving the kagome (kgm) topology; light-yellow powder, yield > 85%, crystalline already after ca. 1 h (time-resolved PXRD); monomer amount, catalyst and exact reaction time only in the SI"),
            "new_records": [{
                "cof_name": "p-TetPB-COF-K",
                "ligands": [{"name": "p-TetPB", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
                "conditions": cond3("tetrahydrofuran (THF)", "A2B2 self-condensation in THF, kgm topology, 120 °C, light-yellow powder (>85%)"),
                "why": "库中无 TetPB 系 A2B2 自缩聚异构体系列（kgm/sql 多晶型）记录，且单体 p-TetPB 为新单体",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "正文 Results and Discussion 明确写 kgm 型 p-TetPB-COF-K/m-TetPB-COF-K 在 THF 中 'from R.T. to 1208C' 都能得到（'1208C' 为 PDF 对 120 °C 的 OCR 讹写，按 120 °C 记述），另有 PXRD 时间序列给出 p-TetPB-COF-K 约 1 h 即结晶，故判 SYNTHESIZED（medium）。但节选没有 COF 的投料量、催化剂与确定反应时间（只有结晶出现时间，不等于反应时间），全部留 null。需 SI 小节：'Experimental section — synthesis of TetPB-COFs'（正文写明详程见 SI，Schemes S1–S3 与 Figures S1/S5/S9 对应三种溶剂体系）。单体 SMILES 白名单有 3 条 TetPB 异构体，但无法从节选确定 p/m/o 与具体 SMILES 的对应，故 smiles=null。",
        },
        {
            "material_name_in_paper": "p-TetPB-COF-M",
            "status": "SYNTHESIZED",
            "evidence_section": "Results and Discussion, solvent-controlled sql polymorph; detailed procedures in Supporting Information (Figures S1, S3)",
            "evidence_quote": QKM,
            "monomers": tetpb("p-TetPB", "para"),
            "conditions": cond3("n-butanol (n-BuOH)",
                                "self-condensation of p-TetPB in n-BuOH giving the monoclinic square (sql) topology, only at 120 °C; light-yellow powder, yield > 85%, ordered structure after at least 9 h; monomer amount and catalyst only in the SI"),
            "new_records": [{
                "cof_name": "p-TetPB-COF-M",
                "ligands": [{"name": "p-TetPB", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
                "conditions": cond3("n-butanol (n-BuOH)", "A2B2 self-condensation in n-BuOH, sql topology, 120 °C, light-yellow powder (>85%)"),
                "why": "库中无 TetPB 系 sql 多晶型（-M 系列）记录，与 kgm 同分异构需分开建档",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "同一句逐字给出 sql 型 p-TetPB-COF-M/m-TetPB-COF-M 只能在 120 °C 的 n-BuOH 中得到（低于 80 °C 只得到寡聚物/无定形聚合物），判 SYNTHESIZED（medium）。投料量、催化剂、反应时间节选未给，留 null；'at least 9 h' 是 PXRD 观察到有序结构的时间，不当作反应时间。需 SI：'Experimental section — synthesis of TetPB-COFs'（n-BuOH 体系对应的 Figures S1 与 S3）。",
        },
        {
            "material_name_in_paper": "m-TetPB-COF-K",
            "status": "SYNTHESIZED",
            "evidence_section": "Results and Discussion, kgm polymorph from the meta isomer; detailed procedures in Supporting Information (Figures S5, S7)",
            "evidence_quote": QKM,
            "monomers": tetpb("m-TetPB", "meta"),
            "conditions": cond3("tetrahydrofuran (THF)",
                                "self-condensation of the A2B2 monomer m-TetPB in THF giving the kagome (kgm) topology; crystalline after ca. 3 h (time-resolved PXRD), light-yellow powder, yield > 85%; monomer amount and catalyst only in the SI"),
            "new_records": [{
                "cof_name": "m-TetPB-COF-K",
                "ligands": [{"name": "m-TetPB", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
                "conditions": cond3("tetrahydrofuran (THF)", "A2B2 self-condensation in THF, kgm topology, 120 °C, light-yellow powder (>85%)"),
                "why": "库中无 m-TetPB 单体及其 kgm 型自缩聚 COF 记录",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "与 p-TetPB-COF-K 同一句正文叙述（THF、R.T.–120 °C、kgm），另有 PXRD 时间序列指出 m-TetPB-COF-K 约 3 h 结晶，判 SYNTHESIZED（medium）。投料量/催化剂/反应时间节选未给，留 null。需 SI：'Experimental section — synthesis of TetPB-COFs'（meta 体系对应 Figures S5 与 S7）。",
        },
        {
            "material_name_in_paper": "m-TetPB-COF-M",
            "status": "SYNTHESIZED",
            "evidence_section": "Results and Discussion, sql polymorph from the meta isomer; detailed procedures in Supporting Information (Figures S5, S7)",
            "evidence_quote": QKM,
            "monomers": tetpb("m-TetPB", "meta"),
            "conditions": cond3("n-butanol (n-BuOH)",
                                "self-condensation of m-TetPB in n-BuOH giving the monoclinic square (sql) topology, only at 120 °C; light-yellow powder, yield > 85%, ordered structure after at least 9 h; monomer amount and catalyst only in the SI"),
            "new_records": [{
                "cof_name": "m-TetPB-COF-M",
                "ligands": [{"name": "m-TetPB", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
                "conditions": cond3("n-butanol (n-BuOH)", "A2B2 self-condensation in n-BuOH, sql topology, 120 °C, light-yellow powder (>85%)"),
                "why": "库中无 m-TetPB 单体的 sql 型自缩聚 COF 记录",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "同一逐字句给出 m-TetPB-COF-M 在 n-BuOH / 120 °C 才形成 sql 拓扑，判 SYNTHESIZED（medium）；投料量、催化剂、反应时间留 null。需 SI：'Experimental section — synthesis of TetPB-COFs'（meta/n-BuOH 体系，Figures S5）。",
        },
        {
            "material_name_in_paper": "o-TetPB-COF",
            "status": "SYNTHESIZED",
            "evidence_section": "Results and Discussion + Conclusion (sole sql product of the ortho isomer); detailed procedures in Supporting Information (Figures S9, S10)",
            "evidence_quote": Qo,
            "monomers": tetpb("o-TetPB", "ortho"),
            "conditions": cond3(None,
                                "self-condensation of the ortho A2B2 monomer o-TetPB giving only the sql topology irrespective of solvent; light-yellow powder, yield > 85%, not obtainable at low temperature; reaction solvent, monomer amount, temperature and time not stated in the excerpt (only in the SI)"),
            "new_records": [{
                "cof_name": "o-TetPB-COF",
                "ligands": [{"name": "o-TetPB", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
                "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                               "method": "A2B2 self-condensation of o-TetPB, sql topology only, light-yellow powder (>85%); solvent/temperature not stated in the excerpt"},
                "why": "库中无 o-TetPB 单体及其唯一 sql 产物的记录",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "正文与结论都写明 'sql o-TetPB-COF was the sole product of o-TetPB'（不随溶剂改变拓扑），且低温得不到（Figure S10），判 SYNTHESIZED（medium）。但节选没有给出 o-TetPB-COF 的具体反应溶剂（只泛提 'various organic solvents such as dioxane, THF, n-BuOH, DCM'）、投料量、温度数值与时间，故 solvents/temperature/time 全 null。需 SI：'Experimental section — synthesis of TetPB-COFs'（ortho 体系对应 Figures S9/S10）。",
        },
    ],
    "missed_zh": "五种 TetPB-COF 异构体的 COF 级投料量/催化剂（应为酸）/确定反应时间均只在 SI，节选只有溶剂与温度叙述；三种单体 p-/m-/o-TetPB 的合成亦在 SI（Schemes S1–S3、Figures S34–S51），未作为 COF 材料计入。",
}
# 说明 K/M 四条引文末尾被图注插入截断
for _m in d3["materials"][:4]:
    _m["notes_zh"] += (" 引文末尾的 'in n-' 是被 Figure 3 图注插入处截断（原句为 'in n-BuOH.'；同一节选内图注亦写 'p-TetPB-COF-M synthesized in n-BuOH'），故 M 系列的溶剂仍按 n-BuOH 记，但引文照抄未补字。")
docs.append(d3)

# ------------------------------------------------------------------ paper 4
b = brief(SAFES[3]); t = b["paper_excerpt"]
Q4a = cut(t, "First-principles", "0.96 and 1.18 eV, respectively.")
Q4b = cut(t, "Interestingly, expanding the π-", "band structures, respectively.")
Q4c = cut(t, "Remarkably, we show that replacing Zn", "topological insulating phase.")


def prop(name, quote, note):
    return {
        "material_name_in_paper": name,
        "status": "CITED_ONLY",
        "evidence_section": "Abstract / first-principles (DFT) results — purely computational design, no experimental section",
        "evidence_quote": quote,
        "monomers": [],
        "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                       "method": "hypothetical single-layer pentagonal (Cairo tiling, mcm net) framework studied only by DFT; never synthesized in this paper"},
        "new_records": [], "share_recipe_with": [], "si_only": False, "confidence": "high",
        "notes_zh": note,
    }


d4 = {
    "doi": b["doi"], "safe": SAFES[3],
    "paper_title_zh": "单层五边形共价有机框架中的拓扑绝缘相：用金属酞菁进行网状设计",
    "review_paper": False,
    "materials": [
        prop("mcm-ZnPc-1", Q4a, "纯理论（DFT）论文，mcm-ZnPc-1 仅为设计/计算出的假设结构，无任何投料、溶剂、温度、时间的制备段，故判 CITED_ONLY、条件全 null；单列为独立拓扑成员（V4 = ZnPc，最短连接体）。"),
        prop("mcm-ZnPc-2", Q4a, "同上：DFT 预测的平凡绝缘体（带隙 1.18 eV），论文自述 'paving the way for their experimental realization'，从未合成，判 CITED_ONLY、条件 null。"),
        prop("mcm-ZnPc-3", Q4b, "mcm-ZnPc-3 由 mcm-ZnPc-2 扩展 π 共轭得到，同样只是计算结果，无制备叙述，判 CITED_ONLY、条件 null。"),
        prop("mcm-ZnPc-3N", Q4b, "把 CH 换成 N 的 mcm-ZnPc-3N 被预测为 Z2 拓扑绝缘体，纯计算，无制备段，判 CITED_ONLY、条件 null。"),
        prop("mcm-CdPc-3N", Q4c, "以 CdPc 替换 ZnPc 的计算变体（SOC 加大带隙至约 2 meV），仍属假设结构，判 CITED_ONLY、条件 null。"),
        prop("mcm-HgPc-3N", Q4c, "以 HgPc 替换的计算变体，需 6–7% 双轴应变才进入拓扑绝缘相，纯理论，判 CITED_ONLY、条件 null。"),
    ],
    "missed_zh": "本篇是纯第一性原理（DFT/AIMD）论文，没有任何实验制备段，也无 SI 制备信息可补；若要落库，只能作为'理论预测结构'标记，不能给合成条件。 monomers（ZnPc/nitrile 连接体）白名单虽有 SMILES，但节选未给出这些假设骨架的具体前体投料，故未填。",
}
docs.append(d4)

# ------------------------------------------------------------------ paper 5
b = brief(SAFES[4]); t = b["paper_excerpt"]
Q5a = cut(t, "Synthesis and Characterization of COFs. In this work", "as building blocks")
Q5b = cut(t, "In\naddition, two additional dioxin-linked COFs", "(Figures S45 and S46).")
Q5c = cut(t, "To verify the concept of synergistic catalysis", "control catalysts for CO2RR and\nHER.")

no_cond5 = {"solvents": [], "temperature": None, "time": None, "catalyst": None,
            "method": "dioxin linkage formed by nucleophilic aromatic substitution (SNAr) between a hexadecafluorophthalocyanine and an octahydroxyphthalocyanine under typical solvothermal conditions; no amounts, solvent, temperature or time in the paper excerpt (recipe only in the SI)"}


def cit5(name, quote, mono, note):
    return {
        "material_name_in_paper": name, "status": "CITED_ONLY",
        "evidence_section": "Results and Discussion, Synthesis and Characterization of COFs (design/monomer statement only; no 'Synthesis of' procedure in the paper excerpt)",
        "evidence_quote": quote, "monomers": mono,
        "conditions": dict(no_cond5), "new_records": [], "share_recipe_with": [],
        "si_only": True, "confidence": "high", "notes_zh": note,
    }


d5 = {
    "doi": b["doi"], "safe": SAFES[4],
    "paper_title_zh": "稳定的双金属聚酞菁共价有机框架作为优异电催化剂",
    "review_paper": False,
    "materials": [
        cit5("CuPcF8-CoPc-COF", Q5a,
             [{"name": "CuPcF16", "full_name": "copper(II) 1,2,3,4,8,9,10,11,15,16,17,18,22,23,24,25-hexadecafluoro-29H,31H-phthalocyanine",
               "amount": None, "molar_ratio": None, "smiles": SM_CUPCF16},
              {"name": "CoPc[OH]8", "full_name": "cobalt(II) 2,3,9,10,16,17,23,24-octahydroxylphthalocyanine",
               "amount": None, "molar_ratio": None, "smiles": SM_COPCOH8}],
             "正文此段只到 'as building blocks' 就被节选截断（原文接 'via the nucleophilic aromatic substitution...'），全篇没有任何 'Synthesis of CuPcF8-CoPc-COF' 制备段，投料/溶剂/温度/时间一概没有，按红线判 CITED_ONLY、条件全 null。Figure 1 图注只写 'under typical solvothermal conditions'。需 SI 小节：'Materials and Synthesis / Synthesis of CuPcF8-CoPc-COF'（含 CuPcF16 与 CoPc[OH]8 用量、溶剂、碱、温度、时间）。"),
        cit5("CuPcF8-CoNPc-COF", Q5a,
             [{"name": "CuPcF16", "full_name": "copper(II) 1,2,3,4,8,9,10,11,15,16,17,18,22,23,24,25-hexadecafluoro-29H,31H-phthalocyanine",
               "amount": None, "molar_ratio": None, "smiles": SM_CUPCF16},
              {"name": "CoNPc[OH]8", "full_name": "cobalt(II) 3,4,12,13,21,22,30,31-octahydroxylnaphthalocyanine",
               "amount": None, "molar_ratio": None, "smiles": SM_CONPCOH8}],
             "与上一材料同一句设计叙述，CoNPc[OH]8 为萘酞菁八羟基单体；无制备段，判 CITED_ONLY、条件全 null。需 SI：'Synthesis of CuPcF8-CoNPc-COF'（投料、溶剂、温度、时间）。"),
        cit5("NiPcF8-NiPc-COF", Q5b, [],
             "对照实验 COF，正文只一句 'were also synthesized as control experiments (Figures S45 and S46)'，无单体用量/溶剂/温度/时间，判 CITED_ONLY、si_only=true。需 SI：'Synthesis of NiPcF8-NiPc-COF'（与 NiPcF8-NiNPc-COF 同段的 typical procedure）。"),
        cit5("NiPcF8-NiNPc-COF", Q5b, [],
             "同上同一句对照实验叙述，无制备细节，判 CITED_ONLY、条件 null。需 SI：'Synthesis of NiPcF8-NiNPc-COF'。"),
        cit5("CuPcF8-CuNPc-COF", Q5c, [],
             "单金属对照 COF，正文只写 'were synthesized and employed as control catalysts'，条件全缺，判 CITED_ONLY。需 SI：'Synthesis of CuPcF8-CuNPc-COF'（Figure S53 对应小节）。"),
        cit5("CoPcF8-CoNPc-COF", Q5c, [],
             "单金属对照 COF（与双金属 CuPcF8-CoNPc-COF 不同材料），正文仅一句 'were synthesized'，判 CITED_ONLY、条件 null。需 SI：'Synthesis of CoPcF8-CoNPc-COF'（Figure S54）。"),
        cit5("CuPcF8-H2NPc-COF", Q5c, [],
             "单金属（无金属萘酞菁）对照 COF，正文仅一句 'were synthesized'，判 CITED_ONLY、条件 null。需 SI：'Synthesis of CuPcF8-H2NPc-COF'（Figure S55）。"),
        cit5("H2PcF8-CoNPc-COF", Q5c, [],
             "单金属（无金属酞菁八氟）对照 COF，正文仅一句 'were synthesized'，判 CITED_ONLY、条件 null。需 SI：'Synthesis of H2PcF8-CoNPc-COF'（Figure S56；该单体 H2PcF8 不在单体白名单内）。"),
    ],
    "missed_zh": "本篇全部 COF 的制备都在 SI（'Materials and Synthesis'），节选只截到设计段落且句子被 'nucleophilic aromatic subs' 处截断，si_excerpt 为空；八种 COF（2 个双金属主材料 + 6 个对照）的投料、溶剂（应为喹啉/NMP 类）、碱与温度时间均需 SI 才能补。",
}
docs.append(d5)

# ------------------------------------------------------------------ paper 6
b = brief(SAFES[5]); t = b["paper_excerpt"]
Q6a = cut(t, "In this work, we employed nickel(II)", "for 1 week.")
Q6b = cut(t, "By virtue of the neatly", "for pellet and ﬁlm samples, respectively.")
Q6c = cut(t, "Figure 3. (a) Field-dependent Hall resistance", "(red curve).")

cond6 = {
    "solvents": [], "temperature": None, "time": None, "catalyst": None,
    "method": "nucleophilic aromatic substitution (SNAr) between the octaamino-phthalocyanine and the hexadecafluorophthalocyanine (C4 + C4); precipitates centrifuged, Soxhlet-rinsed with organic solvents for 1 week, vacuum-dried for 24 h; black powder (reaction solvent/temperature/time not stated in the excerpt)",
}

d6 = {
    "doi": b["doi"], "safe": SAFES[5],
    "paper_title_zh": "具有高电导率的哌嗪连接共价有机框架",
    "review_paper": False,
    "materials": [
        {
            "material_name_in_paper": "NiPc-NH-CoPcF8 COF",
            "status": "SYNTHESIZED",
            "evidence_section": "Main text (Communication), paragraph after the design of M1Pc-NH-M2PcF8 COFs (Figure 1a) — first-person preparation narrative; full procedure in SI ('materials and synthesis')",
            "evidence_quote": Q6a,
            "monomers": [
                {"name": "NiPc[NH2]8", "full_name": "nickel(II) 2,3,9,10,16,17,23,24-octakis(amino)phthalocyanine",
                 "amount": None, "molar_ratio": None, "smiles": SM_NIPCNH2_8},
                {"name": "CoPcF16", "full_name": "cobalt(II) 1,2,3,4,8,9,10,11,15,16,17,18,22,23,24,25-hexadecafluorophthalocyanine (MPcF16, M = Co)",
                 "amount": None, "molar_ratio": None, "smiles": SM_COPCF16},
            ],
            "conditions": dict(cond6),
            "new_records": [{
                "cof_name": "NiPc-NH-CoPcF8",
                "ligands": [
                    {"name": "NiPc[NH2]8", "amount": "NA", "molar_ratio": "NA", "smiles": SM_NIPCNH2_8},
                    {"name": "CoPcF16", "amount": "NA", "molar_ratio": "NA", "smiles": SM_COPCF16},
                ],
                "conditions": dict(cond6),
                "why": "库中无哌嗪（piperazine）连接的酞菁-酞菁 COF 记录；本篇给出单体对、SNAr 成键方式、Soxhlet 1 周与真空 24 h 后处理与 78% 产率，但反应溶剂/温度/时间只在 SI",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "正文有第一人称制备叙述：以 NiPc[NH2]8 与 MPcF16（M = Co 或 Cu）为构筑单元经亲核取代（SNAr）成哌嗪键，离心收集沉淀、Soxhlet 有机溶剂洗 1 周、真空干燥 24 h，得黑色粉末、产率 78%（Cu 版 81%），故判 SYNTHESIZED，但 confidence=medium：节选中没有反应溶剂、温度与时间的任何数值，也没有单体用量（单位 mmol/mg 全无），这些一律留 null。两个单体 SMILES 均取自单体白名单（第 3 条 NiPc[NH2]8、第 1 条 CoPcF16）。需 SI 小节：'Materials and synthesis — Synthesis of NiPc-NH-CoPcF8 COF'（投料量、溶剂/碱、温度、时间）。",
        },
        {
            "material_name_in_paper": "NiPc-NH-CuPcF8 COF",
            "status": "SYNTHESIZED",
            "evidence_section": "Main text (Communication), same paragraph (M1Pc-NH-M2PcF8 COFs, M1 = Ni, M2 = Cu); full procedure in SI ('materials and synthesis')",
            "evidence_quote": Q6a,
            "monomers": [
                {"name": "NiPc[NH2]8", "full_name": "nickel(II) 2,3,9,10,16,17,23,24-octakis(amino)phthalocyanine",
                 "amount": None, "molar_ratio": None, "smiles": SM_NIPCNH2_8},
                {"name": "CuPcF16", "full_name": "copper(II) 1,2,3,4,8,9,10,11,15,16,17,18,22,23,24,25-hexadecafluorophthalocyanine (MPcF16, M = Cu)",
                 "amount": None, "molar_ratio": None, "smiles": SM_CUPCF16},
            ],
            "conditions": dict(cond6),
            "new_records": [{
                "cof_name": "NiPc-NH-CuPcF8",
                "ligands": [
                    {"name": "NiPc[NH2]8", "amount": "NA", "molar_ratio": "NA", "smiles": SM_NIPCNH2_8},
                    {"name": "CuPcF16", "amount": "NA", "molar_ratio": "NA", "smiles": SM_CUPCF16},
                ],
                "conditions": dict(cond6),
                "why": "库中无 Ni-Cu 双金属哌嗪连接 COF 记录；本篇同一段给出该材料的 SNAr 成键、后处理与 81% 产率，条件细节待 SI",
            }],
            "share_recipe_with": [], "si_only": False, "confidence": "medium",
            "notes_zh": "与 NiPc-NH-CoPcF8 同段制备叙述（同一 C4+C4 SNAr 体系，仅 MPcF16 的金属由 Co 换成 Cu），产率 81%；按不同材料分别成条，但反应溶剂/温度/时间与投料量节选均未给，全留 null，share_recipe_with 未填（原文未明说两者同法同条件）。需 SI 小节：'Materials and synthesis — Synthesis of NiPc-NH-CuPcF8 COF'。",
        },
        {
            "material_name_in_paper": "iodine-doped NiPc-NH-CoPcF8",
            "status": "CITED_ONLY",
            "evidence_section": "Figure 3b caption (EPR of pristine and iodine-doped NiPc-NH-CoPcF8); no preparation paragraph in the excerpt",
            "evidence_quote": Q6c,
            "monomers": [],
            "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                           "method": "iodine doping of NiPc-NH-CoPcF8 (only mentioned in the EPR figure caption); no reagent amount, solvent, temperature or time in the excerpt"},
            "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "medium",
            "notes_zh": "碘掺杂是独立的后修饰步骤，按规则单列；但节选只在 Figure 3b 图注出现 'iodine-doped NiPc-NH-CoPcF8'，没有掺杂段（浓度、溶剂、时间、温度全无），故 CITED_ONLY、si_only=true。需 SI 小节：'Iodine doping of NiPc-NH-CoPcF8'（在 'Materials and synthesis' 内）。",
        },
        {
            "material_name_in_paper": "NiPc-NH-CoPcF8 film (film sample for conductivity)",
            "status": "CITED_ONLY",
            "evidence_section": "Abstract (conductivity of pellet vs film samples); film preparation not described in the excerpt",
            "evidence_quote": Q6b,
            "monomers": [],
            "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                           "method": "films of NiPc-NH-CoPcF8 used for conductivity/FET measurements (12.7 S m-1); growth procedure not in the excerpt"},
            "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "medium",
            "notes_zh": "薄膜与压片是不同样品形态（论文分别给出 2.72 与 12.7 S m−1），按规则单列；但节选只有摘要一句与 FET 图注，薄膜制备（界面生长/滴涂等）不在节选中，判 CITED_ONLY、条件全 null。需 SI 小节：'Preparation of NiPc-NH-CoPcF8 films'（含膜生长条件与器件制备）。",
        },
    ],
    "missed_zh": "两个母体 COF 的反应溶剂、碱/催化剂、温度、时间与单体投料量都只在 SI 的 'Materials and synthesis'，节选只给单体名称、Soxhlet/真空后处理与产率（78%/81%）；碘掺杂与薄膜制备亦无节选证据。",
}
docs.append(d6)

# ------------------------------------------------------------------ write + self-check
def chunks(s, n=24):
    return [s[i:i + n] for i in range(0, len(s), n)]

report = []
for d in docs:
    safe = d["safe"]
    ex = brief(safe)["paper_excerpt"]
    for m in d["materials"]:
        q = m["evidence_quote"]
        assert q in ex, "%s / %s quote NOT verbatim" % (safe, m["material_name_in_paper"])
        ck = chunks(q)
        cov = sum(1 for c in ck if c in ex) / float(len(ck))
        assert cov >= 0.8, "%s coverage %.2f" % (safe, cov)
        assert q[:40] in ex
    p = os.path.join(OUT, safe)
    os.makedirs(p, exist_ok=True)
    with open(os.path.join(p, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    nsyn = sum(1 for m in d["materials"] if m["status"] == "SYNTHESIZED")
    report.append((safe, len(d["materials"]), nsyn))

for r in report:
    print("%-30s materials=%d SYNTHESIZED=%d" % r)
