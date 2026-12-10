# -*- coding: utf-8 -*-
"""Build traces_SIM/extract.json for SI-main batch group 2."""
import json, os, io, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BRIEF = os.path.join(ROOT, "briefs")
OUT = os.path.join(ROOT, "traces_SIM")


def load(safe):
    with io.open(os.path.join(BRIEF, safe + ".json"), encoding="utf-8") as f:
        return json.load(f)


def mkq(p, start, stop=None, n=None, occ=0, allow_marker=False):
    """Return a verbatim substring of p starting at the occ-th occurrence of start."""
    i = -1
    for _ in range(occ + 1):
        i = p.find(start, i + 1)
    assert i >= 0, "start not found: %r" % start[:40]
    if stop is not None:
        j = p.find(stop, i)
        assert j >= 0, "stop not found: %r" % stop[:40]
        q = p[i:j + len(stop)]
    else:
        q = p[i:i + n]
    if not allow_marker:
        assert "=====" not in q, "quote crosses a section marker"
    assert 150 <= len(q) <= 600, "quote length %d" % len(q)
    return q


NULLC = {"solvents": [{"name": "NA", "volume_or_ratio": "NA"}],
         "temperature": None, "time": None, "catalyst": None,
         "method": ""}

AEM1 = "Oc1cc2c(cc1O)C#Cc1cc(O)c(O)cc1C#Cc1cc(O)c(O)cc1C#C2"          # C24H12O6, smaller
AEM2 = ("Oc1c(O)c2ccc3c#cc4ccc5c(O)c(O)c6ccc(c#cc7ccc8c(O)c(O)c9ccc(c#cc%10ccc1c(c%10)"
        "c2c3)cc9c8c7)cc6c5c4")                                        # C48H24O6, larger
TPEBA = "OB(O)c1ccc(C(=C(c2ccc(B(O)O)cc2)c2ccc(B(O)O)cc2)c2ccc(B(O)O)cc2)cc1"
THB = "Oc1cc(O)c(O)cc1O"
PROT = ("CC(C)(C)[Si](C)(C)ON(C(=O)OCC[Si](C)(C)C)c1ccc(-c2c3nc(c(-c4ccc(N(O[Si](C)(C)C(C)(C)C)"
        "C(=O)OCC[Si](C)(C)C)cc4)c4ccc([nH]4)c(-c4ccc(N(O[Si](C)(C)C(C)(C)C)C(=O)OCC[Si](C)(C)C)"
        "cc4)c4nc(c(-c5ccc(N(O[Si](C)(C)C(C)(C)C)C(=O)OCC[Si](C)(C)C)cc5)c5ccc2[nH]5)C=C4)C=C3)cc1")

