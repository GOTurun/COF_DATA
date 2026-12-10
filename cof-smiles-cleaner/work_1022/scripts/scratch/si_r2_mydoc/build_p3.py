# -*- coding: utf-8 -*-
"""One-shot build for 10.1021_acs.iecr.9b04193 (my doc 3 of 5)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper import grab, dump

TXT = 'text/10.1021_acs.iecr.9b04193.txt'
SI = 'si_text/10.1021_acs.iecr.9b04193.txt'

mats = []

mats.append({
    "material_name_in_paper": "COF-Tz-OH",
    "status": "SYNTHESIZED",
    "evidence_section": "2. EXPERIMENTAL SECTION, 2.1. Synthesis of COF-Tz-OH",
    "evidence_quote": grab(TXT,
        "A Pyrex tube measuring o.d. × i.d. = 10 × 8 mm2 was charged with TAPT (30.66 mg, 0.087 mmol) and 2,3-DHTA (21.67 mg, 0.13 mmol)",
        "a red powder in 80% (30 mg) isolated yield."),
    "monomers": [
        {"name": "TAPT", "full_name": "1,3,5-tris-(4-aminophenyl)triazine", "amount": "30.66 mg, 0.087 mmol", "molar_ratio": None},
        {"name": "2,3-DHTA", "full_name": "2,3-dihydroxyterephthalaldehyde", "amount": "21.67 mg, 0.13 mmol", "molar_ratio": None}],
    "conditions": {
        "solvents": [{"name": "mesitylene", "volume_or_ratio": "1.7 mL"},
                     {"name": "dioxane", "volume_or_ratio": "0.3 mL"}],
        "temperature": {"value": 120, "unit": "°C"},
        "time": {"value": 3, "unit": "days"},
        "catalyst": {"name": "6 M aqueous acetic acid", "amount": "0.2 mL"},
        "method": "solvothermal imine condensation, sonicated 10 min, frozen at 77 K (liquid N2), three freeze-pump-thaw cycles, sealed Pyrex tube, washed/thimble-immersed in anhydrous THF, solvent removed under vacuum at 80 °C"},
    "share_recipe_with": [],
    "si_only": False,
    "confidence": "high",
    "notes_zh": "正文实验段就有完整逐字配方（上轮已判 SYNTHESIZED），本轮用 SI 补充确认单体 TAPT/2,3-DHTA 的自制路线。"})

mats.append({
    "material_name_in_paper": "COF-Tz",
    "status": "SYNTHESIZED",
    "evidence_section": "Supporting Information, 1. Experimental section, Scheme S3 (preparation of control COF-Tz)",
    "evidence_quote": grab(SI,
        "The COF-Tz was synthesized by Schiff base condensation reaction.",
        "afford the desired COF-Tz as a yellow powder in 84% isolated yield."),
    "monomers": [
        {"name": "1,3,5-tris-(4-aminophenyl)triazine", "full_name": "1,3,5-tris-(4-aminophenyl)triazine (TAPT)", "amount": "709 mg, 2 mmol", "molar_ratio": None},
        {"name": "terephthaldehyde", "full_name": "terephthaldehyde", "amount": "402 mg, 3 mmol", "molar_ratio": None}],
    "conditions": {
        "solvents": [{"name": "anhydrous DMF", "volume_or_ratio": "15 mL"}],
        "temperature": {"value": "reflux (DMF)", "unit": None},
        "time": {"value": 12, "unit": "h"},
        "catalyst": {"name": None, "amount": None},
        "method": "Schiff base condensation under N2 in two-neck flask with reflux condenser, then washed with DMF/ethanol and Soxhlet extraction with methanol 48 h, dried under vacuum at 80 °C"},
    "share_recipe_with": [],
    "si_only": False,
    "confidence": "high",
    "notes_zh": "对照样 COF-Tz 的制备段只在 SI（正文结果讨论点名），上轮无 SI 判 CITED_ONLY，现改判 SYNTHESIZED；未给催化酸，catalyst 留 null。"})

mats.append({
    "material_name_in_paper": "COF-OH",
    "status": "SYNTHESIZED",
    "evidence_section": "Supporting Information, 1. Experimental section, Scheme S4 (preparation of control COF-OH)",
    "evidence_quote": grab(SI,
        "The COF-OH was synthesized via an imine condensation reaction.",
        "a deep brown powder in 76% (28 mg) isolated yield."),
    "monomers": [
        {"name": "1,3,5-tris(4-aminophenyl)benzene", "full_name": "1,3,5-tris(4-aminophenyl)benzene", "amount": "30.33 mg, 0.087 mmol", "molar_ratio": None},
        {"name": "2,3-dihydroxyterethaldehyde", "full_name": "2,3-dihydroxyterephthalaldehyde (2,3-DHTA)", "amount": "21.67 mg, 0.13 mmol", "molar_ratio": None}],
    "conditions": {
        "solvents": [{"name": "mesitylene", "volume_or_ratio": "1.7 mL"},
                     {"name": "dioxane", "volume_or_ratio": "0.3 mL"}],
        "temperature": {"value": 120, "unit": "℃"},
        "time": {"value": 3, "unit": "days"},
        "catalyst": {"name": "6 M aqueous acetic acid", "amount": "0.2 mL"},
        "method": "solvothermal imine condensation, sonicated 10 min, frozen at 77 K (liquid N2), three freeze-pump-thaw cycles, sealed Pyrex tube, immersed in anhydrous THF, solvent removed under vacuum at 80 °C"},
    "share_recipe_with": [],
    "si_only": False,
    "confidence": "high",
    "notes_zh": "另一对照样，制备段同样只在 SI，改判 SYNTHESIZED；反应条件与 COF-Tz-OH 文字相同但论文未写同法制备，故不设 share_recipe_with。"})

obj = {
    "doi": "10.1021/acs.iecr.9b04193",
    "safe": "10.1021_acs.iecr.9b04193",
    "paper_title_zh": "含三嗪与羟基双官能团的共价有机框架用于高效去除铅(II)离子",
    "review_paper": False,
    "materials": mats,
    "missed_zh": "COF-Tz 回流温度论文只写 reflux 未给数值；三种 COF 的单体摩尔比正文只给投料量未写成比例，molar_ratio 留 null。SI 另含 TAPT、2,3-DHTA、化合物 A/B 等单体自制备段，已并入相应条目未单列。表 S2 里 COF-TE、PAF-10d 等均为文献对比样，未提取。"
}
dump("10.1021_acs.iecr.9b04193", obj)
