# -*- coding: utf-8 -*-
"""One-off helper (UNIQUE name; MY 4 SI-round papers only): build
traces_SI/<safe>/extract.json for
  10.1021_acsmaterialslett.4c01273
  10.1021_jacs.0c04594
  10.1021_jacs.0c10482
  10.1021_jacs.1c11987

evidence_quote strings are SLICED programmatically from the brief's paper_excerpt /
si_excerpt (or, when the brief window truncates them, the local full SI/main text) so
they stay byte-for-byte verbatim; only whitespace runs are collapsed to single spaces,
which squash()/chunk-coverage ignore anyway. A slice never crosses '===== ... ====='.

si_only is AUTO-derived: true iff the quote is NOT fully covered by the brief's
si_excerpt window (matches the AGENT_PROMPT_SI.md definition and the self-check).
"""
import copy, json, os, re, sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def load(safe):
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    src = {"paper_excerpt": norm(b.get("paper_excerpt")), "si_excerpt": norm(b.get("si_excerpt"))}
    for key, p in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
                   ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
        src[key] = norm(open(p, encoding="utf-8", errors="ignore").read()) if os.path.exists(p) else ""
    return b, src


def cut(src, a, b):
    for i in range(len(src)):
        if not src.startswith(a, i):
            continue
        j = src.find(b, i)
        if j < 0:
            continue
        out = src[i:j + len(b)]
        if "=====" not in out:
            return out
    raise AssertionError("no marker-free slice for anchors: %r ... %r" % (a, b))


PRIORITY = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
ORIG = {}
BRIEFS = {}


def slice_quote(safe, a, b):
    src = ORIG[safe]
    for key in PRIORITY:
        text = src.get(key) or ""
        if not text:
            continue
        try:
            return cut(text, a, b), key
        except AssertionError:
            continue
    raise AssertionError("quote anchors found in no source for %s: %r" % (safe, a[:60]))


def chunks(q):
    sq = squash(q)
    return [c for c in (sq[i:i + 24] for i in range(0, len(sq), 24)) if len(c) >= 12]


def covered(q, hay):
    return all(c in hay for c in chunks(q))


def Q(safe, a, b):
    """Return the verbatim quote and its auto si_only flag (not covered by si_excerpt)."""
    q, key = slice_quote(safe, a, b)
    si_only = not covered(q, squash(ORIG[safe]["si_excerpt"]))
    return q, si_only


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time,
            "catalyst": catalyst, "method": method}


def T(v, u="°C"):
    return {"value": v, "unit": u}


def H(v, u):
    return {"value": v, "unit": u}


def M(name, status, sect, qpack, monomers, conditions, share=None, conf="medium", notes=""):
    quote, si_only = qpack
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


def write(safe, obj):
    d = os.path.join(WORK, "traces_SI", safe)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(obj["materials"]), "materials")


SAFES = ["10.1021_acsmaterialslett.4c01273", "10.1021_jacs.0c04594",
         "10.1021_jacs.0c10482", "10.1021_jacs.1c11987"]
for _s in SAFES:
    _b, _src = load(_s)
    BRIEFS[_s] = _b
    ORIG[_s] = _src

# =====================================================================
# 1) Bi4O5Br2/COF S-scheme heterojunction for H2O2 photosynthesis
# =====================================================================
S1 = "10.1021_acsmaterialslett.4c01273"
SEC1 = "Supporting Information, 2. Experimental Details - Synthesis of"
Q_BIO = Q(S1, "Synthesis of Bi4O5Br2. Bi(NO3)3", "the precipitate was dried at 70 °C for 24 h.")
Q_TTD = Q(S1, "Synthesis of TTD-COF. TTB (12.59 mg, 0.032 mmol)",
          "A light yellow powder was obtained with a yield of 88.5%.")
Q_BIT = Q(S1, "Synthesis of Bi4O5Br2/COF composites. Bi4O5Br2 (5.54 mg for BIT4",
          "The solid was dried under vacuum at 60 °C for 24 h.")

C_TTD = cond(solvents=[{"name": "dioxane", "volume_or_ratio": "0.5 mL"},
                       {"name": "mesitylene", "volume_or_ratio": "0.5 mL"}],
             temperature=T(120), time=H(3, "days"),
             catalyst={"name": "HAc (6 M)", "amount": "0.1 mL"},
             method=("solvothermal imine (Schiff-base) polycondensation in a 10 mL ampoule tube: TTB + DTA in "
                     "dioxane/mesitylene with 6 M acetic acid, sonicated, sealed after three freeze-pump-thaw "
                     "cycles, heated at 120 °C for 3 days; light yellow precipitate collected by centrifugation, "
                     "washed with tetrahydrofuran and ethanol, dried under vacuum at 60 °C for 24 h"))