# ---------------------------------------------------------------- P1
def p1():
    safe = "10.1039_c5sc00894h"
    b = load(safe)
    p = b["paper_excerpt"]
    q_head = mkq(p, "Scheme 1\nSynthesis of COFs containing AEMs.", stop="Edge Article")
    q_conc = mkq(p, "We have demonstrated that arylene-ethynylene macrocycles", stop="microwave heating.")

    common_note = (u"依据: 正文 \"experimental\" 仅保留小节标题 \"Synthesis of COFs containing AEMs.\" 与 Scheme 1 图题，"
                   u"投料量、溶剂、温度、时间在 PDF 文本中全部缺失（该处直接跳到 PXRD 建模段落）。"
                   u"需要 SI: 'Synthesis of COFs containing AEMs'（Electronic Supplementary Information, "
                   u"Chem. Sci. 2015, 6, 4049–4053），即 'Synthesis of AEM-COF-1' / 'Synthesis of AEM-COF-2' 小节。"
                   u"单体 SMILES 取自结构图白名单；按 Table 1 孔径 34 Å (COF-1) < 39 Å (COF-2) 与正文 "
                   u"\"pore size can be effectively expanded by using larger size of the macrocycles\" 推断 "
                   u"C24H12O6=AEM-1、C48H24O6=AEM-2。硼酸共单体身份文中未给出（Scheme 1 图未提供文本），故留 null。")

    cond = {"solvents": [{"name": "NA", "volume_or_ratio": "NA"}],
            "temperature": None, "time": None, "catalyst": None,
            "method": ("Solvothermal condensation (the conclusions state the COFs were obtained either under "
                       "conventional solvothermal conditions or microwave heating); charges, solvent, "
                       "temperature and time are not present in the extracted text (ESI only).")}

    mats = []
    for name, smi, q, sec, extra in [
        ("AEM–COF-1", AEM1, q_head, "===== inline procedure @10137 ===== (Scheme 1: Synthesis of COFs containing AEMs)",
         u"AEM–COF-1 孔径 34 Å，用较小宏环 AEM-1。"),
        ("AEM–COF-2", AEM2, q_conc, "Conclusions / experimental (Synthesis of COFs containing AEMs; Scheme 1)",
         u"AEM–COF-2 孔径 39 Å，用较大宏环 AEM-2；结论段明确\"either under conventional solvothermal conditions or microwave heating\"。"),
    ]:
        ligands = [
            {"name": name.replace("COF", "AEM").replace("AEM–AEM", "AEM") if False else ("AEM-1" if smi == AEM1 else "AEM-2"),
             "amount": "NA", "molar_ratio": None, "smiles": smi},
            {"name": "boronic acid co-monomer", "amount": "NA", "molar_ratio": None, "smiles": None},
        ]
        mats.append({
            "material_name_in_paper": name,
            "status": "SYNTHESIZED",
            "evidence_section": sec,
            "evidence_quote": q,
            "monomers": [{"name": l["name"],
                          "full_name": ("tritopic arylene-ethynylene macrocycle (catechol-bearing, %s)" %
                                        ("C24H12O6" if smi == AEM1 else "C48H24O6")) if l["smiles"] else
                                       "aryl boronic acid linker (identity not given in the extracted text)",
                          "amount": "NA", "molar_ratio": None, "smiles": l["smiles"]} for l in ligands],
            "conditions": json.loads(json.dumps(cond)),
            "new_records": [{"cof_name": name,
                             "ligands": [{"name": l["name"], "amount": "NA", "molar_ratio": "NA", "smiles": l["smiles"]}
                                         for l in ligands],
                             "conditions": json.loads(json.dumps(cond)),
                             "why": u"库中无 %s 记录；Chem. Sci. 2015, 6, 4049（DOI 10.1039/c5sc00894h）首次以宏环为节点制备" % name}],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "low",
            "notes_zh": extra + common_note,
        })
    return {"doi": b["doi"], "safe": safe,
            "paper_title_zh": u"基于形状持久性芳基-乙炔基大环的介孔二维共价有机框架",
            "review_paper": False, "materials": mats, "missed_zh": ""}


