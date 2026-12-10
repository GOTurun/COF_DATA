# -*- coding: utf-8 -*-
import json, os, io

ROOT = r"C:/Users/zh447/OneDrive - The University of Hong Kong - Connect/桌面/phd/COF/工作_1022_1"
B = os.path.join(ROOT, "briefs")
OUT = os.path.join(ROOT, "traces_SIM")

def T(safe):
    with io.open(os.path.join(B, safe + ".json"), encoding="utf-8") as f:
        return json.load(f)["paper_excerpt"]

def q(safe, anchor, length):
    t = T(safe)
    i = t.index(anchor)
    s = t[i:i + length]
    assert 150 <= len(s) <= 600, (safe, len(s))
    return s

def qa(safe, anchor, endanchor):
    t = T(safe)
    i = t.index(anchor)
    j = t.index(endanchor, i) + len(endanchor)
    s = t[i:j]
    assert 150 <= len(s) <= 600, (safe, len(s))
    return s

# ---------------- 1. acsami.5b12370 ----------------
safe1 = "10.1021_acsami.5b12370"
quote1 = qa(safe1, "In conclusion, we have demonstrated", "battery and capacitors.")
doc1 = {
 "doi": "10.1021/acsami.5b12370", "safe": safe1,
 "paper_title_zh": "用于大容量储锂的高导电二维共价有机框架",
 "review_paper": False,
 "materials": [{
   "material_name_in_paper": "TThPP (2D polyporphyrin COF film, poly-TThP)",
   "status": "CITED_ONLY",
   "evidence_section": "Conclusions (main text); the excerpt contains no Experimental/Synthesis paragraph for the film",
   "evidence_quote": quote1,
   "monomers": [{"name": "TThP", "full_name": "meso-tetrakis(4-thiophenephenyl)porphyrin",
                 "amount": "NA (polymerization charges not given in excerpt)", "molar_ratio": None,
                 "smiles": "C1=Cc2nc1c(-c1ccc(-c3cccs3)cc1)c1ccc([nH]1)c(-c1ccc(-c3cccs3)cc1)c1nc(c(-c3ccc(-c4cccs4)cc3)c3ccc([nH]3)c2-c2ccc(-c3cccs3)cc2)C=C1"}],
   "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                  "method": "in situ chemical oxidative polymerization of the TThP porphyrin grown as a film on the surface of copper foil (abstract/conclusion only; no charges, oxidant, solvent, temperature or time anywhere in the excerpt)"},
   "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "high",
   "notes_zh": "TThPP 薄膜确为本文化和 SI 自制材料（摘要与结论两处均写 'in situ chemical oxidative polymerization ... on the surface of copper foil'），但本节选内只有 TThP 卟啉单体的制备段（4-(噻吩-2-基)苯甲醛 940 mg/5 mmol + 吡咯 356 mg/5 mmol、CHCl3 500 mL、BF3·OEt2 1.62 mmol、DDQ 3.75 mmol），薄膜的聚合投料（单体量、氧化剂如 FeCl3、溶剂、温度、时间）整段缺失，按红线判 CITED_ONLY，不猜条件。需要 SI: Synthesis of TThPP film（TThP 在铜箔上的原位化学氧化聚合，含氧化剂种类与用量、溶剂、温度、时间）。单体 smiles 取白名单中的 TThP 结构，属单体而非聚合物网络。"
 }],
 "missed_zh": "正文另提到 'TThP powders'（SI 有 XPS 对照），系同一卟啉单体的粉末样，非独立 COF，未单列材料条；该单体主文的合成段（BF3·OEt2/DDQ 路线）本轮已在 notes 里注明但未建 COF 记录。需要 SI: Synthesis of TThPP film 与 SI 中 TThP powder 的处理条件。"
}