C_BIT = copy.deepcopy(C_TTD)
C_BIT["method"] = ("one-pot solvothermal imine polycondensation carried out in the presence of Bi4O5Br2 to build "
                   "the Bi4O5Br2/COF S-scheme heterojunction: Bi4O5Br2 + TTB + DTA in dioxane/mesitylene with 6 M "
                   "acetic acid in a 10 mL ampoule tube, sealed after three freeze-pump-thaw cycles, heated at "
                   "120 °C for 3 days; light yellow precipitate washed with tetrahydrofuran and ethanol, dried "
                   "under vacuum at 60 °C for 24 h (same COF recipe as TTD-COF, Bi4O5Br2 loading varied)")

mats1 = [
    M("Bi4O5Br2", "SYNTHESIZED", SEC1 + " Bi4O5Br2", Q_BIO,
      [mono("Bi(NO3)3·5H2O", None, "727.61 mg, 1.5 mmol"),
       mono("KBr", None, "119 mg, 1 mmol")],
      cond(solvents=[{"name": "ethylene glycol", "volume_or_ratio": "5 mL"},
                     {"name": "ethanol", "volume_or_ratio": "15 mL"}],
           temperature=T(180), time=H(6, "h"), catalyst=None,
           method=("solvothermal synthesis in a 50 mL Teflon-lined stainless autoclave: Bi(NO3)3·5H2O dispersed in "
                   "ethylene glycol, KBr dispersed in ethanol, mixed and stirred 0.5 h, heated at 180 °C for 6 h; "
                   "washed with distilled water and ethanol, dried at 70 °C for 24 h")),
      conf="high",
      notes="无机共价组分（氯氧化铋），上一轮无 SI 时该材料既无制备段也无条件、被漏判或判 CITED_ONLY；本轮 SI 有逐字的 "
            "'Synthesis of Bi4O5Br2' 制备段：Bi(NO3)3·5H2O 727.61 mg/1.5 mmol + KBr 119 mg/1 mmol、乙二醇 5 mL/乙醇 15 mL、"
            "180 °C/6 h、70 °C 干燥 24 h，条件全部补齐，改判 SYNTHESIZED。它是 S 型异质结的无机对配体，不含醛/胺单体，"
            "故以两种无机前驱体作 monomers、catalyst 留 null。"),
    M("TTD-COF", "SYNTHESIZED", SEC1 + " TTD-COF", Q_TTD,
      [mono("TTB", "1,3,5-tris(4-formyl-phenyl)triazine", "12.59 mg, 0.032 mmol"),
       mono("DTA", "4-(4'-aminophenyl)-2,6-bis(4''-aminophenyl)pyridine", "11.28 mg, 0.032 mmol")],
      copy.deepcopy(C_TTD), conf="high",
      notes="上一轮无 SI 时 TTD-COF 只在正文点名、判 CITED_ONLY；本轮 SI 有逐字的 'Synthesis of TTD-COF'：醛单体 TTB "
            "12.59 mg/0.032 mmol + 胺单体 DTA 11.28 mg/0.032 mmol、二噁烷 0.5 mL/均三甲苯 0.5 mL、6 M HAc 0.1 mL、"
            "120 °C/3 days、三次冻抽-泵-融封管、88.5% 产率，两条门槛齐全，改判 SYNTHESIZED。引文里夹有一行 ACS 下载水印"
            "（Downloaded from pubs.acs.org...），照抄未删以保逐字；投料虽 0.032:0.032 但论文未写摩尔比，molar_ratio 留 null。"),
    M("BIT4", "SYNTHESIZED", SEC1 + " Bi4O5Br2/COF composites", Q_BIT,
      [mono("Bi4O5Br2", None, "5.54 mg"),
       mono("TTB", "1,3,5-tris(4-formyl-phenyl)triazine", "12.59 mg, 0.032 mmol"),
       mono("DTA", "4-(4'-aminophenyl)-2,6-bis(4''-aminophenyl)pyridine", "11.28 mg, 0.032 mmol")],
      copy.deepcopy(C_BIT), share=["BIT6", "BIT9"], conf="high",
      notes="复合物制备段逐字给出 Bi4O5Br2 5.54 mg（BIT4）+ TTB 12.59 mg/0.032 mmol + DTA 11.28 mg/0.032 mmol，溶剂/催化"
            "剂/温度/时间与 TTD-COF 一致，改判 SYNTHESIZED；BIT4/6/9 只差 Bi4O5Br2 投料量、其余条件完全相同，故三者互为"
            "同法制备（share_recipe_with）。复合物段未给产率，相应留空。"),
    M("BIT6", "SYNTHESIZED", SEC1 + " Bi4O5Br2/COF composites", Q_BIT,
      [mono("Bi4O5Br2", None, "3.69 mg"),
       mono("TTB", "1,3,5-tris(4-formyl-phenyl)triazine", "12.59 mg, 0.032 mmol"),
       mono("DTA", "4-(4'-aminophenyl)-2,6-bis(4''-aminophenyl)pyridine", "11.28 mg, 0.032 mmol")],
      copy.deepcopy(C_BIT), share=["BIT4", "BIT9"], conf="high",
      notes="同一段复合物制备，Bi4O5Br2 投料 3.69 mg（BIT6），COF 组分与条件与 BIT4/BIT9 完全相同、只比例不同，单独立条。"),
    M("BIT9", "SYNTHESIZED", SEC1 + " Bi4O5Br2/COF composites", Q_BIT,
      [mono("Bi4O5Br2", None, "2.21 mg"),
       mono("TTB", "1,3,5-tris(4-formyl-phenyl)triazine", "12.59 mg, 0.032 mmol"),
       mono("DTA", "4-(4'-aminophenyl)-2,6-bis(4''-aminophenyl)pyridine", "11.28 mg, 0.032 mmol")],
      copy.deepcopy(C_BIT), share=["BIT4", "BIT6"], conf="high",
      notes="同一段复合物制备，Bi4O5Br2 投料 2.21 mg（BIT9），COF 组分与条件与 BIT4/BIT6 相同、只比例不同，单独立条。"),
]
write(S1, {"doi": BRIEFS[S1]["doi"], "safe": S1,
           "paper_title_zh": "Bi4O5Br2与COF的S型异质结用于在空气和纯水中促进过氧化氢光生产",
           "review_paper": False, "materials": mats1,
           "missed_zh": (
               "本轮从 SI 补齐：Bi4O5Br2 的溶剂（乙二醇 5 mL/乙醇 15 mL）、温度 180 °C、时间 6 h；TTD-COF 与 BIT4/6/9 的"
               "溶剂（二噁烷 0.5 mL/均三甲苯 0.5 mL）、催化剂（6 M HAc 0.1 mL）、温度 120 °C、时间 3 days 与方法"
               "（封管溶剂热、三次冻抽-泵-融），并把它们从上一轮的 CITED_ONLY/漏判全部改判 SYNTHESIZED。"
               "SI 里 TTB 与 DTA 均为购买单体（Supplementary Materials 段列供应商），无制备段，只作 monomers。"
               "H2O2 检测方法（硫酸钛比色）、光催化产 H2O2 与光电化学（Mott-Schottky）测试均属表征/性能实验，不是合成，未立条；"
               "各复合物未给产率与摩尔比，相应字段留 null。")})