# ---------------------------------------------------------------- P2
def p2():
    safe = "10.1038_nchem.2444"
    b = load(safe)
    p = b["paper_excerpt"]

    q_tab_s9 = mkq(p, "Table\t\n \xa0S9.", stop="1608")
    q_s4 = mkq(p, "Figure\t\n \xa0 S4", n=430)
    q_s4b = mkq(p, "3PA-\xad‐2P\t\n \xa0COF\t\n \xa0(a)", stop="COF\t\n \xa0(d).")
    q_s5 = mkq(p, "Figure\t\n \xa0 S5", n=380)
    q_s6 = mkq(p, "Figure\t\n \xa0S6", n=330)
    q_s7 = mkq(p, "Figure\t\n \xa0S7", n=330)
    q_s10 = mkq(p, "Figure\t\n \xa0S10", n=300)

    cond = {"solvents": [{"name": "NA", "volume_or_ratio": "NA"}],
            "temperature": None, "time": None, "catalyst": None,
            "method": ("Acid-catalysed solvothermal condensation of the amine vertex with the dialdehyde linker "
                       "(conditions in SI); no charges, solvent, temperature or time appear in the extracted text.")}
    base_note = (u"本条为 SI-only：brief 的 paper_excerpt 全部是 SI 的 PXRD/FT-IR/UV-vis/TGA 表征页，"
                 u"目录中 'B Synthetic procedures'（S2–S4）的正文未被节选，因此投料/溶剂/温度/时间一律 null，未作任何估算。"
                 u"需要 SI: 'B Synthetic procedures'（S2–S4）中对应小节，例如 'Synthesis of 4PE-2P COF'、"
                 u"'Synthesis of 3PA-TT COF'、'Synthesis of 3PB-TT COF'。单体名称只能取文中出现的缩写"
                 u"（1P/2P/3P/TT/4PE/3PA/3PB），SMILES 因结构图未解析（known_monomers_from_figures 为空）全部 null。")

    specs = [
        ("4PE-1P COF", "4PE vertex", "1P linker", q_tab_s9, "SI Table S9 (C=N stretching of the 4PE-based COFs)", u"C=N 1618 cm-1。"),
        ("4PE-2P COF", "4PE vertex", "2P linker", q_s6, "SI Figure S6 caption (stability tests of the 4PE-2P COF)", u"SI 图 S6 对 4PE-2P COF 做溶剂/水稳定性测试。"),
        ("4PE-3P COF", "4PE vertex", "3P linker", q_s7, "SI Figure S7 caption (stability tests of the 4PE-3P COF)", u"SI 图 S7 对 4PE-3P COF 做溶剂/水稳定性测试。"),
        ("4PE-TT COF", "4PE vertex", "TT linker", q_s10, "SI Figure S10 caption (FT-IR of the 4PE-based COFs)", u"SI 图 S10 给出 4PE 系列 COF 的 FT-IR。"),
        ("3PA-2P COF", "3PA (triphenylamine)", "2P linker", q_s4, "SI Figure S4 caption (PXRD of the 3PA-based COFs)", u"SI 图 S4 给出 3PA-2P 的实验与 Pawley 精修 PXRD。"),
        ("3PA-TT COF", "3PA (triphenylamine)", "TT linker", q_s4b, "SI Figure S4 caption (PXRD of the 3PA-based COFs)", u"SI 图 S4 同时给出 3PA-TT 的 PXRD。"),
        ("3PB-TT COF", "3PB (triphenylbenzene)", "TT linker", q_s5, "SI Figure S5 caption (PXRD of the 3PB-TT COF)", u"SI 图 S5 给出 3PB-TT 的 PXRD 与模拟结构。"),
    ]

    mats = []
    for name, v1, v2, q, sec, extra in specs:
        ligands = [{"name": v1, "amount": "NA", "molar_ratio": None, "smiles": None},
                   {"name": v2, "amount": "NA", "molar_ratio": None, "smiles": None}]
        mats.append({
            "material_name_in_paper": name,
            "status": "SYNTHESIZED",
            "evidence_section": sec,
            "evidence_quote": q,
            "monomers": [{"name": l["name"],
                          "full_name": ("tetraphenylethylene-based tetratopic vertex (abbreviation only in text)" if l["name"].startswith("4PE")
                                        else l["name"]),
                          "amount": "NA", "molar_ratio": None, "smiles": None} for l in ligands],
            "conditions": json.loads(json.dumps(cond)),
            "new_records": [{"cof_name": name,
                             "ligands": [{"name": l["name"], "amount": "NA", "molar_ratio": "NA", "smiles": None} for l in ligands],
                             "conditions": json.loads(json.dumps(cond)),
                             "why": u"库中无 %s 记录（Nat. Chem. 2016, 8, 310；DOI 10.1038/nchem.2444）" % name}],
            "share_recipe_with": [],
            "si_only": True,
            "confidence": "low",
            "notes_zh": extra + base_note,
        })
    return {"doi": b["doi"], "safe": safe,
            "paper_title_zh": u"为生成高结晶度共价有机框架而设计的分子对接位点",
            "review_paper": False, "materials": mats, "missed_zh": ""}


