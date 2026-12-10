# -*- coding: utf-8 -*-
"""One-shot build for 10.1021_acs.iecr.2c03698 (my doc 2 of 5)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper import grab, dump

TXT = 'text/10.1021_acs.iecr.2c03698.txt'
SI = 'si_text/10.1021_acs.iecr.2c03698.txt'

def M(name, status, sec, quote, mon, cond, share, notes, si_only=False, conf="high"):
    return {"material_name_in_paper": name, "status": status,
            "evidence_section": sec, "evidence_quote": quote,
            "monomers": mon, "conditions": cond, "share_recipe_with": share,
            "si_only": si_only, "confidence": conf, "notes_zh": notes}

core_start = "By using Fe3O4@TpTta COFs as an example, an appropriate amount of the amine functionalized Fe3O4 nanoparticles, Tta (42.4 mg, 0.12 mmol) and Tp (25.2 mg, 0.12 mmol) were added into the Pyrex tube."
core_end_full = "The other core-shell composites were prepared by following the similar procedure described above."

q_tp = grab(SI, core_start, "(the yield was about 75.2%)")
q_other = grab(SI, core_start, core_end_full)

mon_tp = [
    {"name": "Tta", "full_name": "4,4',4''-(1,3,5-triazine-2,4,6-triyl)trianiline", "amount": "42.4 mg, 0.12 mmol", "molar_ratio": None},
    {"name": "Tp", "full_name": "1,3,5-triformylphloroglucinol", "amount": "25.2 mg, 0.12 mmol", "molar_ratio": None},
    {"name": "amine functionalized Fe3O4 nanoparticles", "full_name": "1,6-hexamethylenediamine-functionalized Fe3O4 nanoparticles", "amount": "an appropriate amount", "molar_ratio": None}]

cond_core = {
    "solvents": [{"name": "dioxane", "volume_or_ratio": "1 mL"},
                 {"name": "mesitylene", "volume_or_ratio": "1 mL"}],
    "temperature": {"value": 120, "unit": "°C"},
    "time": {"value": 3, "unit": "days"},
    "catalyst": {"name": "CH3COOH (6 M)", "amount": "0.2 mL"},
    "method": "solvothermal in situ covalent attaching (core-shell), ultrasonication 30 min, freezing-degassing-thawing-N2 x3, flame-sealed Pyrex tube, magnetic separation, dried under vacuum overnight"}

mats = []

mats.append(M(
    "Fe3O4@TpTta COF", "SYNTHESIZED",
    "Supporting Information, Section 1 Synthesis of monomers and photocatalysts, Preparation of core-shell Fe3O4@COFs catalysts",
    q_tp, mon_tp, cond_core,
    ["Fe3O4@DhTta COF", "Fe3O4@DmTta COF"],
    "SI 典型制备段以 Fe3O4@TpTta 为例给出全部用量/温度/时间，β-酮烯胺键合，上轮因无 SI 判 CITED_ONLY，现改判 SYNTHESIZED。"))

mats.append(M(
    "Fe3O4@DhTta COF", "SYNTHESIZED",
    "Supporting Information, Section 1 Synthesis of monomers and photocatalysts, Preparation of core-shell Fe3O4@COFs catalysts",
    q_other,
    [mon_tp[0],
     {"name": "Dh", "full_name": "2,5-dihydroxyterephthalaldehyde", "amount": None, "molar_ratio": None},
     mon_tp[2]],
    cond_core,
    ["Fe3O4@TpTta COF", "Fe3O4@DmTta COF"],
    "SI 明言其余核壳复合材料按类似方法制备（imine 键），条件与例证一致；Dh 具体投料量论文未给出，留 null。"))

mats.append(M(
    "Fe3O4@DmTta COF", "SYNTHESIZED",
    "Supporting Information, Section 1 Synthesis of monomers and photocatalysts, Preparation of core-shell Fe3O4@COFs catalysts",
    q_other,
    [mon_tp[0],
     {"name": "Dm", "full_name": "2,5-dimethoxyterephthalaldehyde", "amount": None, "molar_ratio": None},
     mon_tp[2]],
    cond_core,
    ["Fe3O4@TpTta COF", "Fe3O4@DhTta COF"],
    "同上法制备的 imine 键核壳复合材料；Dm 投料量论文未给出，留 null。"))

mats.append(M(
    "TpTta COF", "CITED_ONLY",
    "Results and Discussion (SEM 讨论段与图注提及 pristine TpTta COF，作对照样)",
    grab(TXT, "revealed an aggregated nanorod", "for the pristine TpTta COF (Figure S11a)"),
    [mon_tp[0], mon_tp[1]],
    {"solvents": [], "temperature": {"value": None, "unit": None}, "time": {"value": None, "unit": None},
     "catalyst": {"name": None, "amount": None}, "method": None},
    [],
    "正文与 SI 仅在表征/对比处点名 pristine COF，均无独立制备段，维持 CITED_ONLY；带 SI 复检后 SI 确无该制备段，si_only 记 true。",
    si_only=True, conf="medium"))

mats.append(M(
    "DhTta COF", "CITED_ONLY",
    "Supporting Information, Figure S14 图注（pristine COF 对照样点名）",
    grab(SI, "Figure S14 Comparison of PL emission spectra", "(b) DhTta COF and Fe3O4@DhTta COF"),
    [mon_tp[0], {"name": "Dh", "full_name": "2,5-dihydroxyterephthalaldehyde", "amount": None, "molar_ratio": None}],
    {"solvents": [], "temperature": {"value": None, "unit": None}, "time": {"value": None, "unit": None},
     "catalyst": {"name": None, "amount": None}, "method": None},
    [],
    "无制备段，仅在图注/讨论中作对照出现，判 CITED_ONLY。",
    si_only=True, conf="medium"))

mats.append(M(
    "DmTta COF", "CITED_ONLY",
    "Supporting Information, Figure S14 图注（pristine COF 对照样点名）",
    grab(SI, "Figure S14 Comparison of PL emission spectra", "(c) DmTta COF and Fe3O4@DmTta COF"),
    [mon_tp[0], {"name": "Dm", "full_name": "2,5-dimethoxyterephthalaldehyde", "amount": None, "molar_ratio": None}],
    {"solvents": [], "temperature": {"value": None, "unit": None}, "time": {"value": None, "unit": None},
     "catalyst": {"name": None, "amount": None}, "method": None},
    [],
    "无制备段，仅在图注/讨论中作对照出现，判 CITED_ONLY。",
    si_only=True, conf="medium"))

obj = {
    "doi": "10.1021/acs.iecr.2c03698",
    "safe": "10.1021_acs.iecr.2c03698",
    "paper_title_zh": "Fe3O4@β-酮烯胺连接共价有机框架增强光芬顿降解性能的机理研究",
    "review_paper": False,
    "materials": mats,
    "missed_zh": "单体 Tta、Dm、Dh、Tp 及氨基化 Fe3O4 纳米粒子的完整制备段都在 SI Section 1（已把用量并入对应 COF 条目的 monomers，未单列为材料条目）；pristine COF 对照样论文与 SI 均未给制备配方，维持 CITED_ONLY。"
}
dump("10.1021_acs.iecr.2c03698", obj)