# =====================================================================
# 2) Vinylene-bridged 2D COFs via Knoevenagel condensation
# =====================================================================
S2 = "10.1021_jacs.0c04594"
SEC2 = "Supporting Information, 1. Materials and Methods - Synthetic procedure of"
Q_P3 = Q(S2, "Synthetic procedure of COF-p-3Ph", "yellow powder in 93% yield")
Q_P2 = Q(S2, "Synthetic procedure of COF-p-2Ph", "yellow powder in 98% yield")
Q_M3 = Q(S2, "Synthetic procedure of COF-m-3Ph", "yellow powder in 97% yield")

C_KN_PIP = cond(solvents=[{"name": "N,N-dimethylformamide (DMF)", "volume_or_ratio": "5 mL"},
                          {"name": "ortho-dichlorobenzene (o-DCB)", "volume_or_ratio": "5 mL"}],
                temperature=T(180), time={"value": "12 + 60", "unit": "hours"},
                catalyst={"name": "piperidine", "amount": "102.2 mg, 1.2 mmol"},
                method=("base-catalysed Knoevenagel condensation in a sealed 15-mL thick-wall pressure tube (Teflon nut, "
                        "glove box under Ar): tricyanomesitylene + dialdehyde + piperidine in DMF/o-DCB, sonicated 10 min "
                        "to a transparent solution, heated at 180 °C with stirring for 12 h then kept static at 180 °C "
                        "for a further 60 h; yellow precipitate filtered, washed with THF/acetone/methanol/DCM, dried at "
                        "60 °C for 12 h under vacuum"))
C_KN_DMA = copy.deepcopy(C_KN_PIP)
C_KN_DMA["catalyst"] = {"name": "dimethylamine", "amount": "1.0 mL of a 2 M solution in THF"}
C_KN_DMA["method"] = C_KN_PIP["method"].replace("piperidine in DMF/o-DCB", "dimethylamine in DMF/o-DCB")