# ---------------------------------------------------------------- P3
def p3():
    safe = "10.1021_jacs.6b02700"
    b = load(safe)
    p = b["paper_excerpt"]
    q = mkq(p, "We designed an AIE-active tetraphenylethene", stop="crystallites in 71% isolated")

    cond = {"solvents": [{"name": "1,4-dioxane", "volume_or_ratio": "1/1 (v/v) with mesitylene"},
                         {"name": "mesitylene", "volume_or_ratio": "1/1 (v/v) with 1,4-dioxane"}],
            "temperature": {"value": 90, "unit": "°C"},
            "time": {"value": 3, "unit": "d"},
            "catalyst": None,
            "method": ("Solvothermal condensation of TPEBA with THB in dioxane/mesitylene (1/1 by vol.) at 90 °C "
                       "for 3 days, giving light-yellow crystallites in 71% isolated yield (no catalyst stated).")}
    lig = [{"name": "TPEBA", "amount": "NA", "molar_ratio": "NA", "smiles": TPEBA},
           {"name": "THB", "amount": "NA", "molar_ratio": "NA", "smiles": THB}]
    mat = {
        "material_name_in_paper": "TPE-Ph COF",
        "status": "SYNTHESIZED",
        "evidence_section": "===== inline procedure @2009 =====",
        "evidence_quote": q,
        "monomers": [
            {"name": "TPEBA", "full_name": "tetrakis(4-boronophenyl)ethene / TPE-cored tetraboronic acid",
             "amount": "NA", "molar_ratio": None, "smiles": TPEBA},
            {"name": "THB", "full_name": "1,2,4,5-tetrahydroxybenzene",
             "amount": "NA", "molar_ratio": None, "smiles": THB},
        ],
        "conditions": cond,
        "new_records": [{"cof_name": "TPE-Ph COF", "ligands": lig,
                         "conditions": json.loads(json.dumps(cond)),
                         "why": u"库中无 TPE-Ph COF 记录（JACS 2016, 138, 5797；DOI 10.1021/jacs.6b02700）"}],
        "share_recipe_with": [],
        "si_only": False,
        "confidence": "high",
        "notes_zh": (u"正文明确给出第一人称投料叙述：TPEBA + THB，dioxane/mesitylene = 1/1 (v/v)，90 °C，3 天，"
                     u"71% 分离产率（产率句与 'yield (SI)' 被分页截断，见原文 '…71% isolated' 下一页接 'yield (SI)'）。"
                     u"具体投料量（mg/mmol）未在主文出现，需要 SI: 'Materials and methods' / 'Syntheses and characterizations'（S1–S5）。"
                     u"文中另报道同一批 COF 反应 3/10/20/30 天的晶体生长实验（仅形貌不同），不另立材料。"
                     u"TPE 小分子模型化合物（quantum yield 15%）不是 COF，未列入。"),
    }
    return {"doi": b["doi"], "safe": safe, "paper_title_zh": u"高发光共价有机框架",
            "review_paper": False, "materials": [mat], "missed_zh": ""}


