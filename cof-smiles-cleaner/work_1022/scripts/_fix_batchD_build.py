# -*- coding: utf-8 -*-
"""Batch D 重建：按新 brief（paper_excerpt）重新提取 4 篇，覆盖 traces_SIM/<safe>/extract.json。

所有 evidence_quote 都用 t.index(start)..t.index(end) 从 paper_excerpt 里切片，
保证逐字（含 PDF 断行、连字符、OCR 讹写），不做任何改写或拼接。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def load_brief(safe):
    p = os.path.join(ROOT, "briefs", safe + ".json")
    return json.load(open(p, encoding="utf-8"))


def sl(t, start, end):
    """从 start 到 end（含）切一段；brief 同一段可能被正文/experimental 重复收录，取第一处。"""
    i = t.index(start)
    j = t.index(end, i) + len(end)
    return t[i:j]


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def chk(t, q, tag):
    n = norm(q)
    assert 120 <= len(n) <= 700, "%s 长度 %d 越界" % (tag, len(n))
    assert n in norm(t), "%s 不是 paper_excerpt 切片" % tag
    return q


# --------------------------------------------------------------------------
# 1) 10.1002_ange.202015130   Polymorphism of 2D imine COFs (Angew 2021)
# --------------------------------------------------------------------------
def build_ange():
    safe = "10.1002_ange.202015130"
    b = load_brief(safe)
    t = b["paper_excerpt"]
    wl = b["known_monomers_from_figures"]

    q_k = sl(t, "Crystalline p-TetPB-COF-K", "(from R.T. to 1208C).")
    q_m = sl(t, "However, it required at least 9 h to form",
             "relative high temperature (1208C)")
    q_fam = sl(t, "TetPB-\nCOFs were synthesized as light-yellow",
               "Figures S1, S5 and S9).")
    for q, tag in ((q_k, "K"), (q_m, "M"), (q_fam, "fam")):
        chk(t, q, "ange-" + tag)

    smi_p = wl[1]   # 1,4-二氨基 + 3,6-二醛基  -> C2h, 与论文 p-TetPB 对称性一致
    smi_m = wl[2]   # 1,3-二氨基 + 4,6-二醛基
    smi_o = wl[0]   # 1,6-二氨基 + 3,4-二醛基（两对取代基各自相邻）

    SMILE_NOTE = ("白名单 3 条 TetPB 异构体无标签：按中心苯环取代模式与论文自述的对称性"
                  "（p-TetPB=C2h；m-/o-TetPB=C2v）逐条比对，1,4-二氨基/3,6-二醛基者为 p-"
                  "（唯一 C2h），1,3-/4,6- 者为 m-，1,6-/3,4-（两对相邻）者为 o-；"
                  "SMILES 字符串逐字取自 known_monomers_from_figures。")

    def mono(name, full, smi):
        return {"name": name, "full_name": full, "amount": "NA",
                "molar_ratio": "NA", "smiles": smi}

    mono_p = mono("p-TetPB", "A2B2 型四苯基苯（TetPB）单体，对位异构体：中心苯环 "
                  "1,4-二氨基 + 3,6-二醛基（C2h）", smi_p)
    mono_m = mono("m-TetPB", "A2B2 型四苯基苯（TetPB）单体，间位异构体：中心苯环 "
                  "1,3-二氨基 + 4,6-二醛基（C2v）", smi_m)
    mono_o = mono("o-TetPB", "A2B2 型四苯基苯（TetPB）单体，邻位异构体：中心苯环 "
                  "1,6-二氨基 + 3,4-二醛基（两对取代基各自相邻，C2v）", smi_o)

    def rec(name, m, cond, q, note, conf="medium", why=None):
        return [{"cof_name": name, "name": name, "ligands": [dict(m)],
                 "conditions": cond, "evidence_quote": q,
                 "confidence": conf, "notes_zh": note,
                 "why": why or ("库中无 TetPB 系 A2B2 同分异构多晶型（kgm/sql）记录；"
                                "单体 p/m/o-TetPB 为新型 A2B2 单体")}]

    EXEMPT = ("单一 A2B2 自缩合，结构上只有一个单体，不编造第二个单体 → 请求人工豁免 single-ligand。")

    cond_k = {"solvents": [{"name": "tetrahydrofuran (THF)", "volume_or_ratio": None}],
              "temperature": {"value": 120, "unit": "°C"},
              "time": {"value": 1, "unit": "h"}, "catalyst": None,
              "method": "A2B2 单体在 THF 中自缩合得 kgm 拓扑；温度原文作 'from R.T. to 1208C'"
                        "（'1208C' 为 PDF 把度符号 OCR 成 '8'，同段 'below 808C' 即 80 °C），"
                        "即室温至 120 °C 均可，结构化字段取上限 120 °C；时间分辨 PXRD 显示约 1 h 即出现"
                        "结晶（非反应终点）；浅黄色粉末、收率 > 85%。投料量、催化剂、终止时间正文未给。"}
    cond_m = {"solvents": [{"name": "n-butanol (n-BuOH)", "volume_or_ratio": None}],
              "temperature": {"value": 120, "unit": "°C"},
              "time": None, "catalyst": None,
              "method": "同一 A2B2 单体在 n-BuOH 中自缩合得单斜 sql 拓扑；只在高温度 (1208C=120 °C) 得到，"
                        "且需至少 9 h 才形成有序结构（引文原话 'at least 9 h'，不折算为反应时间）；"
                        "低于 80 °C 只得到寡聚物/无定形物；浅黄色粉末、收率 > 85%。"
                        "投料量、催化剂、终止时间正文未给。"}

    mats = []
    mats.append({
        "material_name_in_paper": "p-TetPB-COF-K",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion, 'influences of reaction time, temperature and "
                            "concentration' 段（时间分辨 PXRD + 溶剂/温度筛选；正文第 5426 页）",
        "evidence_quote": q_k,
        "monomers": [mono_p], "conditions": cond_k,
        "new_records": rec("p-TetPB-COF-K", mono_p, cond_k, q_k,
                           "kgm 拓扑：THF、室温至 120 °C、约 1 h 出结晶，> 85%。" + EXEMPT + SMILE_NOTE),
        "share_recipe_with": [], "si_only": False, "confidence": "medium",
        "notes_zh": "正文第一人称给出合成与条件（THF；R.T.–120 °C；约 1 h 结晶），故判 SYNTHESIZED。"
                    "'1208C' 为度符号 OCR 讹写，按 120 °C 记，原话已写进 method。投料量、催化剂、"
                    "确定反应时间正文未给（SI：Schemes S1–S3、Figures S1/S2/S5/S9）→ 全 null。" + SMILE_NOTE
                    + EXEMPT})

    mats.append({
        "material_name_in_paper": "p-TetPB-COF-M",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion, 同上段（温度/溶剂控制 sql 多晶型）",
        "evidence_quote": q_m,
        "monomers": [mono_p], "conditions": cond_m,
        "new_records": rec("p-TetPB-COF-M", mono_p, cond_m, q_m,
                           "sql 拓扑：n-BuOH、120 °C、至少 9 h 才有序，> 85%。" + EXEMPT + SMILE_NOTE),
        "share_recipe_with": [], "si_only": False, "confidence": "medium",
        "notes_zh": "正文写明 sql 型只在相对高温度 (1208C=120 °C) 的 n-BuOH 中得到、需至少 9 h，"
                    "故判 SYNTHESIZED。溶剂依据：引文句末 'in n-' 被 Figure 3 图注插入截断，未补字；"
                    "n-BuOH 由同页正文 'the optimal solvents for kgm and sql frameworks were determined "
                    "to be THF and n-BuOH' 与图 3 图注（p-TetPB-COF-M synthesized in n-BuOH）双重印证，"
                    "只写进 method，不写进引文。投料量、催化剂 null（SI）。" + SMILE_NOTE + EXEMPT})

    cond_mk = dict(cond_k, time={"value": 3, "unit": "h"},
                   method=cond_k["method"].replace("约 1 h 即出现结晶", "约 3 h 即出现结晶"))
    mats.append({
        "material_name_in_paper": "m-TetPB-COF-K",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion, 同上段",
        "evidence_quote": q_k,
        "monomers": [mono_m], "conditions": cond_mk,
        "new_records": rec("m-TetPB-COF-K", mono_m, cond_mk, q_k,
                           "kgm 拓扑：THF、室温至 120 °C、约 3 h 出结晶，> 85%。" + EXEMPT + SMILE_NOTE),
        "share_recipe_with": [], "si_only": False, "confidence": "medium",
        "notes_zh": "kgm 型 m-TetPB-COF-K 与 p- 同段给出（THF，R.T.–120 °C，约 3 h 出结晶），判 SYNTHESIZED。"
                    "与 p-TetPB-COF-K 同配方模板但单体不同（间位异构体），故仍单独建 1 条记录。"
                    "投料量/催化剂 null（SI）。" + SMILE_NOTE + EXEMPT})

    mats.append({
        "material_name_in_paper": "m-TetPB-COF-M",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion, 同上段",
        "evidence_quote": q_m,
        "monomers": [mono_m], "conditions": cond_m,
        "new_records": rec("m-TetPB-COF-M", mono_m, cond_m, q_m,
                           "sql 拓扑：n-BuOH、120 °C、至少 9 h 才有序，> 85%。" + EXEMPT + SMILE_NOTE),
        "share_recipe_with": [], "si_only": False, "confidence": "medium",
        "notes_zh": "sql 型 m-TetPB-COF-M 与 p- 同段给出（n-BuOH，120 °C，至少 9 h），判 SYNTHESIZED。"
                    "溶剂依据同 p-TetPB-COF-M（引文句末 'in n-' 被图注截断，n-BuOH 由同页正文与图 3 图注印证，"
                    "只写进 method）。投料量/催化剂 null（SI）。" + SMILE_NOTE + EXEMPT})

    cond_o = {"solvents": [{"name": "1,4-dioxane", "volume_or_ratio": None},
                           {"name": "tetrahydrofuran (THF)", "volume_or_ratio": None},
                           {"name": "n-butanol (n-BuOH)", "volume_or_ratio": None},
                           {"name": "dichloromethane (DCM)", "volume_or_ratio": None}],
              "temperature": None, "time": None, "catalyst": None,
              "method": "o-TetPB 自缩合只得到 sql 拓扑（与溶剂无关）；正文只给族级陈述：多种有机溶剂"
                        "（dioxane、THF、n-BuOH、DCM）中得浅黄色粉末、收率 > 85%；o- 专属的温度/时间"
                        "在 SI（Scheme S6、Figure S10），正文仅写低温得不到，未给数值 → 不折算。"}
    mats.append({
        "material_name_in_paper": "o-TetPB-COF",
        "status": "SYNTHESIZED",
        "evidence_section": "Results and Discussion, 首段（TetPB-COFs 族级合成陈述）；o- 专属条件见 SI",
        "evidence_quote": q_fam,
        "monomers": [mono_o], "conditions": cond_o,
        "new_records": rec("o-TetPB-COF", mono_o, cond_o, q_fam,
                           "sql 拓扑，多种有机溶剂、> 85%；温度/时间/投料待 SI。" + EXEMPT + SMILE_NOTE,
                           conf="low"),
        "share_recipe_with": [], "si_only": False, "confidence": "low",
        "notes_zh": "正文对 o-TetPB-COF 只有族级第一人称陈述（多溶剂、> 85% 收率，引文），"
                    "另有 'exclusive sql topological o-TetPB-COF was obtained when o-TetPB was utilized as "
                    "the building unit (Scheme S6)' 与 'cannot be obtained at relative low temperatures "
                    "(Figure S10)'，均无具体数值。按'至少一个具体条件'（溶剂）判 SYNTHESIZED，但温度/时间/"
                    "投料量全 null，confidence low。需 SI：o-TetPB-COF 的合成小节（Scheme S6、Figure S10）。"
                    + SMILE_NOTE + EXEMPT})

    out = {
        "doi": b["doi"], "safe": safe,
        "paper_title_zh": "二维亚胺共价有机框架的多晶型现象",
        "review_paper": False, "materials": mats,
        "missed_zh": "p-TetPB/m-TetPB/o-TetPB 三个 A2B2 单体的合成（'via stepwise Suzuki coupling'，"
                     "SI Schemes S1–S3）在 brief 中只有一句话、无任何条件，未作为材料立项；"
                     "三种单体的投料量、催化剂与确定反应时间均需 SI。",
        "revision_zh": [
            "p-TetPB-COF-K / p-TetPB-COF-M：旧 SYNTHESIZED（引文以 'crystalline kgm …' 小写从句开头，"
            "整句主语被截掉）→ 新 SYNTHESIZED，引文改用 brief 中完整的 'Crystalline p-TetPB-COF-K … "
            "were generated at about 1 h …' 起头，依据 block = Results and Discussion 的 "
            "'influences of reaction time, temperature and concentration' 段。",
            "p-TetPB-COF-K：旧 new_record 的 conditions 里 catalyst/time 全空、temperature 直接写 120 → "
            "新记录补入 time=1 h（'at about 1 h' 为结晶出现时间，已在 method 注明不是终点），"
            "temperature 仍 120 °C 但 method 保留原文 'from R.T. to 1208C'。",
            "p-TetPB-COF-M：旧 new_record 写 'ordered structure after at least 9 h' → 新 time=null，"
            "把 'at least 9 h' 原话放进 method（不当成反应时间）。",
            "o-TetPB-COF：旧引文（'… could only be obtained at relative high temperature …' 一段）"
            "在新 brief 中已找不到 → 新引文改用族级陈述 'TetPB-COFs were synthesized as light-yellow "
            "powders in high yields (> 85%) …'；旧 confidence medium → 新 low（o- 专属的温度/时间全缺）。",
            "m-TetPB-COF-K / m-TetPB-COF-M：旧各 1 条 new_record，ligand 的 smiles=null、time 写死在 "
            "method 里 → 新同样各 1 条，但 ligand 补 SMILES、time 结构化（3 h / null），"
            "并在 notes 写明 single-ligand 豁免。",
            "全部 5 条：旧 smiles=null（未做异构体–SMILES 对应）→ 新按取代模式 + 论文对称性把白名单 3 条 "
            "SMILES 对应到 p/m/o，并在 notes_zh 写明对应依据。",
        ],
    }
    return out


# --------------------------------------------------------------------------
# 2) 10.1038_nchem.2444  (brief 实际是 SI：目录 + A 节 + B 节开头)
# --------------------------------------------------------------------------
def build_nchem():
    safe = "10.1038_nchem.2444"
    b = load_brief(safe)
    t = b["paper_excerpt"]

    q_toc = sl(t, "E\t\n \u00a0\nPXRD", "S9")
    chk(t, q_toc, "nchem-toc")

    base_note = ("新 brief 全文是 SI PDF：目录（A. Materials and methods S2 / B. Synthetic procedures S4 / "
                 "C–M 表征节）+ A 节全文 + B 节开头（化合物 4、1 的完整步骤，化合物 2 写到 'U…' 处截断）；"
                 "COF 本身的制备段（B 节后半）不在 brief 内，正文页完全没有。因此投料量/溶剂/温度/时间无法"
                 "逐字引用 → CITED_ONLY。旧结果判 7 条 SYNTHESIZED 并各自建了记录（引文多为 SI 表征页/图注，或旧 brief 里已丢失的段落）；"
                 "新 brief 只逐字出现 '4PE-1P COF' 与 '3PA- and 3PB-based COFs' 两个名称，"
                 "4PE-2P/4PE-3P/4PE-TT/3PA-2P/3PA-TT/3PB-TT 七个名称中的其余五个已无任何出现，故不保留。")

    mats = []
    for nm, sec in (("4PE-1P COF", "SI 目录 E 条（'PXRD analysis and structure simulations of the 4PE-1P COF', S8）"),
                    ("3PA-based COF", "SI 目录 F 条（'PXRD analysis and simulated structures of the 3PA- and 3PB-based COFs', S9）"),
                    ("3PB-based COF", "SI 目录 F 条（同上，两族并列）")):
        mats.append({
            "material_name_in_paper": nm, "status": "CITED_ONLY",
            "evidence_section": sec, "evidence_quote": q_toc,
            "monomers": [],
            "conditions": {"solvents": [], "temperature": None, "time": None,
                           "catalyst": None,
                           "method": "brief 内没有任何 COF 制备段落（只有 SI 目录条目 + 单体的合成），"
                                     "故不给条件，未作任何推断。"},
            "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "low",
            "notes_zh": base_note + " 需补：SI B 节 'Synthetic procedures' 中 4PE-1P/2P/3P/TT 与 "
                        "3PA-/3PB- 各 COF 的合成小节（S4 起，B 节后半），以及正文 Methods。"
                        "known_monomers_from_figures 为空 → 无法给任何 SMILES。",
        })
    out = {"doi": b["doi"], "safe": safe,
           "paper_title_zh": "为生成高结晶度共价有机框架而设计的分子对接位点",
           "review_paper": False, "materials": mats,
           "missed_zh": "4PE-2P / 4PE-3P / 4PE-TT / 3PA-2P / 3PA-TT / 3PB-TT 六个材料在新 brief 中"
                        "没有任何逐字出现（旧 brief 的正文段已丢失），按'引文必须逐字可查'不立项；"
                        "补回正文或 SI B 节后可重建。单体化合物 4（1,1,2,2-四(4-硝基苯基)乙烯）与 "
                        "1（四(4-氨基苯基)乙烯）在 B 节有完整步骤，但它们是单体不是 COF，未作材料立项。",
           "revision_zh": [
               "4PE-1P COF：旧 SYNTHESIZED（引文为 SI Table S9 的 C=N 峰位，且 145 字符）→ 新 CITED_ONLY；"
               "依据：新 brief 的 'paper_excerpt' 只有 SI 目录条目，表 S9 与任何制备段都不在其中。",
               "4PE-2P COF / 4PE-3P COF：旧 SYNTHESIZED（引文为 SI 图注 Figure S6 稳定性测试）→ 新判定为"
               "不立项（名称在新 brief 无出现），不写 CITED_ONLY 以免凭旧记忆保留；依据：brief 全文只有 "
               "SI 目录 + A 节 + B 节开头。",
               "4PE-TT COF：旧 SYNTHESIZED，同样在新 brief 中无名称出现 → 不立项。",
               "3PA-2P COF / 3PA-TT COF / 3PB-TT COF：旧 SYNTHESIZED（旧引文为 SI 表征页）→ 新只保留目录里"
               "能逐字看到的 '3PA-based COF' / '3PB-based COF' 两条 CITED_ONLY；具体对应物（-2P/-TT）无法确认。",
               "7 条旧 new_record 全部撤销：新 brief 没有任何 COF 投料/溶剂/温度/时间，配方不可复现；"
               "补 SI B 节后再建。",
               "si_only：旧仅 4PE-1P 标 true → 新 3 条全部 true。",
           ]}
    return out


# --------------------------------------------------------------------------
# 3) 10.1038_ncomms3736  CS-COF / CS-COF*C60（Methods 完整）
# --------------------------------------------------------------------------
def build_ncomms():
    safe = "10.1038_ncomms3736"
    b = load_brief(safe)
    t = b["paper_excerpt"]
    wl = b["known_monomers_from_figures"]

    q_cs = sl(t, "A 3-ml pyrex tube was charged with TPHA chloride",
              "86–90% isolation yields.")
    q_c60 = sl(t, "The thermal sublime diffusion method was\nemployed",
               "to give CS-COF*C60.")
    chk(t, q_cs, "ncomms-CS")
    chk(t, q_c60, "ncomms-C60")

    smi_pt = wl[0]      # 2,7-二叔丁基芘-4,5,9,10-四酮
    smi_tpha = wl[1]    # 三亚苯-2,3,6,7,10,11-六胺

    mono_tpha = {"name": "TPHA chloride",
                 "full_name": "triphenylene-2,3,6,7,10,11-hexaamine（三亚苯六胺），以盐酸盐 "
                              "'TPHA chloride' 投料",
                 "amount": "16.1 mg, 0.03 mmol", "molar_ratio": "2 : 3 (0.03 mmol : 0.045 mmol)",
                 "smiles": smi_tpha}
    mono_pt = {"name": "PT",
               "full_name": "2,7-di-tert-butylpyrene-4,5,9,10-tetraone（2,7-二叔丁基芘-4,5,9,10-四酮）",
               "amount": "16.8 mg, 0.045 mmol", "molar_ratio": "3 : 2 (0.045 mmol : 0.03 mmol)",
               "smiles": smi_pt}

    cond_cs = {"solvents": [{"name": "ethylene glycol",
                             "volume_or_ratio": "1 : 1 (v/v) with 3 M aq. acetic acid，合计 1 mL"},
                            {"name": "3 M acetic acid aqueous solution",
                             "volume_or_ratio": "1 : 1 (v/v) with ethylene glycol，合计 1 mL"}],
               "temperature": {"value": 120, "unit": "°C"},
               "time": {"value": 3, "unit": "days"},
               "catalyst": {"name": "acetic acid (3 M aqueous)",
                            "amount": "与乙二醇 1 : 1 (v/v) 共溶剂，合计 1 mL（原文未单列催化剂量）"},
               "method": "3 mL pyrex 管中投 TPHA chloride 16.1 mg (0.03 mmol) + PT 16.8 mg (0.045 mmol) + "
                         "1 mL 乙二醇/3 M 乙酸水溶液 (1/1 v/v)；25 °C 超声 15 min，三次冻-泵- thaw 脱气；"
                         "封管置高压釜 120 °C 3 天；沉淀过滤后用水、甲醇、二氯甲烷 Soxhlet 各洗 24 h，"
                         "150 °C/0.1 Pa 干燥 12 h，得 CS-COF 粉末，分离收率 86–90%。"
                         "（引文里温度处是 PDF 抽取时把度符号替换成的不可见控制符 \\x02，例如 '120 \\x02C' "
                         "即 120 °C；数值照抄，未改写引文。）"}

    rec_cs = {"cof_name": "CS-COF", "name": "CS-COF",
              "ligands": [dict(mono_tpha), dict(mono_pt)],
              "conditions": cond_cs, "evidence_quote": q_cs, "confidence": "high",
              "notes_zh": "phenazine 键 COF，TPHA : PT = 2 : 3；乙二醇/3 M 乙酸水 1:1 (1 mL)，120 °C 3 天，"
                          "分离收率 86–90%；SMILES 逐字取自 known_monomers_from_figures（两条均能一一对应："
                          "带叔丁基的芘四酮 = PT，六氨基三亚苯 = TPHA）。",
              "why": "库中无 CS-COF（Nat. Commun. 2013, 4, 2736；phenazine 键，TPHA + PT）"}

    mats = [{
        "material_name_in_paper": "CS-COF",
        "status": "SYNTHESIZED",
        "evidence_section": "Methods, 'Synthesis of CS-COF'（该节第一段）",
        "evidence_quote": q_cs,
        "monomers": [dict(mono_tpha), dict(mono_pt)],
        "conditions": cond_cs,
        "new_records": [rec_cs], "share_recipe_with": [], "si_only": False,
        "confidence": "high",
        "notes_zh": "新 brief 的 Methods 段完整保留投料量、溶剂配比、温度、时间与后处理，"
                    "判 SYNTHESIZED（high）。正文另写 'prepared the crystalline phenazine-linked CS-COF in "
                    "isolated yields of 86–90% under solvothermal conditions'，与引文一致。"
                    "无需 SI。",
    }]

    cond_c60 = {"solvents": [], "temperature": {"value": 400, "unit": "°C"},
                "time": {"value": 50, "unit": "h"}, "catalyst": None,
                "method": "热升华扩散法（thermaL sublime diffusion）：CS-COF 与 C60 混合后封入 pyrex 玻璃管、"
                          "真空封管，400 °C 加热 50 h；冷后用甲苯反复洗涤至液相无色，80 °C 真空干燥，"
                          "得 CS-COF*C60。C60 装填量正文未给。"}

    mats.append({
        "material_name_in_paper": "CS-COF*C60",
        "status": "SYNTHESIZED",
        "evidence_section": "Methods, 'Synthesis of CS-COF*C60'（该节第二段）",
        "evidence_quote": q_c60,
        "monomers": [
            {"name": "CS-COF (host framework)",
             "full_name": "phenazine 键 CS-COF 宿主骨架（同一 Methods 节制备，非小分子单体）",
             "amount": "NA", "molar_ratio": "NA", "smiles": None},
            {"name": "C60",
             "full_name": "富勒烯 C60，客体分子，通过热升华扩散装入孔道",
             "amount": "NA", "molar_ratio": "NA", "smiles": None}],
        "conditions": cond_c60, "new_records": [],
        "share_recipe_with": ["CS-COF"], "si_only": False, "confidence": "high",
        "notes_zh": "CS-COF*C60 是 CS-COF 与 C60 的宿主–客体复合物，不是新骨架：monomers 里列的是宿主与客体"
                    "（非缩聚单体），SMILES 全 null（白名单只有 TPHA 与 PT，没有 C60）。不新建记录，"
                    "避免把 C60 当成配体写进库；配方已记在 conditions，并 share_recipe_with = CS-COF。"
                    "若库需要复合物条目，请人工决定。C60 装填量正文未给 → NA。",
    })

    return {"doi": b["doi"], "safe": safe,
            "paper_title_zh": "具有三维有序稳定结构和离域π电子云的共轭有机框架",
            "review_paper": False, "materials": mats,
            "missed_zh": "",
            "revision_zh": [
                "CS-COF：旧 SYNTHESIZED 但引文在新 brief 中找不到（旧引文含 '25 °C'，新 brief 的度符号已丢失，"
                "且旧引文混入 'ultra- sonicated' 断行）→ 新 SYNTHESIZED，引文按新 brief 的 Methods 段重新切"
                "（'A 3-ml pyrex tube was charged with TPHA chloride … 86–90% isolation yields.'），"
                "依据 block = Methods 'Synthesis of CS-COF'。",
                "CS-COF：monomers / ligands 的 amount（16.1 mg, 0.03 mmol；16.8 mg, 0.045 mmol）、"
                "molar_ratio 与 smiles 与旧结果一致，原样沿用；实质改动只有引文重切"
                "（旧引文含 '25 °C' 等度符号，新 brief 里是控制符 \\x02，旧串命不中）。",
                "CS-COF*C60：旧 SYNTHESIZED + 建了 1 条 new_record（ligands = CS-COF + C60）→ 新仍 SYNTHESIZED"
                "（Methods 完整），但 new_records 清空，改为 share_recipe_with = CS-COF：复合物不应当成新骨架"
                "入库，C60 也不是配体。依据 block = Methods 'Synthesis of CS-COF*C60'。",
                "两条的 temperature/time 数字不变（120 °C / 3 天；400 °C / 50 h），但 method 里注明 brief 中"
                "度符号丢失，数值照抄。",
            ]}


# --------------------------------------------------------------------------
# 4) 10.1038_s41467-018-04979-y  TTI / TTT / PBT / rs-TTI
# --------------------------------------------------------------------------
def build_s41467():
    safe = "10.1038_s41467-018-04979-y"
    b = load_brief(safe)
    t = b["paper_excerpt"]

    q_tti = sl(t, "In this work, we investigate the topochemical conversion",
               "thereby establishing a class of thiazole-based COFs.")
    q_ttt = sl(t, "Transferring this reaction scheme to imine-linked TTI-COF",
               "TTI-COF to the TTT-COF took place.")
    q_pbt = sl(t, "Synthesis. Triazine triphenyl thiazole COF (TTT-COF) and Pyrene",
               "Soxhlet extraction with toluene and THF for 24 h,")
    q_rs = sl(t, "However, TTT-COF is quite\nsimilar to the randomly stacked TTI-COF",
              "and hence a higher apparent symmetry4.")
    for q, tag in ((q_tti, "TTI"), (q_ttt, "TTT"), (q_pbt, "PBT"), (q_rs, "rsTTI")):
        chk(t, q, "s41467-" + tag)

    cond_psm = {"solvents": [], "temperature": {"value": 350, "unit": "°C"},
                "time": {"value": 3, "unit": "h"}, "catalyst": None,
                "method": "无溶剂固相后修饰（topochemical PSM）：前驱亚胺 COF 先 150 °C 高真空活化，"
                          "与 15 倍质量元素硫球磨混匀，转入卧式管式炉石英舟，流动 Ar 下 60 °C 吹扫；"
                          "以 60 K/h 升温至 155 °C 保持 3 h，再以 100 K/h 升至 350 °C 保持 3 h；"
                          "冷却后甲苯、THF 各 Soxhlet 24 h，70 °C 烘箱干燥后再 150 °C 高真空干燥。"
                          "注意：结构化字段 temperature/time 只记第二段（350 °C/3 h），第一段 155 °C/3 h 见 method。"}

    monos_ttt = [{"name": "TTI-COF (imine-linked precursor)",
                  "full_name": "triphenyl triazine imine COF（三亚苯三嗪亚胺 COF），本文转化的前驱骨架；"
                               "其自身合成引用文献 4、23，不在本 brief 内（非小分子单体）",
                  "amount": "NA", "molar_ratio": "NA", "smiles": None}]
    monos_pbt = [{"name": "PBI-COF (imine-linked precursor)",
                  "full_name": "Pyrene tetra(phenyl) biphenyl imine-COF（芘四苯基联苯亚胺 COF，"
                               "Supplementary Fig. 6），本文转化的前驱骨架",
                  "amount": "NA", "molar_ratio": "NA", "smiles": None}]

    mats = [{
        "material_name_in_paper": "TTI-COF (imine-linked precursor)",
        "status": "CITED_ONLY",
        "evidence_section": "Introduction, 'In this work, we investigate the topochemical conversion …'",
        "evidence_quote": q_tti,
        "monomers": [],
        "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                       "method": "本文只把它当作前驱；正文写 'previously reported by us'（refs 4,23），"
                                 "其合成不在本文。转化前在 150 °C 高真空活化（属预处理，不是制备配方）。"},
        "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "medium",
        "notes_zh": "TTI-COF 的制备在本 brief 中完全没有：正文只写 'which was previously reported by us to show "
                    "high thermal and chemical stability4,23'。按门槛判 CITED_ONLY（不是本文合成）。"
                    "需 SI/原文：TT-CHO（三嗪三醛）+ TT-NH2（三嗪三胺）缩合的投料、溶剂、催化剂、温度、时间。",
    }, {
        "material_name_in_paper": "TTT-COF (triazine triphenyl thiazole COF)",
        "status": "SYNTHESIZED",
        "evidence_section": "Results, 'Post-synthetic locking by imine to thiazole conversion'（第一人称 'we "
                            "synthesized TTT-COF in two successive steps'）+ Methods 'Synthesis.'",
        "evidence_quote": q_ttt,
        "monomers": monos_ttt,
        "conditions": cond_psm,
        "new_records": [], "share_recipe_with": [], "si_only": False, "confidence": "medium",
        "notes_zh": "正文第一人称给出两步条件（155 °C 熔硫浸润 → 350 °C 转化，Soxhlet 除硫），Methods 另给"
                    "15 倍质量硫与升温速率，判 SYNTHESIZED。monomers 里只能列前驱骨架 TTI-COF（不是小分子单体）："
                    "TTT-COF 真正的配体（三嗪三胺 + 二醛连接体）与前驱的合成都不在本 brief，"
                    "known_monomers_from_figures 为空 → smiles null。"
                    "因配体不明、配方无法独立复现，不新建库记录（否则只能得到无配体空壳）；"
                    "旧结果建过 TTT-COF 记录，若库中已有可保留、待补 SI。",
    }, {
        "material_name_in_paper": "PBT-COF (pyrene tetra(phenyl) biphenyl thiazole COF)",
        "status": "SYNTHESIZED",
        "evidence_section": "Methods 'Synthesis.'（'TTT-COF and PBT-COF: The respective imine COF …'）",
        "evidence_quote": q_pbt,
        "monomers": monos_pbt,
        "conditions": cond_psm,
        "new_records": [], "share_recipe_with": [], "si_only": False, "confidence": "medium",
        "notes_zh": "Methods 把 TTT-COF 与 PBT-COF 写在同一节、同一配方（'The respective imine COF …'），"
                    "正文另写 'we performed the reaction on the Pyrene tetra(phenyl) biphenyl imine-COF "
                    "(PBI-COF …), which was transformed to … (PBT-COF)'，判 SYNTHESIZED。"
                    "monomers 只有前驱 PBI-COF，配体结构不在 brief、白名单为空 → smiles null；"
                    "不新建库记录，理由同 TTT-COF。",
    }, {
        "material_name_in_paper": "rs-TTI-COF (randomly stacked TTI-COF)",
        "status": "CITED_ONLY",
        "evidence_section": "Results, 'Structural analysis of TTI-COF and TTT-COF'（对比 rs-TTI-COF 的堆叠）",
        "evidence_quote": q_rs,
        "monomers": [],
        "conditions": {"solvents": [], "temperature": None, "time": None, "catalyst": None,
                       "method": "brief 里 Methods 的 'Randomly stacked Triazine triazine triphenyl imine COF "
                                 "(rs-TTI-COF): TT-' 一句在 'TT-' 处被截断，后面没有任何条件，故不给配方。"},
        "new_records": [], "share_recipe_with": [], "si_only": True, "confidence": "medium",
        "notes_zh": "rs-TTI-COF 确实由本文合成（正文说 'due to the altered synthesis conditions (see Methods "
                    "section)'），但新 brief 的 Methods 段在 'rs-TTI-COF): TT-' 处截断，"
                    "既没有溶剂也没有温度/时间 → 按红线不能判 SYNTHESIZED（无逐字条件）。"
                    "需补 SI/原文 Methods 中 rs-TTI-COF 一段（TT-CHO + TT-NH2、溶剂、催化剂、温度、时间）。",
    }]

    return {"doi": b["doi"], "safe": safe,
            "paper_title_zh": "亚胺键向噻唑键共价有机框架的拓扑化学转化及其真实结构解析",
            "review_paper": False, "materials": mats,
            "missed_zh": "PBI-COF（PBT-COF 的前驱，Supplementary Fig. 6）只被提及、其合成引用文献 32，"
                         "未单独立项；TT-CHO / TT-NH2 等小分子单体在 brief 中没有任何制备段。",
            "revision_zh": [
                "TTI-COF：旧 CITED_ONLY → 新 CITED_ONLY（不变），但引文换成本文 Introduction 的 "
                "'In this work, we investigate the topochemical conversion of the triphenyl triazine imine "
                "COF (TTI-COF)4,23 …'；依据 block = Introduction。旧引文虽仍可命中，但内容夹带 TTT-COF 的合成，"
                "用作 TTI-COF 的 CITED_ONLY 证据不干净。",
                "TTT-COF：旧 SYNTHESIZED（引文 = Methods 段，含 '155 °C … 350 °C'）→ 新 SYNTHESIZED，"
                "引文改用正文第一人称句 'we synthesized TTT-COF in two successive steps …'（Results, "
                "'Post-synthetic locking' 段），配体层补 'TTI-COF (imine-linked precursor)' 并说明它不是小分子单体。",
                "PBT-COF：旧 SYNTHESIZED、monomers 为空 → 新 SYNTHESIZED，monomers 补前驱 PBI-COF"
                "（smiles 仍 null，白名单为空），并写明为何不建库记录。",
                "TTT-COF / PBT-COF：旧各建 1 条 new_record（ligands 里塞了 'TTI-COF' + 'elemental sulfur'，"
                "sulfur 不是配体）→ 新 new_records 清空，理由：配体不在 brief、配方不能独立复现。",
                "rs-TTI-COF：旧 SYNTHESIZED（monomers = TT-CHO + TT-NH2，建了 new_record）→ 新 CITED_ONLY；"
                "依据：新 brief 的 Methods 'rs-TTI-COF): TT-' 处截断，无任何条件可逐字引用。",
            ]}


def main():
    builders = [build_ange, build_nchem, build_ncomms, build_s41467]
    for bf in builders:
        d = bf()
        p = os.path.join(ROOT, "traces_SIM", d["safe"], "extract.json")
        assert os.path.isdir(os.path.dirname(p)), p
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        n_syn = sum(1 for m in d["materials"] if m["status"] == "SYNTHESIZED")
        n_rec = sum(len(m["new_records"]) for m in d["materials"])
        print("%-30s materials=%d SYNTH=%d new_records=%d -> %s"
              % (d["safe"], len(d["materials"]), n_syn, n_rec, p))


if __name__ == "__main__":
    main()