mats2 = [
    M("COF-p-3Ph", "SYNTHESIZED", SEC2 + " COF-p-3Ph", Q_P3,
      [mono("TCM", "tricyanomesitylene", "39.0 mg, 0.20 mmol"),
       mono("DFPTP", "4,4''-diformyl-p-terphenyl", "85.9 mg, 0.30 mmol")],
      copy.deepcopy(C_KN_PIP), conf="high",
      notes="上一轮无 SI 时正文只有结果讨论、三个 COF 被判 CITED_ONLY；本轮 SI 有逐字的 'Synthetic procedure of COF-p-3Ph'："
            "TCM 39.0 mg/0.20 mmol + DFPTP 85.9 mg/0.30 mmol、DMF 5 mL/邻二氯苯 5 mL、催化剂哌啶 102.2 mg/1.2 mmol、"
            "180 °C 搅拌 12 h + 静置 60 h、93% 产率，两条门槛齐全，改判 SYNTHESIZED。brief 的 si_excerpt 窗口被截到这三个 "
            "COF 之后（只剩 OB-POP/g-C3N4 段），制备段只能从全量 SI 文件切，故 si_only=true。TCM:醛投料 0.20:0.30 但论文未写摩尔比，molar_ratio 留 null。"),
    M("COF-p-2Ph", "SYNTHESIZED", SEC2 + " COF-p-2Ph", Q_P2,
      [mono("TCM", "tricyanomesitylene", "39.0 mg, 0.20 mmol"),
       mono("DFBP", "4,4'-diformyl-1,1'-biphenyl", "63.1 mg, 0.30 mmol")],
      copy.deepcopy(C_KN_DMA), share=["COF-m-3Ph"], conf="high",
      notes="SI 制备段逐字给出 TCM 39.0 mg/0.20 mmol + DFBP 63.1 mg/0.30 mmol、DMF 5 mL/邻二氯苯 5 mL、催化剂二甲胺"
            "（THF 2 M 溶液 1.0 mL）、180 °C 12 h + 60 h、98% 产率，改判 SYNTHESIZED。与 COF-m-3Ph 除二醛（联苯 vs 三芳基）"
            "外条件完全相同（同催化剂、同溶剂、同温同时），故互为同法制备；与用哌啶的 COF-p-3Ph 催化剂不同，不共享。取自全量 SI，si_only=true。"),
    M("COF-m-3Ph", "SYNTHESIZED", SEC2 + " COF-m-3Ph", Q_M3,
      [mono("TCM", "tricyanomesitylene", "39.0 mg, 0.20 mmol"),
       mono("TFPB", "1,3,5-tris(4-formylphenyl)benzene", "78.1 mg, 0.2 mmol")],
      copy.deepcopy(C_KN_DMA), share=["COF-p-2Ph"], conf="high",
      notes="SI 制备段逐字给出 TCM 39.0 mg/0.20 mmol + TFPB 78.1 mg/0.2 mmol、DMF 5 mL/邻二氯苯 5 mL、催化剂二甲胺 1.0 mL "
            "（2 M in THF）、180 °C 12 h + 60 h、97% 产率，改判 SYNTHESIZED。与 COF-p-2Ph 同为二甲胺催化、溶剂/温度/时间一致，"
            "互为同法制备。取自全量 SI，si_only=true。"),
]
write(S2, {"doi": BRIEFS[S2]["doi"], "safe": S2,
           "paper_title_zh": "通过三氰基均三甲苯的Knoevenagel缩合构筑亚乙烯基桥联二维共价有机框架",
           "review_paper": False, "materials": mats2,
           "missed_zh": (
               "本轮把三个结晶 COF（p-3Ph/p-2Ph/m-3Ph）从 CITED_ONLY 改判 SYNTHESIZED，并补齐溶剂（DMF 5 mL/邻二氯苯 5 mL）、"
               "催化剂（哌啶或二甲胺，均见 SI 表 S1-S3 的 Catalyst 列）、温度 180 °C、时间（12 h 搅拌 + 60 h 静置）与方法"
               "（碱催化 Knoevenagel 缩合、封管、手套箱 Ar）。"
               "SI 另有 OB-POP-2/3/4（非晶拟体：TCM + 相应醛，哌啶 510.9 mg/6 mmol、DMF 20 mL、150 °C/72 h）与 g-C3N4"
               "（双氰胺 5 g、550 °C/4 h 焙烧）的制备段，但二者分别是无定形聚合物与氮化碳对照、非结晶 COF，未立条。"
               "单体 TCM/DFPTP/TFPB 按文献制备、DFBP 购买，均无本篇骨架制备段。光催化氧化羟基化芳硼酸的反应属性能测试，未提。")})

# =====================================================================
# 3) High-mobility semiconducting 2D c-COFs with p-type doping
# =====================================================================
S3 = "10.1021_jacs.0c10482"
SEC3 = "Supporting Information, Section A. Methods - Doping of MPc-pz COF"
Q_PAR = Q(S3, "MPc-pz COF were synthesized according to the previously reported procedure", "previously reported procedure.")
Q_ZN92 = Q(S3, "ZnPc-pz-I2: dopping was performed similar to a reported method",
           "the I2-doped COF (22.20 mg) was obtained with 9.2 wt% iodine.")