# ---------------------------------------------------------------- P4
def p4():
    safe = "10.1039_c6ce00168h"
    b = load(safe)
    p = b["paper_excerpt"]
    q1 = mkq(p, "To\nsynthesize\nPOR-COF", stop="as shown in Scheme 1.", occ=1)
    q2 = mkq(p, "The sample was prepared by im-", stop="70 °C overnight.")

    cond1 = {"solvents": [{"name": "THF", "volume_or_ratio": "NA"}],
             "temperature": None, "time": None, "catalyst": None,
             "method": ("Room-temperature homogeneous solution-phase reaction: the protected "
                        "tetrakis(arylhydroxylamine)porphyrin is treated with 16 equiv of 1 M TBAF in THF at room "
                        "temperature, giving tetrakis(arylhydroxylamine)porphyrin that oxidises in situ to the "
                        "tetrakis(arylnitroso)porphyrin and polymerises into POR-COF; reaction time not stated.")}
    lig1 = [{"name": "1 (protected porphyrin precursor)", "amount": "NA", "molar_ratio": "NA", "smiles": PROT},
            {"name": "TBAF", "amount": "16 equiv (1 M in THF)", "molar_ratio": "NA", "smiles": None}]
    m1 = {
        "material_name_in_paper": "POR-COF",
        "status": "SYNTHESIZED",
        "evidence_section": "===== inline procedure @3669 =====",
        "evidence_quote": q1,
        "monomers": [
            {"name": "1", "full_name": "protected tetrakis(arylhydroxylamine)porphyrin (Teoc/TBS-protected precursor)",
             "amount": "NA", "molar_ratio": None, "smiles": PROT},
            {"name": "TBAF", "full_name": "tetrabutylammonium fluoride (deprotection reagent, 1 M in THF)",
             "amount": "16 equiv", "molar_ratio": None, "smiles": None},
        ],
        "conditions": cond1,
        "new_records": [{"cof_name": "POR-COF", "ligands": lig1,
                         "conditions": json.loads(json.dumps(cond1)),
                         "why": u"库中无 POR-COF 记录（CrystEngComm 2016, 18, 4259；DOI 10.1039/c6ce00168h）"}],
        "share_recipe_with": [],
        "si_only": False,
        "confidence": "medium",
        "notes_zh": (u"正文有第一人称制备叙述：由四(p-溴苯基)卟啉按文献制得保护的四(芳基羟胺)卟啉 (1)，再于室温下用 16 当量 1 M TBAF/THF 脱保护，"
                     u"原位生成四(芳基亚硝基)卟啉并经偶氮二氧键 (–ON=NO–) 自聚得到 POR-COF。"
                     u"未给出反应时间、浓度与纯化方式 → time=null；\"room temperature\" 不折算数值，temperature=null，原话写入 method。"
                     u"本体是单组分卟啉自聚（单节点），第二条 monomer 实为脱保护试剂 TBAF，已在 full_name 标注，非骨架配体。"
                     u"需要 SI: 'Detailed experimental procedures'（ESI, DOI 10.1039/c6ce00168h）中的 'Synthesis of POR-COF'（含时间、浓度、活化条件）。"),
    }
    cond2 = {"solvents": [{"name": "n-hexane", "volume_or_ratio": "NA"}],
             "temperature": None, "time": {"value": 30, "unit": "h"}, "catalyst": None,
             "method": ("Post-synthetic doping: POR-COF is immersed in an n-hexane solution of I2 for 30 h at ambient "
                        "temperature, filtered, washed repeatedly with n-hexane and dried in an oven at 70 °C overnight.")}
    lig2 = [{"name": "POR-COF (host)", "amount": "NA", "molar_ratio": "NA", "smiles": None},
            {"name": "I2 (dopant)", "amount": "NA", "molar_ratio": "NA", "smiles": None}]
    m2 = {
        "material_name_in_paper": "I2-doped POR-COF",
        "status": "SYNTHESIZED",
        "evidence_section": "===== experimental =====",
        "evidence_quote": q2,
        "monomers": [
            {"name": "POR-COF", "full_name": "azodioxy-linked porphyrin COF (host framework)",
             "amount": "NA", "molar_ratio": None, "smiles": None},
            {"name": "I2", "full_name": "molecular iodine (charge-transfer dopant)", "amount": "NA",
             "molar_ratio": None, "smiles": None},
        ],
        "conditions": cond2,
        "new_records": [{"cof_name": "I2-doped POR-COF", "ligands": lig2,
                         "conditions": json.loads(json.dumps(cond2)),
                         "why": u"库中无 I2 掺杂 POR-COF（CrystEngComm 2016, 18, 4259）后修饰材料记录"}],
        "share_recipe_with": [],
        "si_only": False,
        "confidence": "medium",
        "notes_zh": (u"后修饰/掺杂产物，单独成条。原文：n-hexane 的 I2 溶液中浸泡 30 小时，过滤、n-hexane 多次洗涤，70 °C 烘箱过夜。"
                     u"浸泡温度未写（室温）→ temperature=null（70 °C 仅为干燥温度，已写入 method，未当作反应温度以免误标）。"
                     u"I2 浓度未给出 → amount=NA。电导率由 4.6×10^-11 升至 1.52×10^-7 S cm^-1（原文数据，非合成条件）。"),
    }
    return {"doi": b["doi"], "safe": safe,
            "paper_title_zh": u"一种新型偶氮二氧基连接的卟啉基半导体共价有机框架及其 I2 掺杂增强的光电导性",
            "review_paper": False, "materials": [m1, m2],
            "missed_zh": u"文中另提及 tetrakis(p-bromophenyl)porphyrin 与保护的四(芳基羟胺)卟啉 (1) 为前驱体（非 COF），未单列。"}


