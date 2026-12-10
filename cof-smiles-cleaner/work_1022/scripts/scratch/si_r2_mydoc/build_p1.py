# -*- coding: utf-8 -*-
"""One-shot build for 10.1021_acs.chemmater.6b01954 (my doc 1 of 5)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper import grab, dump

TXT = 'text/10.1021_acs.chemmater.6b01954.txt'
SI = 'si_text/10.1021_acs.chemmater.6b01954.txt'
RT = {"value": "room temperature", "unit": None}

def M(name, status, sec, quote, mon, cond, share, notes, si_only=False):
    return {"material_name_in_paper": name, "status": status,
            "evidence_section": sec, "evidence_quote": quote,
            "monomers": mon, "conditions": cond, "share_recipe_with": share,
            "si_only": si_only, "confidence": "high", "notes_zh": notes}

mats = []

mats.append(M(
    "COF-LZU1 (SSA)", "SYNTHESIZED",
    "Experimental Section, Synthetic Procedure (typical procedure, exemplified by COF-LZU1)",
    grab(TXT,
         "A 10 mL glass vial was charged with 1,3,5-triformylbenzene (TFB) (32 mg, 0.2 mmol), p-phenylenediamine (PDA) (32 mg, 0.3 mmol), and dioxane (2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a yellow powder with 84% isolated yield and a molecular formula"),
    [{"name": "TFB", "full_name": "1,3,5-triformylbenzene", "amount": "32 mg, 0.2 mmol", "molar_ratio": None},
     {"name": "PDA", "full_name": "p-phenylenediamine", "amount": "32 mg, 0.3 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "dioxane", "volume_or_ratio": "2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (3 M)", "amount": "0.4 mL"},
     "method": "room-temperature batch solution-suspension approach (SSA), sealed 10 mL vial, sonicated 10 min; activated in methanol and dried 120 °C vacuum 12 h"},
    [],
    "正文实验段给出完整逐字配方（TFB+PDA，二氧六环，3 M 醋酸，RT 3 天），判 SYNTHESIZED；上轮 CITED_ONLY 的依据已被正文典型操作推翻。"))

mats.append(M(
    "COF-LZU1 (FS)", "SYNTHESIZED",
    "Experimental Section, Synthesis of COF-LZU1 using a continuous flow system",
    grab(TXT,
         "stock solutions of TFB (0.17 M) and PDA (0.25 M) were prepared",
         "dried at 120 °C under vacuum for 12 h to give a yellow powder with 76% isolated yield"),
    [{"name": "TFB", "full_name": "1,3,5-triformylbenzene", "amount": "0.17 M stock solution", "molar_ratio": None},
     {"name": "PDA", "full_name": "p-phenylenediamine", "amount": "0.25 M stock solution", "molar_ratio": None}],
    {"solvents": [{"name": "dioxane/3 M acetic acid", "volume_or_ratio": "5:1 v/v, 0.7 mL (stock solvent)"}],
     "temperature": RT,
     "time": {"value": 11, "unit": "s (residence time)"},
     "catalyst": {"name": "acetic acid (3 M, in dioxane 5:1 v/v)", "amount": None},
     "method": "continuous flow synthesis, T-micromixer + 10 cm PTFE tube (0.3 mm i.d.), both streams 20 uL/min, RT"},
    [],
    "流动合成与 SSA 批次是不同方法/不同产物条目，按规则单独成条不合并。"))

mats.append(M(
    "TpPa-1 (SSA)", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of TpPa-1 using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-triformylphloroglucinol (TFP) (42 mg, 0.2 mmol) and dioxane (1 mL).",
         "dried at 120 °C under vacuum for 12 h to give a red powder with 80% isolated yield and a molecular formula"),
    [{"name": "TFP", "full_name": "1,3,5-triformylphloroglucinol", "amount": "42 mg, 0.2 mmol", "molar_ratio": None},
     {"name": "PDA", "full_name": "p-phenylenediamine", "amount": "32 mg, 0.3 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "dioxane", "volume_or_ratio": "1 mL (TFP dispersion) + 1 mL (PDA solution)"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (3 M)", "amount": "0.35 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    [],
    "SI 找到完整制备段（正文只写参照典型方法），上轮 CITED_ONLY 改判 SYNTHESIZED。"))

mats.append(M(
    "N3-COF (SSA)", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of N3-COF using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)triazine (TFPT) (33 mg, 0.08 mmol) and 1,2-dichlorobenzene/ethanol (2:3 v/v, 2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a yellow powder with 85% isolated yield and a molecular formula"),
    [{"name": "TFPT", "full_name": "1,3,5-tris(4-formyl-phenyl)triazine", "amount": "33 mg, 0.08 mmol", "molar_ratio": None},
     {"name": "hydrazine (HZ)", "full_name": "hydrazine hydrate (NH2NH2·H2O)", "amount": "6.5 uL, 0.12 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "1,2-dichlorobenzene/ethanol", "volume_or_ratio": "2:3 v/v, 2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min + 10-20 s, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    ["TFPB-HZ"],
    "SI 给出 azine 链接 N3-COF 全配方；与 TFPB-HZ 条件完全一致故互为同法。"))

mats.append(M(
    "TFPB-HZ", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of TFPB-HZ using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)benzene (TFPB) (33 mg, 0.08 mmol) and 1,2-dichlorobenzene/ethanol (2:3 v/v, 2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a pale yellow powder with 82% isolated yield and a molecular formula"),
    [{"name": "TFPB", "full_name": "1,3,5-tris(4-formyl-phenyl)benzene", "amount": "33 mg, 0.08 mmol", "molar_ratio": None},
     {"name": "hydrazine (HZ)", "full_name": "hydrazine hydrate (NH2NH2·H2O)", "amount": "6.5 uL, 0.12 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "1,2-dichlorobenzene/ethanol", "volume_or_ratio": "2:3 v/v, 2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min + 10-20 s, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    ["N3-COF (SSA)"],
    "组合筛选研究材料，SI 内有独立逐字制备段（正文仅图 3 出现），上轮拿不到条件，本轮补全。"))

mats.append(M(
    "TFB-HZ", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of TFB-HZ using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-triformylbenzene (TFB) (16 mg, 0.1 mmol) and mesitylene/dioxane (1:1 v/v, 2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a red powder with 78% isolated yield and a molecular formula"),
    [{"name": "TFB", "full_name": "1,3,5-triformylbenzene", "amount": "16 mg, 0.1 mmol", "molar_ratio": None},
     {"name": "hydrazine (HZ)", "full_name": "hydrazine hydrate (NH2NH2·H2O)", "amount": "8 uL, 0.15 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "mesitylene/dioxane", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min + 10-20 s, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    [],
    "SI 组合筛选段落中逐字制备段；溶剂与 TFP-HZ 不同（mesitylene/dioxane vs mesitylene/ethanol），故不合并。"))

mats.append(M(
    "TFP-HZ", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of TFP-HZ using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-triformylphloroglucinol (TFP) (21 mg, 0.1 mmol) and mesitylene/ethanol (1:1 v/v, 2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a red powder with 80% isolated yield and a molecular formula"),
    [{"name": "TFP", "full_name": "1,3,5-triformylphloroglucinol", "amount": "21 mg, 0.1 mmol", "molar_ratio": None},
     {"name": "hydrazine (HZ)", "full_name": "hydrazine hydrate (NH2NH2·H2O)", "amount": "8 uL, 0.15 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "mesitylene/ethanol", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min + 10-20 s, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    [],
    "SI 逐字制备段；制备细节仅见于 SI（正文只在组合筛选讨论中点名）。"))

mats.append(M(
    "NUS-14 (SSA)", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of NUS-14 using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)triazine (TFPT) (17 mg, 0.04 mmol), p-phenylenediamine (PDA) (6.5 mg, 0.06 mmol) and mesitylene/ethanol (1:1 v/v, 2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a yellow powder with 82% isolated yield and a molecular formula"),
    [{"name": "TFPT", "full_name": "1,3,5-tris(4-formyl-phenyl)triazine", "amount": "17 mg, 0.04 mmol", "molar_ratio": None},
     {"name": "PDA", "full_name": "p-phenylenediamine", "amount": "6.5 mg, 0.06 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "mesitylene/ethanol", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (3 M)", "amount": "0.2 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    ["NUS-15 (SSA)"],
    "新 COF 正文只点名（see Supporting Information for details），SI 有全配方，改判 SYNTHESIZED。"))

mats.append(M(
    "NUS-15 (SSA)", "SYNTHESIZED",
    "Supporting Information, Experimental Details, Synthesis of NUS-15 using room temperature solution-dispersion approach",
    grab(SI,
         "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)benzene (TFPB) (17 mg, 0.04 mmol), p-phenylenediamine (PDA) (6.5 mg, 0.06 mmol) and mesitylene/ethanol (1:1 v/v, 2 mL).",
         "dried at 120 °C under vacuum for 12 h to give a yellow powder with 86% isolated yield and a molecular formula"),
    [{"name": "TFPB", "full_name": "1,3,5-tris(4-formyl-phenyl)benzene", "amount": "17 mg, 0.04 mmol", "molar_ratio": None},
     {"name": "PDA", "full_name": "p-phenylenediamine", "amount": "6.5 mg, 0.06 mmol", "molar_ratio": None}],
    {"solvents": [{"name": "mesitylene/ethanol", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     "temperature": RT,
     "time": {"value": 3, "unit": "days"},
     "catalyst": {"name": "acetic acid (3 M)", "amount": "0.2 mL"},
     "method": "room-temperature solution-dispersion (sonicated 10 min, sealed vial); activated in methanol and dried 120 °C vacuum 12 h"},
    ["NUS-14 (SSA)"],
    "SI 全配方；与 NUS-14 溶剂/催化/温度/时间完全一致，互为同法。"))

obj = {
    "doi": "10.1021/acs.chemmater.6b01954",
    "safe": "10.1021_acs.chemmater.6b01954",
    "paper_title_zh": "室温批次与连续流合成水稳定共价有机框架（COF）",
    "review_paper": False,
    "materials": mats,
    "missed_zh": "全部 9 种材料（含 6 种上轮无条件的）现均有逐字制备段；单体投料摩尔比论文未写明，留 null。TFP、TFPB、TFPT 三醛单体按正文 Materials 段是依文献自行合成，本轮未单列为材料。COF-1/COF-5 仅出现在参考文献标题中，未提取。"
}
dump("10.1021_acs.chemmater.6b01954", obj)