Q_CU = Q(S3, "CuPc-pz-I2: dopping was performed similar to ZnPc-pz-I2 COF", "similar to ZnPc-pz-I2 COF.")
Q_ZN47 = Q(S3, "ZnPc-pz-I2 (4.7 wt% I2): A vial (1.5 mL) with 22.40 mg",
           "to give ZnPc-pz-I2 (23.5 mg) with 4.7 wt% iodine.")

mats3 = [
    M("ZnPc-pz", "CITED_ONLY", SEC3 + " (opening line: parent COF made by literature procedure)", Q_PAR, [],
      cond(), conf="high",
      notes="母体酞菁 COF ZnPc-pz 由本组此前报道的方法（SI 引参考文献 1 = Ding 2011 Angew）制得，SI 明写 'MPc-pz COF were "
            "synthesized according to the previously reported procedure'，本篇没有它的制备段、单体或条件，只在掺杂段作底物点名，"
            "按门槛判 CITED_ONLY、条件留 null。该句只在全量 SI 文件里。"),
    M("CuPc-pz", "CITED_ONLY", SEC3 + " (opening line: parent COF made by literature procedure)", Q_PAR, [],
      cond(), conf="high",
      notes="同一段：CuPc-pz 与 ZnPc-pz 同用 MPc-pz 一句 'synthesized according to the previously reported procedure'，本篇"
            "无其制备段与条件，判 CITED_ONLY、条件留 null；它的碘掺杂产物 CuPc-pz-I2 由本篇 SI 单独成条。"),
    M("ZnPc-pz-I2", "SYNTHESIZED", SEC3, Q_ZN92,
      [mono("ZnPc-pz", "Zn phthalocyanine pyrazine COF", "20.15 mg"),
       mono("iodine", "I2", "30 g")],
      cond(solvents=None, temperature=None, time=H(28, "h"), catalyst=None,
           method=("postsynthetic p-type iodine (charge-transfer) doping of the preformed COF, a step distinct from "
                   "the framework synthesis: dried ZnPc-pz (20.15 mg) in a 1.5 mL vial placed in a 30 mL vial charged "
                   "with 30 g iodine, capped, wrapped with aluminium foil and kept in the dark at room temperature for "
                   "28 h; then dried under vacuum at 50 °C for 3 h to give the I2-doped COF (22.20 mg, 9.2 wt% iodine)")),
      share=["CuPc-pz-I2"], conf="high",
      notes="碘掺杂是独立的后修饰步骤、单独立条（不与母体 ZnPc-pz 合并、不抄文献骨架条件）。SI 逐字给出 ZnPc-pz 20.15 mg + "
            "碘 30 g、避光室温 28 h、50 °C 真空干燥 3 h、得 22.20 mg (9.2 wt% I2)。掺杂时间 28 h 来自 SI；温度栏留 null "
            "（掺杂写明 'room temperature' 无数值，50 °C 只是后续干燥温度），无溶剂、无催化剂故留 null。母体作单体列 ZnPc-pz，"
            "其化学全名论文未给故 full_name 自拟可读名。"),
    M("CuPc-pz-I2", "SYNTHESIZED", SEC3, Q_CU,
      [mono("CuPc-pz", "Cu phthalocyanine pyrazine COF", None),
       mono("iodine", "I2", None)],
      cond(solvents=None, temperature=None, time=H(28, "h"), catalyst=None,
           method=("postsynthetic iodine doping performed 'similar to ZnPc-pz-I2 COF' (same vapour doping protocol as "
                   "ZnPc-pz-I2: sealed vial with iodine, dark, room temperature ~28 h, then vacuum drying ~50 °C); the "
                   "SI gives no separate amounts/conditions for this sample")),
      share=["ZnPc-pz-I2"], conf="medium",
      notes="SI 一句 'CuPc-pz-I2: dopping was performed similar to ZnPc-pz-I2 COF' 明确与 ZnPc-pz-I2 同法，故改判 SYNTHESIZED "
            "并按同法填时间（28 h，取自被引用的 ZnPc-pz-I2 段），母体 CuPc-pz、碘投料量论文没给，amount 留 null；温度无数值留 null。"
            "confidence 记 medium（条件来自同法引用而非独立数值）。"),
    M("ZnPc-pz-I2 (4.7 wt% I2)", "SYNTHESIZED", SEC3, Q_ZN47,
      [mono("ZnPc-pz", "Zn phthalocyanine pyrazine COF", "22.40 mg"),
       mono("iodine", "I2", "15.6 g")],
      cond(solvents=None, temperature=T(30), time=None, catalyst=None,
           method=("postsynthetic iodine doping in a sand bath: ZnPc-pz (22.40 mg) in a 1.5 mL vial placed in a 20 mL "
                   "vial charged with 15.6 g iodine, capped, wrapped with aluminium foil and kept in a sand bath at "
                   "30 °C until the weight reached 25.7 mg (12.8 wt% I2), then stepwise vacuum desorption at 50 °C "
                   "(3 h, 8.6 wt%) and 60 °C (2.5 h) to give ZnPc-pz-I2 with 4.7 wt% iodine (23.5 mg)")),
      conf="high",
      notes="这是与 9.2 wt% 不同的另一批掺杂/退火条件（30 °C 沙浴、ZnPc-pz 22.40 mg + 碘 15.6 g、逐级脱附到 4.7 wt%），"
            "按'不同条件成不同条'单独立条、不与 ZnPc-pz-I2(9.2%) 合并。温度填掺杂沙浴 30 °C；time 留 null（碘负载以'称重至 "
            "25.7 mg'为准、无固定时间），各级脱附时间(3 h/2.5 h)只写进 method。无溶剂、无催化剂留 null。"),
]
write(S3, {"doi": BRIEFS[S3]["doi"], "safe": S3,
           "paper_title_zh": "具有p型掺杂的高迁移率半导体性二维共轭共价有机框架",
           "review_paper": False, "materials": mats3,
           "missed_zh": (
               "本轮把三条碘掺杂后修饰产物（ZnPc-pz-I2 9.2 wt%、CuPc-pz-I2、ZnPc-pz-I2 4.7 wt%）判为 SYNTHESIZED 并补上"
               "母体 COF/碘用量、掺杂时间 28 h（或 30 °C 沙浴）与后修饰方法；母体 ZnPc-pz、CuPc-pz 因 SI 只写'按文献程序合成'"
               "（参考文献 1），无本篇制备段，仍判 CITED_ONLY、条件留 null。brief 的 si_excerpt 窗口只截到 SI 封面与参考文献，"
               "全部掺杂段取自全量 SI 文件，故 si_only=true。掺杂温度栏多为 null（论文写 'room temperature' 无数值，50/60 °C "
               "只是干燥/脱附步骤）；无产率/摩尔比字段可填，留 null。")})