# ---------------------------------------------------------------- P5
def p5():
    safe = "10.1021_jacs.6b08377"
    b = load(safe)
    p = b["paper_excerpt"]
    q1 = mkq(p, "The synthesis of 1 and 2 was partially supported", stop="0047.")
    q2 = mkq(p, "al also \nexhibits enhanced stability", stop="by covalent bonds.")

    cond = {"solvents": [{"name": "NA", "volume_or_ratio": "NA"}],
            "temperature": None, "time": None, "catalyst": None,
            "method": ("Not determinable from the extracted text: the manuscript body (results/discussion and any "
                       "experimental details) is missing from this excerpt, which contains only the title page and the "
                       "final page; preparation is described only in the SI.")}
    note = (u"证据极弱：brief 的 paper_excerpt 仅含首末页（题录、参考文献、图 3 图题、致谢），正文与实验部分整体缺失，"
            u"因此没有任何投料/溶剂/温度/时间可引用，全部 null。仅凭致谢 \"The synthesis of 1 and 2 …\" 与 "
            u"\"The oxidation …\" 判定 1 与 1' 为本文自制。需要 SI: 'Synthesis of 1'、'Synthesis of 2'、"
            u"'Oxidation of 1 to 1''（ACS Supporting Information, DOI 10.1021/jacs.6b08377），以及正文 Results and Discussion。"
            u"单体完全未知（known_monomers_from_figures 为空），SMILES 全部 null。")

    m1 = {
        "material_name_in_paper": "1 (imine-linked COF)",
        "status": "SYNTHESIZED",
        "evidence_section": "===== experimental ===== (ACKNOWLEDGMENT / Figure 3 caption)",
        "evidence_quote": q1,
        "monomers": [{"name": "NA", "full_name": "amine building block (not given in excerpt)", "amount": "NA",
                      "molar_ratio": None, "smiles": None},
                     {"name": "NA", "full_name": "aldehyde building block (not given in excerpt)", "amount": "NA",
                      "molar_ratio": None, "smiles": None}],
        "conditions": json.loads(json.dumps(cond)),
        "new_records": [{"cof_name": "1 (imine-linked COF)", "ligands": [
            {"name": "NA", "amount": "NA", "molar_ratio": "NA", "smiles": None},
            {"name": "NA", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
            "conditions": json.loads(json.dumps(cond)),
            "why": u"库中无该 imine-linked COF（文内编号 1，JACS 2016, 138, 15519；DOI 10.1021/jacs.6b08377）记录"}],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "low",
        "notes_zh": u"编号 1 为亚胺键 COF（原文以 \"the corresponding imine-linked framework\" 指代）；" + note,
    }
    m2 = {
        "material_name_in_paper": "1′ (amide-linked COF)",
        "status": "SYNTHESIZED",
        "evidence_section": "===== inline procedure @14651 =====",
        "evidence_quote": q2,
        "monomers": [{"name": "1", "full_name": "imine-linked COF precursor (post-synthetic oxidation substrate)",
                      "amount": "NA", "molar_ratio": None, "smiles": None},
                     {"name": "oxidant", "full_name": "oxidant used for linkage conversion (not given in excerpt)",
                      "amount": "NA", "molar_ratio": None, "smiles": None}],
        "conditions": json.loads(json.dumps(cond)),
        "new_records": [{"cof_name": "1′ (amide-linked COF)", "ligands": [
            {"name": "1 (imine COF)", "amount": "NA", "molar_ratio": "NA", "smiles": None},
            {"name": "oxidant", "amount": "NA", "molar_ratio": "NA", "smiles": None}],
            "conditions": json.loads(json.dumps(cond)),
            "why": u"库中无该酰胺键 COF（文内编号 1′，由 1 后合成氧化得到；DOI 10.1021/jacs.6b08377）记录"}],
        "share_recipe_with": [],
        "si_only": True,
        "confidence": "low",
        "notes_zh": (u"1′ 为 1 经连接键化学转化（亚胺→酰胺）所得，属后修饰产物，单独成条；"
                     u"正文仅存 \"also exhibits enhanced stability under aqueous acidic and basic conditions relative to the "
                     u"corresponding imine-linked framework\" 与图 3（1′ 与 1 在 12 M HCl / 1 M NaOH 中 24 h 后的 PXRD 对比）可证其存在。" + note),
    }
    return {"doi": b["doi"], "safe": safe, "paper_title_zh": u"共价有机框架中连接键的化学转化",
            "review_paper": False, "materials": [m1, m2],
            "missed_zh": (u"文中另出现编号 2（致谢 \"The synthesis of 1 and 2\"，推测为小分子模型化合物或第二个亚胺 COF），"
                          u"brief 未给出其结构/性质描述，无法判定是否为 COF，故未建条；需正文 Results 与 SI 确认。")}


def main():
    for fn in (p1, p2, p3, p4, p5):
        d = fn()
        safe = d["safe"]
        outdir = os.path.join(OUT, safe)
        if not os.path.isdir(outdir):
            os.makedirs(outdir)
        path = os.path.join(outdir, "extract.json")
        with io.open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False, indent=1))
        print("wrote", path)


if __name__ == "__main__":
    main()