# ---------------- 2. c7fd00051k ----------------
safe2 = "10.1039_c7fd00051k"
quote2 = qa(safe2, "PTP-COF. PTP-CHO (0.127 mmol", "in high dynamic vacuum overnight.")
doc2 = {
 "doi": "10.1039/c7fd00051k", "safe": safe2,
 "paper_title_zh": "含吡啶的嗪键共价有机框架中的结构–性质–活性关系及其光催化产氢性能",
 "review_paper": False,
 "materials": [{
   "material_name_in_paper": "PTP-COF",
   "status": "SYNTHESIZED",
   "evidence_section": "Experimental section 5.1 Synthesis — PTP-COF",
   "evidence_quote": quote2,
   "monomers": [
     {"name": "PTP-CHO", "full_name": "2,2',2''-(1,3,5-benzenetriyl)tris(pyridine-2-carboxaldehyde)",
      "amount": "50.0 mg, 0.127 mmol", "molar_ratio": None,
      "smiles": "O=Cc1ccc(-c2cc(-c3ccc(C=O)cn3)cc(-c3ccc(C=O)cn3)c2)nc1"},
     {"name": "hydrazine hydrate", "full_name": "hydrazine hydrate (50-60% in water)",
      "amount": "0.191 mmol, 0.0108 ml", "molar_ratio": None, "smiles": None}
   ],
   "conditions": {"solvents": [
       {"name": "n-butanol", "volume_or_ratio": "2.5 ml"},
       {"name": "N,N-dimethylacetamide (DMAc)", "volume_or_ratio": "2.5 ml (1:1 with n-butanol)"}],
     "temperature": {"value": 120, "unit": "°C"},
     "time": {"value": 72, "unit": "h"},
     "catalyst": {"name": "aqueous acetic acid (6 M)", "amount": "0.182 ml"},
     "method": "solvothermal azine condensation in a sealed Biotage glass vial under autogenous pressure: PTP-CHO + hydrazine hydrate in n-butanol/DMAc (1:1), 6 M aq. acetic acid, 120 °C for 72 h; cooled, filtered, washed with ethanol, water, THF and chloroform, dried under high dynamic vacuum overnight"},
   "new_records": [{
     "cof_name": "PTP-COF",
     "ligands": [
       {"name": "PTP-CHO", "amount": "50.0 mg, 0.127 mmol", "molar_ratio": "NA",
        "smiles": "O=Cc1ccc(-c2cc(-c3ccc(C=O)cn3)cc(-c3ccc(C=O)cn3)c2)nc1"},
       {"name": "hydrazine hydrate", "amount": "0.191 mmol, 0.0108 ml", "molar_ratio": "NA", "smiles": None}],
     "conditions": {"solvents": [
         {"name": "n-butanol", "volume_or_ratio": "2.5 ml"},
         {"name": "N,N-dimethylacetamide (DMAc)", "volume_or_ratio": "2.5 ml (1:1 with n-butanol)"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 72, "unit": "h"},
       "catalyst": {"name": "aqueous acetic acid (6 M)", "amount": "0.182 ml"},
       "method": "solvothermal azine condensation in a sealed vial under autogenous pressure: trialdehyde + hydrazine hydrate in n-butanol/DMAc 1:1 with 6 M aq. acetic acid, 120 °C 72 h, washed with ethanol/water/THF/chloroform, dried in high vacuum"},
     "why": "本文化报道的吡啶基三芳基嗪键 COF（PTP-COF）；库中只有其前作的 Nx-COF 系列（三嗪核）与 PTP-COF 名称，缺本条 n-butanol/DMAc 1:1 + 120 °C/72 h 的定量配方与 PTP-CHO 单体结构"}],
   "share_recipe_with": [], "si_only": False, "confidence": "high",
   "notes_zh": "Experimental 5.1 有完整第一人称制备段：PTP-CHO 50.0 mg/0.127 mmol + 水合肼 0.191 mmol/0.0108 ml，n-butanol 2.5 ml + DMAc 2.5 ml，6 M 醋酸水溶液 0.182 ml，封管 120 °C/72 h，洗乙醇/水/THF/氯仿后高真空干燥。论文只写溶剂筛选 1:1 butanol/DMAc 结晶度最高，给的是体积而非摩尔比，molar_ratio 留 null。醛:肼摩尔比原文未写（按化学计量约 2:3，但不在文中，不推算）。前作的 Nx-COF/N3-COF 仅作对照引用，未单列材料条。缺：产率未在节选内给出（需要 SI: Synthesis of PTP-COF 的产率与元素分析）。"
   }],
 "missed_zh": "N0/N1/N3-COF 等 Nx-COF 系列是作者前作（ref 6），本节选只出现名称与对比数据，无制备叙述，未单列为材料条。PTP-COF 的产率、BET 与前体 PTP-CHO 的合成细节分散在 SI（图 S1 溶剂筛选、S2–S3 谱图），本轮无 SI。"
}

# ---------------- 3. s41467-018-04979-y ----------------
safe3 = "10.1038_s41467-018-04979-y"
quote3a = qa(safe3, "Triazine triphenyl thiazole COF (TTT-COF) and Pyrene", "and kept for 3 h.")
quote3b = qa(safe3, "Randomly stacked Triazine triazine triphenyl imine COF", "for 72 h.")
sconv = {"solvents": [{"name": "none (solvent-free solid-state)", "volume_or_ratio": "NA"}],
         "temperature": {"value": 350, "unit": "°C (second hold; first hold 155 °C)"},
         "time": {"value": 3, "unit": "h at 155 °C, then 3 h at 350 °C"},
         "catalyst": None,
         "method": "solvent-free topochemical post-synthetic modification: activated imine COF ball-milled with 15-fold weight of elemental sulfur, heated in a tube furnace under flowing Ar (60 °C purge, 60 K/h to 155 °C hold 3 h, 100 K/h to 350 °C hold 3 h), Soxhlet extraction with toluene and THF 24 h each, dried 70 °C then 150 °C high vacuum"}
doc3 = {
 "doi": "10.1038/s41467-018-04979-y", "safe": safe3,
 "paper_title_zh": "亚胺键向噻唑键共价有机框架的拓扑化学转化及其真实结构解析",
 "review_paper": False,
 "materials": [
  {"material_name_in_paper": "TTI-COF (imine-linked precursor)",
   "status": "CITED_ONLY",
   "evidence_section": "Methods — Synthesis (the precursor is described as previously reported by the authors, ref. 4)",
   "evidence_quote": qa(safe3, "Transferring this reaction scheme to imine-linked TTI-COF", "we synthesized TTT-COF in two successive"),
   "monomers": [],
   "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                  "method": "previously reported imine COF (ref. 4); used as received after activation at 150 °C under high vacuum, its own synthesis is not described in this paper"},
   "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "medium",
   "notes_zh": "TTI-COF 是本文转化的母体，但正文只写 'previously reported by us ... (ref. 4)'，本 brief 节选内没有它的投料/溶剂/温度/时间，按红线判 CITED_ONLY。需要 SI: Synthesis of TTI-COF（含 TT-CHO + TT-NH2 的投料量、溶剂、催化剂、温度与时间，以及 work-up 流程，rs-TTI-COF 的 work-up 也引用同一流程）。"},
  {"material_name_in_paper": "TTT-COF (triazine triphenyl thiazole COF)",
   "status": "SYNTHESIZED",
   "evidence_section": "Methods — Synthesis: 'Triazine triphenyl thiazole COF (TTT-COF) and Pyrene tetra(phenyl) biphenyl thiazole (PBT-COF)'",
   "evidence_quote": quote3a,
   "monomers": [],
   "conditions": sconv,
   "new_records": [{
     "cof_name": "TTT-COF",
     "ligands": [
       {"name": "TTI-COF (imine-linked precursor)", "amount": "NA (sulfur taken as 15-fold weight of the activated COF)", "molar_ratio": "NA", "smiles": None},
       {"name": "elemental sulfur", "amount": "15-fold amount by weight relative to the imine COF", "molar_ratio": "NA", "smiles": "NA"}],
     "conditions": sconv,
     "why": "库中无噻唑键（thiazole-linked）COF 的硫蒸汽后修饰配方：本文用 15 倍质量元素硫球磨 + 155 °C/3 h 再 350 °C/3 h 把亚胺键原位转化为噻唑键，属新增后合成路线"}],
   "share_recipe_with": ["PBT-COF"], "si_only": False, "confidence": "high",
   "notes_zh": "Methods 的 Synthesis 段是真正的第一人称制备叙述（15 倍质量硫、球磨、管式炉 60 °C 吹扫、155 °C 3 h → 350 °C 3 h、甲苯/THF 各 24 h 索氏、70 °C 与 150 °C 高真空干燥），故判 SYNTHESIZED。这是后合成键转化，论文未给单体（母体亚胺 COF 直接投料），monomers 留空。温度写成两段保温，取最终 350 °C 为主值、原文两段写入 unit 与 method，未做平均或估算。需要 SI: 母体 TTI-COF 的合成（本文只引用 ref. 4）与 TTT-COF 的元素分析/产率。"},
  {"material_name_in_paper": "PBT-COF (pyrene tetra(phenyl) biphenyl thiazole COF)",
   "status": "SYNTHESIZED",
   "evidence_section": "Methods — Synthesis: shared paragraph 'TTT-COF and PBT-COF' (same sulfur-conversion protocol)",
   "evidence_quote": quote3a,
   "monomers": [],
   "conditions": sconv,
   "new_records": [{
     "cof_name": "PBT-COF",
     "ligands": [
       {"name": "PBT imine precursor COF (identity not stated in excerpt)", "amount": "NA", "molar_ratio": "NA", "smiles": None},
       {"name": "elemental sulfur", "amount": "15-fold amount by weight relative to the imine COF", "molar_ratio": "NA", "smiles": "NA"}],
     "conditions": sconv,
     "why": "同一段 Methods 声明 TTT-COF 与 PBT-COF 用完全相同的硫转化条件，库中没有该硫转化噻唑 COF 条目，故新增"}],
   "share_recipe_with": ["TTT-COF"], "si_only": False, "confidence": "medium",
   "notes_zh": "PBT-COF 只在 Methods 与 TTT-COF 并列出现一句（'The respective imine COF was activated ... mixed with the 15-fold amount ... of sulfur'），条件与 TTT-COF 完全相同，判 SYNTHESIZED 但置信度 medium：其母体亚胺 COF 的名称、单体与制备在节选内均未出现（缩写 PBT 与全称 'Pyrene tetra(phenyl) biphenyl thiazole' 本身即疑似笔误）。需要 SI: PBT 母体 imine COF 的合成与 PBT-COF 的 XRPD/产率。"},
  {"material_name_in_paper": "rs-TTI-COF (randomly stacked TTI-COF)",
   "status": "SYNTHESIZED",
   "evidence_section": "Methods — Synthesis: 'Randomly stacked Triazine triazine triphenyl imine COF (rs-TTI-COF)'",
   "evidence_quote": quote3b,
   "monomers": [
     {"name": "TT-CHO", "full_name": "triazine triphenyl trialdehyde (TT-CHO)", "amount": "10.0 mg, 0.0254 mmol", "molar_ratio": None, "smiles": None},
     {"name": "TT-NH2", "full_name": "triazine triphenyl triamine (TT-NH2)", "amount": "9.01 mg, 0.0254 mmol", "molar_ratio": None, "smiles": None}
   ],
   "conditions": {"solvents": [
       {"name": "di(n-octyl) phthalate", "volume_or_ratio": "1 ml (printed 'di(n-octly) phthalate' in the paper)"},
       {"name": "triphenyl phosphate", "volume_or_ratio": "1 ml (1:1 with di(n-octyl) phthalate)"}],
     "temperature": {"value": 120, "unit": "°C"},
     "time": {"value": 72, "unit": "h"},
     "catalyst": {"name": "aqueous acetic acid (6 M)", "amount": "0.053 ml (0.318 mmol)"},
     "method": "solvothermal imine condensation in a sealed Biotage glass vial under autogenous pressure: TT-CHO + TT-NH2 in di(n-octyl) phthalate/triphenyl phosphate (1:1), 6 M aq. acetic acid, 120 °C for 72 h; worked up in the same manner as TTI-COF"},
   "new_records": [{
     "cof_name": "rs-TTI-COF",
     "ligands": [
       {"name": "TT-CHO", "amount": "10.0 mg, 0.0254 mmol", "molar_ratio": "1", "smiles": None},
       {"name": "TT-NH2", "amount": "9.01 mg, 0.0254 mmol", "molar_ratio": "1", "smiles": None}],
     "conditions": {"solvents": [
         {"name": "di(n-octyl) phthalate", "volume_or_ratio": "1 ml"},
         {"name": "triphenyl phosphate", "volume_or_ratio": "1 ml"}],
       "temperature": {"value": 120, "unit": "°C"},
       "time": {"value": 72, "unit": "h"},
       "catalyst": {"name": "aqueous acetic acid (6 M)", "amount": "0.053 ml"},
       "method": "solvothermal imine condensation: TT-CHO + TT-NH2 (1:1) in di(n-octyl) phthalate/triphenyl phosphate 1:1 with 6 M aq. acetic acid, sealed vial 120 °C 72 h"},
     "why": "本文新命名的随机堆叠（rs）TTI-COF 相，用高沸点酯/磷酸酯二元溶剂体系获得，库中没有该溶剂体系（di(n-octyl) phthalate + triphenyl phosphate）的 TTI 配方"}],
   "share_recipe_with": [], "si_only": False, "confidence": "high",
   "notes_zh": "Methods 给出完整投料与条件（TT-CHO 10.0 mg/0.0254 mmol、TT-NH2 9.01 mg/0.0254 mmol、邻苯二甲酸二正辛酯 1 ml、磷酸三苯酯 1 ml、6 M 醋酸 0.053 ml、120 °C/72 h，封管自生压力），摩尔比 1:1 由两个 0.0254 mmol 直接得出。但 'worked up in the same manner as TTI-COF' 指向本文未给出的 TTI-COF work-up（洗涤/索氏/干燥），该部分留空。需要 SI: Synthesis of TTI-COF（work-up 流程）及 rs-TTI-COF 产率。原文把 di(n-octyl) phthalate 印成 'di(n-octly)'，引文照抄并在此说明。"}
 ],
 "missed_zh": "论文还做了 TTI-/TTT-COF 的化学稳定性测试（12.5 M HCl 50 °C、12 M KOH、1 M 肼、1 M NaBH4, 16 h），属表征条件不是合成，未成条。PBT-COF 的母体（pyrene/biphenyl 类亚胺 COF）在本节选中无单体与合成，需要 SI 补全。"
}

# ---------------- 4. acs.chemmater.9b02718 ----------------
safe4 = "10.1021_acs.chemmater.9b02718"
quote4 = qa(safe4, "COFs.25−27,29−32 After re", "in high yields of 82−87%")
doc4 = {
 "doi": "10.1021/acs.chemmater.9b02718", "safe": safe4,
 "paper_title_zh": "经 A2B2 单体简便合成卟啉基共价有机框架用于高效多相催化",
 "review_paper": False,
 "materials": [{
   "material_name_in_paper": "A2B2-Por-COF (A2B2-Por-COF_DCM / _CHCl3 / _DCE)",
   "status": "CITED_ONLY",
   "evidence_section": "Results and Discussion (main text, results narrative), full procedure in Supporting Information (not present in this brief)",
   "evidence_quote": quote4,
   "monomers": [{"name": "A2B2-Por", "full_name": "A2B2 porphyrin monomer (two formyl and two amino termini at opposite meso-positions)",
                 "amount": "NA (charge not given in the excerpt)", "molar_ratio": None,
                 "smiles": "Nc1ccc(-c2c3nc(c(-c4ccc(-c5ccc(C=O)cc4)cc4)c4ccc([nH]4)c(-c4ccc(N)cc4)c4nc(c(-c5ccc(-c6ccc(C=O)cc6)cc5)c5ccc2[nH]5)C=C4)C=C3)cc1"}],
   "conditions": {"solvents": [
       {"name": "dichloromethane (DCM)", "volume_or_ratio": "NA (simplex solvent)"},
       {"name": "chloroform (CHCl3)", "volume_or_ratio": "NA (simplex solvent)"},
       {"name": "1,2-dichloroethane (DCE)", "volume_or_ratio": "NA (simplex solvent)"}],
     "temperature": None,
     "time": {"value": 7, "unit": "days"},
     "catalyst": None,
     "method": "self-polycondensation of the A2B2 porphyrin monomer (imine condensation) in a single solvent (DCM, CHCl3 or DCE) at reflux for 7 days; dark-purple crystalline powder, yields 82-87%; exact charges and reflux temperature are not in the excerpt"},
   "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "medium",
   "notes_zh": "正文只说 'After refluxing in these simplex solvent systems for 7 days, A2B2-Por-COFs were obtained as a dark-purple crystalline powder in high yields of 82−87%'，没有单体投料、溶剂体积、催化剂（是否加醋酸）与回流具体温度，属结果叙述而非制备段，按红线判 CITED_ONLY（材料确为本文自制）。需要的 SI 小节: Experimental Section — Synthesis of A2B2-Por-COF（DCM、CHCl3、DCE 三个体系各自的单体用量、催化剂与回流温度/时间）；单体 A2B2-Por 的合成（Procedures for the preparation of the monomer）亦在 SI。solvents 按正文三种单溶剂填入，temperature 因只写 'reflux' 而无具体数值留 null（按规则不换算成各溶剂沸点）。"
 }],
 "missed_zh": "本文还比较了共缩合路线的对照卟啉 COF（引文 25−27,29−32），均无制备叙述，未成条。A2B2-Por-COF 的三种溶剂产物（_DCM/_CHCl3/_DCE）为同一材料的不同溶剂批次，合并为一条。需要 SI: Experimental Section 全部（单体合成 + 三个 COF 体系的条件与产率 + 催化反应条件）。"
}

# ---------------- 5. jacs.9b08017 ----------------
safe5 = "10.1021_jacs.9b08017"
quote5 = qa(safe5, "imentally, the condensation reactions were carried out", "yield from tetraaldehyde A2, respectively.")
jcond = {"solvents": [{"name": "toluene", "volume_or_ratio": "NA (optimized solvent; volume not given in excerpt)"}],
         "temperature": {"value": 120, "unit": "°C"},
         "time": {"value": 72, "unit": "h"},
         "catalyst": None,
         "method": "solvothermal aminal condensation (secondary amine + aldehyde) in a sealed tube: D2h-symmetric tetraaldehyde + piperazine (1:4) in toluene, 120 °C for 72 h"}
doc5 = {
 "doi": "10.1021/jacs.9b08017", "safe": safe5,
 "paper_title_zh": "仲胺与醛缩合构筑的缩醛胺键共价有机框架",
 "review_paper": False,
 "materials": [
  {"material_name_in_paper": "Aminal-COF-1",
   "status": "SYNTHESIZED",
   "evidence_section": "Main text, synthesis paragraph (full procedures in Supporting Information)",
   "evidence_quote": quote5,
   "monomers": [
     {"name": "A1", "full_name": "D2h-symmetric tetraaldehyde A1", "amount": "NA (charge in SI)", "molar_ratio": "1 (vs piperazine 4)", "smiles": None},
     {"name": "piperazine", "full_name": "piperazine (secondary amine)", "amount": "NA (charge in SI)", "molar_ratio": "4 (vs aldehyde 1)", "smiles": None}],
   "conditions": jcond,
   "new_records": [{
     "cof_name": "Aminal-COF-1",
     "ligands": [
       {"name": "A1", "amount": "NA", "molar_ratio": "1", "smiles": None},
       {"name": "piperazine", "amount": "NA", "molar_ratio": "4", "smiles": None}],
     "conditions": jcond,
     "why": "首个缩醛胺（aminal）键 COF，由四醛 A1 与哌嗪按 1:4 在甲苯中 120 °C/72 h 缩合得到 cpi 拓扑；库中无 aminal 键 COF 及该配方"}],
   "share_recipe_with": ["Aminal-COF-2"], "si_only": False, "confidence": "medium",
   "notes_zh": "正文有第一人称制备叙述：'The synthesis of the target COFs was implemented through the condensations of piperazine with D2h-symmetric tetraaldehydes A1 and A2 ... the condensation reactions were carried out under solvothermal condensations at 120 °C for 72 h in sealed tubes. The molar ratio between the aldehydes and piperazine is 1:4 and toluene was found to be the optimized solvent'，另给出产率（COF-1 77%、COF-2 62.5%），满足温度/时间/溶剂/摩尔比四项，故判 SYNTHESIZED（置信度 medium，因绝对投料量与催化剂未在正文出现）。单体 A1/A2 的具体结构与对应关系（白名单两条 SMILES：苯核四醛与四苯乙烯核四醛）在节选内无文字指明，smiles 一律 null，不臆测对应。需要 SI: Procedures for the preparation of the COFs — Synthesis of Aminal-COF-1（A1 与哌嗪的 mg/mmol 投料、甲苯体积、是否加酸催化剂）与单体 A1 的合成。"},
  {"material_name_in_paper": "Aminal-COF-2",
   "status": "SYNTHESIZED",
   "evidence_section": "Main text, synthesis paragraph (full procedures in Supporting Information)",
   "evidence_quote": quote5,
   "monomers": [
     {"name": "A2", "full_name": "D2h-symmetric tetraaldehyde A2", "amount": "NA (charge in SI)", "molar_ratio": "1 (vs piperazine 4)", "smiles": None},
     {"name": "piperazine", "full_name": "piperazine (secondary amine)", "amount": "NA (charge in SI)", "molar_ratio": "4 (vs aldehyde 1)", "smiles": None}],
   "conditions": jcond,
   "new_records": [{
     "cof_name": "Aminal-COF-2",
     "ligands": [
       {"name": "A2", "amount": "NA", "molar_ratio": "1", "smiles": None},
       {"name": "piperazine", "amount": "NA", "molar_ratio": "4", "smiles": None}],
     "conditions": jcond,
     "why": "第二个缩醛胺键 COF（四醛 A2 + 哌嗪，同样是 1:4、甲苯、120 °C/72 h），与 Aminal-COF-1 共用条件但单体不同，库中无此条"}],
   "share_recipe_with": ["Aminal-COF-1"], "si_only": False, "confidence": "medium",
   "notes_zh": "与 Aminal-COF-1 共用同一段制备叙述（'tetraaldehydes A1 and A2, respectively'），产率 62.5%、产物为白色晶体。正文未给 A2 的结构式文字（白名单两条四醛 SMILES 分别是苯核与四苯乙烯核，无法确定 A1/A2 对应关系），smiles 留 null。需要 SI: Procedures for the preparation of the COFs — Synthesis of Aminal-COF-2（A2 与哌嗪投料、甲苯体积、催化剂）与单体 A2 的合成。"}
 ],
 "missed_zh": "本文为 Communication，实验细节整体放 SI（'Procedures for the preparation of the monomers and COFs'），正文只给温度/时间/摩尔比/溶剂/产率。两个四醛单体 A1、A2 的自制路线、投料量、催化剂种类与用量、以及 Table S1 的溶剂筛选结果都不在本节选内，需 SI 补齐；未对 A1/A2 与白名单 SMILES 做强配。"
}

docs = [doc1, doc2, doc3, doc4, doc5]

# force exact whitelist SMILES strings (avoid transcription drift)
wl = {
 "10.1021_acsami.5b12370": json.load(io.open(os.path.join(B, "10.1021_acsami.5b12370.json"), encoding="utf-8"))["known_monomers_from_figures"][0],
 "10.1039_c7fd00051k": json.load(io.open(os.path.join(B, "10.1039_c7fd00051k.json"), encoding="utf-8"))["known_monomers_from_figures"][0],
 "10.1021_acs.chemmater.9b02718": json.load(io.open(os.path.join(B, "10.1021_acs.chemmater.9b02718.json"), encoding="utf-8"))["known_monomers_from_figures"][0],
}
doc1["materials"][0]["monomers"][0]["smiles"] = wl["10.1021_acsami.5b12370"]
doc2["materials"][0]["monomers"][0]["smiles"] = wl["10.1039_c7fd00051k"]
doc2["materials"][0]["new_records"][0]["ligands"][0]["smiles"] = wl["10.1039_c7fd00051k"]
doc4["materials"][0]["monomers"][0]["smiles"] = wl["10.1021_acs.chemmater.9b02718"]

for d in docs:
    p = os.path.join(OUT, d["safe"])
    os.makedirs(p, exist_ok=True)
    with io.open(os.path.join(p, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print("wrote", p)