# =====================================================================
# 4) Single POM clusters confined/dispersed in COFs for CO2 photoreduction
# =====================================================================
S4 = "10.1021_jacs.1c11987"
SEC4 = "Supporting Information, S1.1 Materials, Characterization and Synthetic procedures - Synthesis of Monomers, COFs and COF-POMs:"
Q_TCOF = Q(S4, "TCOF: In the typical synthesis, a Pyrex tube", "for >3 h to yield activated samples.")
Q_ECOF = Q(S4, "ECOF: The synthesis of ECOF follows previously reported procedures", "for >3 h to yield activated samples.")
Q_TCMP = Q(S4, "TCOF-MnMo6: In a typical procedure, the as-prepared TCOF (30 mg)",
           "washed with acetonitrile (3*100 mL) and THF (3*100 mL).")
Q_PTCOF = Q(S4, "MnMo6@TCOF: The synthesis of MnMo6@TCOF was carried out", "MnMo6 (without –NH2 group, 60 mg).")
Q_ECMP = Q(S4, "ECOF-MnMo6: The synthesis of ECOF-MnMo6 was carried out", "MnMo6-2NH2 (60 mg).")

C_TCMP = cond(solvents=[{"name": "anhydrous acetonitrile", "volume_or_ratio": "1.2 mL"},
                         {"name": "1,4-dioxane", "volume_or_ratio": "1.2 mL"}],
              temperature=None, time=H(24, "h"),
              catalyst={"name": "glacial acetic acid", "amount": "0.02 mL"},
              method=("postsynthetic immobilisation of the MnMo6 polyoxometalate onto the preformed COF: as-prepared "
                      "COF and the POM dispersed by sonication (10 min) in acetonitrile/1,4-dioxane, glacial acetic acid "
                      "added and sonicated a further 10 min, stirred at room temperature for 24 h; isolated by "
                      "filtration, re-dispersed in acetonitrile (100 mL) and stirred 12 h to remove unreacted POM, "
                      "then washed with acetonitrile (3 x 100 mL) and THF (3 x 100 mL)"))

mats4 = [
    M("TCOF", "SYNTHESIZED", SEC4 + " TCOF", Q_TCOF,
      [mono("TTF-4CHO", "2,3,6,7-tetra(4-formyl phenyl)tetrathiafulvalene", "27.9 mg, 0.045 mmol"),
       mono("TAPT", "2,4,6-tris(4-aminophenyl)-1,3,5-triazine", "21.3 mg, 0.06 mmol")],
      cond(solvents=[{"name": "1,2-dichlorobenzene", "volume_or_ratio": "0.5 mL"},
                     {"name": "1-butanol", "volume_or_ratio": "0.5 mL"}],
           temperature=T(120), time=H(72, "hours"),
           catalyst={"name": "aqueous acetic acid (12 M)", "amount": "0.2 mL"},
           method=("solvothermal imine polycondensation in a flame-sealed Pyrex tube (19 x 65 mm): TTF-4CHO + TAPT in "
                   "1,2-dichlorobenzene/1-butanol with 12 M aqueous acetic acid, sonicated, flash-frozen at 77 K "
                   "(liquid N2), three freeze-pump-thaw cycles, sealed under vacuum, heated at 120 °C undisturbed for "
                   "72 h; precipitate washed with THF, Soxhlet with THF (24 h) and acetone (24 h), evacuated at "
                   "120 °C overnight and activated under UHV at 120 °C for >3 h")),
      conf="high",
      notes="上一轮无 SI 时 TCOF 只在正文/图表点名、判 CITED_ONLY；本轮 SI 有逐字 'TCOF: In the typical synthesis' 制备段："
            "TTF-4CHO 27.9 mg/0.045 mmol + TAPT 21.3 mg/0.06 mmol、邻二氯苯 0.5 mL/正丁醇 0.5 mL、12 M 醋酸水溶液 0.2 mL、"
            "120 °C/72 hours、三次冻抽-泵-融封管、活化 >3 h，两条门槛齐全，改判 SYNTHESIZED。TTF-4CHO 全名取自 SI 单体小标题。"),
    M("ECOF", "SYNTHESIZED", SEC4 + " ECOF", Q_ECOF,
      [mono("ETBC", "4-[4-[1,2,2-tris[4-(4-formyl phenyl) phenyl] ethenyl] phenyl] benzaldehyde", "33.9 mg, 0.045 mmol"),
       mono("TAPT", "2,4,6-tris(4-aminophenyl)-1,3,5-triazine", "21.3 mg, 0.06 mmol")],
      cond(solvents=[{"name": "1,2-dichlorobenzene", "volume_or_ratio": "0.14 mL"},
                     {"name": "1-butanol", "volume_or_ratio": "0.06 mL"}],
           temperature=T(120), time=H(72, "hours"),
           catalyst={"name": "aqueous acetic acid (12 M)", "amount": "0.05 mL"},
           method=("solvothermal imine polycondensation (similar to TCOF) in a flame-sealed Pyrex tube: ETBC + TAPT in "
                   "1,2-dichlorobenzene/1-butanol with 12 M aqueous acetic acid, sonicated, flash-frozen at 77 K, three "
                   "freeze-pump-thaw cycles, sealed under vacuum, heated at 120 °C undisturbed for 72 h; washed with "
                   "THF, Soxhlet with THF and acetone, evacuated at 120 °C overnight and activated under UHV at 120 °C "
                   "for >3 h")),
      conf="high",
      notes="SI 有逐字 'ECOF: The synthesis of ECOF follows previously reported procedures with modified'，并给了完整投料与条件"
            "（虽写'参照文献'但本篇自给细节，符合 SYNTHESIZED 门槛）：ETBC 33.9 mg/0.045 mmol + TAPT 21.3 mg/0.06 mmol、"
            "邻二氯苯 0.14 mL/正丁醇 0.06 mL、12 M 醋酸 0.05 mL、120 °C/72 h。溶剂体积与催化剂量与 TCOF 不同（且醛单体不同），"
            "条件并非完全一样，故不与 TCOF 共享配方。"),
    M("TCOF-MnMo6", "SYNTHESIZED", SEC4 + " TCOF-MnMo6", Q_TCMP,
      [mono("TCOF", None, "30 mg"),
       mono("MnMo6-2NH2", "[N(C4H9)4]3[MnMo6O18{(OCH2)3CNH2}2]", "60 mg")],
      copy.deepcopy(C_TCMP), share=["MnMo6@TCOF", "ECOF-MnMo6"], conf="high",
      notes="把 POM 负载到 COF 是独立于骨架合成的步骤，单独立条、不抄 TCOF 溶剂热条件。SI 'TCOF-MnMo6: In a typical procedure' "
            "逐字给出 TCOF 30 mg + MnMo6-2NH2 60 mg、乙腈 1.2 mL/1,4-二氧六环 1.2 mL、冰醋酸 0.02 mL、室温搅拌 24 h、后续洗涤。"
            "温度栏：反应在 'room temperature'（无数值）留 null。三个 COF-POM 条目除母体/POM 不同外条件完全相同，互为同法制备。"),
    M("MnMo6@TCOF", "SYNTHESIZED", SEC4 + " MnMo6@TCOF", Q_PTCOF,
      [mono("TCOF", None, "30 mg"),
       mono("MnMo6", "Mn-substituted Anderson-type POM (without -NH2 group)", "60 mg")],
      copy.deepcopy(C_TCMP), share=["TCOF-MnMo6", "ECOF-MnMo6"], conf="medium",
      notes="SI 明写 MnMo6@TCOF 'carried out by utilizing the same protocol with TCOF-MnMo6, except starting from TCOF (30 mg) "
            "and MnMo6 (without –NH2 group, 60 mg)'——非共价对照（用未胺化的 MnMo6），同法制备故与 TCOF-MnMo6/ECOF-MnMo6 共享"
            "配方、单独立条。POM 的 –NH2 缺失使它与 TCOF-MnMo6 的键合方式不同，但列条件相同，confidence 记 medium。"),
    M("ECOF-MnMo6", "SYNTHESIZED", SEC4 + " ECOF-MnMo6", Q_ECMP,
      [mono("ECOF", None, "30 mg"),
       mono("MnMo6-2NH2", "[N(C4H9)4]3[MnMo6O18{(OCH2)3CNH2}2]", "60 mg")],
      copy.deepcopy(C_TCMP), share=["TCOF-MnMo6", "MnMo6@TCOF"], conf="medium",
      notes="SI 明写 'ECOF-MnMo6: The synthesis of ECOF-MnMo6 was carried out by utilizing the same protocol with TCOF-MnMo6, "
            "except starting from ECOF (30 mg) and MnMo6-2NH2 (60 mg)'——与 TCOF-MnMo6 同法（母体换 ECOF），改判 SYNTHESIZED 并按"
            "同法填乙腈/二氧六环、冰醋酸 0.02 mL、24 h、室温等条件。"),
]
write(S4, {"doi": BRIEFS[S4]["doi"], "safe": S4,
           "paper_title_zh": "通过共价连接将单个多金属氧酸盐团簇限域并高度分散在共价有机框架中用于二氧化碳光还原",
           "review_paper": False, "materials": mats4,
           "missed_zh": (
               "本轮把两个骨架 TCOF/ECOF 与三个 COF-POM（TCOF-MnMo6、MnMo6@TCOF、ECOF-MnMo6）全部判/改判 SYNTHESIZED：补齐 "
               "TCOF（邻二氯苯 0.5 mL/正丁醇 0.5 mL、12 M 醋酸 0.2 mL、120 °C/72 h）与 ECOF（邻二氯苯 0.14 mL/正丁醇 0.06 mL、"
               "12 M 醋酸 0.05 mL、120 °C/72 h）的溶剂/催化剂/温度/时间/方法，以及三条 COF-POM 的后负载条件（乙腈 1.2 mL/"
               "1,4-二氧六环 1.2 mL、冰醋酸 0.02 mL、室温、24 h）。"
               "单体 TTF-4CHO 与 MnMo6-2NH2 在本篇 SI 只写 'according to our previous work / previously reported procedures'，"
               "无本篇制备段，作 monomers 记录不立条；TAPT、ETBC 为购买。COF-POM 负载反应温度只写 room temperature（无数值），"
               "故 temperature 留 null；无独立产率，相应字段留 null。")})

# =====================================================================
# self-check
# =====================================================================
print()
print("=" * 78)
fails = []
gain = {}
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = ORIG[safe]
    hay = squash(src["paper_excerpt"]) + squash(src["si_excerpt"]) + squash(src["si_text"]) + squash(src["main_text"])
    hay_si = squash(src["si_excerpt"])
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    counts = {"SYNTHESIZED": 0, "CITED_ONLY": 0, "NOT_IN_PAPER": 0}
    fields = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
    for mat in tr["materials"]:
        q = mat.get("evidence_quote") or ""
        cs = chunks(q)
        miss = [c for c in cs if c not in hay]
        mb = [c for c in cs if c not in hay_si]
        cov = 1 - len(miss) / max(len(cs), 1)
        where = "brief si_excerpt" if not mb else "SI-file/main-text only"
        st = (mat.get("status") or "").upper()
        verdict = "OK"
        if st in ("SYNTHESIZED", "CITED_ONLY") and cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, mat["material_name_in_paper"], "chunk coverage %.0f%%" % (100 * cov), miss[:2]))
        flag = mat.get("si_only")
        want = bool(mb)
        if st == "SYNTHESIZED" and flag != want:
            verdict += "/si_only?"
            fails.append((safe, mat["material_name_in_paper"], "si_only=%s want=%s" % (flag, want)))
        counts[st] = counts.get(st, 0) + 1
        if st == "SYNTHESIZED":
            c = mat.get("conditions") or {}
            for k in fields:
                if c.get(k) not in (None, [], {}, ""):
                    fields[k] += 1
        print("   [%-11s] %-22s cov=%3.0f%% len=%4d src=%-24s si_only=%-5s -> %s"
              % (st, mat["material_name_in_paper"], 100 * cov, len(q), where, flag, verdict))
    gain[safe] = (counts, fields)

print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)
print()
for safe, (counts, fields) in gain.items():
    print("%-40s %s fields_populated=%s" % (safe, counts, fields))
