# -*- coding: utf-8 -*-
"""Build traces_SI/<safe>/extract.json for THIS agent's 4 SI-round papers.

evidence_quote strings are never typed by hand: they are SLICED out of the brief's
paper_excerpt / si_excerpt (preferred) or, when the brief window truncates the paragraph,
out of the local complete SI file (si_text) or main text file (text).  Only whitespace
runs get collapsed to single spaces, which is what the checker's squash() ignores anyway.

A slice never crosses a '===== ... =====' block marker.

Anchor matching is deliberately tolerant *only* for two PDF artefacts:
  * fi/fl/ff ligatures (the anchor may be typed with plain 'fi', the source has 'fi')
  * line-break hyphenation, i.e. a space that the PDF text layer inserted inside a word
    ("n- butanol", "g- C18N3-COF", "ultra- filtration")
Matching is index-based and the returned quote is a literal substring of the source.
"""
import copy
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")

LIG = {"\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl"}


def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def squashx(s):
    """squash after unfolding PDF ligatures, so anchors typed with plain 'fi' compare equal
    to a source that holds 'ﬁ'."""
    return squash("".join(LIG.get(c, c) for c in str(s or "")))


PLAIN2LIG = {"ffi": "\ufb03", "ffl": "\ufb04", "fi": "\ufb01", "fl": "\ufb02", "ff": "\ufb00"}


def pattern(anchor):
    """Regex for FINDING an anchor only (the emitted quote stays a literal slice).

    * every ligature digraph in the anchor may also appear folded in the PDF text layer
    * any amount of whitespace may appear between two characters (line-break hyphenation
      such as "n- butanol" or "g- C18N3-COF" is therefore tolerated)
    """
    anchor = "".join(LIG.get(c, c) for c in anchor)
    out = []
    i = 0
    n = len(anchor)
    while i < n:
        if anchor[i] == " ":
            while i < n and anchor[i] == " ":
                i += 1
            out.append(r"\s*")
            continue
        for k in (3, 2):
            g = anchor[i:i + k]
            if g in PLAIN2LIG:
                out.append("(?:%s|%s)" % (g, PLAIN2LIG[g]))
                i += k
                break
        else:
            out.append(re.escape(anchor[i]))
            if i + 1 < n and anchor[i + 1] != " ":
                out.append(r"\s*")
            i += 1
    return "".join(out)


def find(src, anchor):
    for m in re.finditer(pattern(anchor), src):
        return m.start(), m.end()
    return -1, -1


def cut(src, a, b):
    i, _ = find(src, a)
    if i < 0:
        raise AssertionError("start anchor missing: %r" % a[:70])
    rest = src[i:]
    j, je = find(rest, b)
    if j < 0:
        raise AssertionError("end anchor missing after start: %r" % b[:70])
    out = src[i:i + je]
    if "=====" in out:
        raise ValueError("slice crosses a block marker: %r" % a[:50])
    sq = squashx(out)
    if not (sq.startswith(squashx(a)) and sq.endswith(squashx(b))):
        raise ValueError("slice does not start/end on the anchors: %r" % a[:50])
    return out


def load(safe):
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    src = {"paper_excerpt": norm(b.get("paper_excerpt")),
           "si_excerpt": norm(b.get("si_excerpt"))}
    for key, path in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
                      ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
        src[key] = norm(open(path, encoding="utf-8", errors="ignore").read()) if os.path.exists(path) else ""
    return b, src


PRIORITY = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
ORIG = {}
SOURCES = {}


def Q(safe, a, b):
    src = ORIG[safe]
    for key in PRIORITY:
        text = src.get(key) or ""
        if not text:
            continue
        try:
            q = cut(text, a, b)
        except AssertionError:
            continue
        SOURCES.setdefault(safe, []).append((a[:45], key))
        return q
    raise AssertionError("no source contains the slice for %s: %r" % (safe, a[:70]))


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time,
            "catalyst": catalyst, "method": method}


def T(v, unit="°C"):
    return {"value": v, "unit": unit}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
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


# ===========================================================================
# 1) 10.1021/jacs.9b06219
# ===========================================================================
S1 = "10.1021_jacs.9b06219"
b1, ORIG[S1] = load(S1)

q_g18 = Q(S1, "2,4,6-Trimethyl-1,3,5-triazine (TMTA) (61.58 mg, 0.50 mmol), 1,4-diformylbenzene (DFB)",
          "yellow powder (yield: 80%, relative to the used amount of monomer).")
q_g33 = Q(S1, "A similar protocal was used for the synthesis of g-C33N3-COF.",
          "in a yield of approximately 87% relative to the used amount of monomer.")
q_slurry = Q(S1, "5 mg of COF powder was mixed with 1 mL nBuOH", "the boundary of the electrode was isolated with epoxy resin.")
q_film13 = Q(S1, "Under the optimized conditions, a series of the films with different thicknesses were fabricated",
             "(prepared by a typical method according to the literature3).")
q_pt = Q(S1, "A flask was charged with 50 mg of COF powder", "by in situ photodeposition method using H2PtCl6.")
q_low = Q(S1, "we took advantage of a sample of", "termed g-C18N3-COF-Low)")
q_grind = Q(S1, "a ground sample (termed g-C18N3-COF-Grinding)", "as shown in its PXRD pattern (Figure S27c).")
q_lzu = Q(S1, "given their similar topology and unit cell parameters, the well-known imine-linked",
          "of their photocatalytic activities in water-splitting H2 generation.")

WASH = ("precipitate collected after cooling to room temperature, washed with methanol, tetrahydrofuran, acetone and "
        "dichloromethane in sequence for three times (10 mL for each) and dried under vacuum at 120 °C for 12 h")

C18 = cond(solvents=[{"name": "n-Butanol", "volume_or_ratio": "7 mL"},
                      {"name": "1,2-dichlorobenzene", "volume_or_ratio": "3 mL"}],
           temperature=T(120), time={"value": 3, "unit": "day"},
           catalyst={"name": "KOH", "amount": "84.15 mg, 1.5 mmol"},
           method=("base-catalysed Knoevenagel condensation of the methyl groups of the triazine monomer with the "
                   "aldehyde monomer in n-BuOH/1,2-dichlorobenzene (7 mL/3 mL); the dissolved mixture was heated at "
                   "120 ℃ for a 3-day reaction; " + WASH + "; yellow powder, yield 80% relative to the used monomer"))
C33 = copy.deepcopy(C18)
C33["catalyst"] = {"name": "sodium ethoxide", "amount": "102.08 mg, 1.5 mmol"}
C33["method"] = ("base-catalysed Knoevenagel condensation (same protocol as g-C18N3-COF, but with sodium ethoxide as "
                 "the base and the trigonal aldehyde TFPB): dissolved in 7 mL n-butanol + 3 mL 1,2-dichlorobenzene, "
                 "heated up to 120 ℃ for a 3-day reaction; " + WASH + "; pale yellow powder, yield ~87%")

FILM = cond(solvents=[{"name": "nBuOH", "volume_or_ratio": "1 mL (per 5 mg COF powder)"}],
            temperature=None, time=None,
            catalyst=None,
            method=("additive-free thin-film photoelectrode, made from the as-synthesized COF powder (a physical "
                    "processing step, kept separate from the powder entry): COF powder dispersed in 1 mL nBuOH by "
                    "ultrasonication for 30 min to give a slurry, 150 μL spread onto a cleaned ITO glass, air-dried, "
                    "electrode boundary isolated with epoxy resin; SI Fig. S13 reports films of 60-180 μL slurry on "
                    "1 cm × 2 cm ITO, 150 μL giving the highest photocurrent"))
PTC = cond(solvents=[{"name": "1 M aqueous ascorbic acid solution", "volume_or_ratio": "100 mL"}],
           temperature=None, time=None, catalyst=None,
           method=("sacrificial-agent photocatalyst suspension with in-situ photodeposited Pt cocatalyst: 50 mg COF "
                   "powder in 100 mL 1 M aqueous ascorbic acid, ultrasonicated 15 min, transferred to a Pyrex "
                   "top-irradiation vessel; 3 wt% Pt loaded on the network by in situ photodeposition from H2PtCl6 "
                   "under a 300 W Xe lamp (λ > 420 nm); air evacuated before irradiation, reaction solution kept at "
                   "5 °C by cooling water (5 °C is the test temperature, not the Pt-loading temperature)"))

mats1 = [
    M("g-C18N3-COF", "SYNTHESIZED", "Supporting Information, 1. Materials and Methods - Synthesis of g-C18N3-COF",
      q_g18,
      [mono("TMTA", "2,4,6-Trimethyl-1,3,5-triazine", "61.58 mg, 0.50 mmol"),
       mono("DFB", "1,4-diformylbenzene", "100.60 mg, 0.75 mmol")],
      copy.deepcopy(C18), si_only=False, conf="high",
      notes="SI 里有逐字的 'Synthesis of g-C18N3-COF' 制备段：两个单体（三嗪甲基组分 TMTA + 二醛 DFB）的 mg/mmol、"
            "KOH 84.15 mg(1.5 mmol) 作碱催化剂、n-BuOH/o-DCB 7 mL/3 mL、120 ℃/3 day 与完整后处理、80% 产率齐全，"
            "满足两条门槛，判 SYNTHESIZED。上一轮无 SI 时正文只有结果讨论，催化剂/温度/时间全缺，本轮四项均由 SI 补齐。"
            "论文给 mg 与 mmol 但没有写摩尔比，molar_ratio 留 null；正文未给封管/冻抽操作，method 里不写。")
    ,
    M("g-C33N3-COF", "SYNTHESIZED", "Supporting Information, 1. Materials and Methods - Synthesis of g-C33N3-COF",
      q_g33,
      [mono("TMTA", "2,4,6-Trimethyl-1,3,5-triazine", "61.58 mg, 0.50 mmol"),
       mono("TFPB", "1,3,5-tris(4-formylphenyl)benzene", "195.22 mg, 0.5 mmol")],
      copy.deepcopy(C33), si_only=False, conf="high",
      notes="SI 制备段 'Synthesis of g-C33N3-COF' 逐字给出 TMTA 61.58 mg(0.50 mmol) + TFPB 195.22 mg(0.5 mmol)、"
            "乙醇钠 102.08 mg(1.5 mmol)、n-BuOH/o-DCB 7 mL/3 mL、120 ℃/3 day、~87% 产率，判 SYNTHESIZED；本轮由 SI "
            "补上 catalyst/temperature/time/solvents。SI 开头写 'A similar protocal was used'，但碱催化剂由 KOH 换成"
            "乙醇钠、醛单体由线形 DFB 换成三脚 TFPB，条件并非完全相同，故按规则不填 share_recipe_with。"
            "SI 把 TFPB 的投料印成 '0.5 mmol'（与 TMTA 等摩尔）、'binaryl solvent' 为原文拼写，照抄不改。")
    ,
    M("g-C18N3-COF-Low", "SYNTHESIZED",
      "Main text, Results and Discussion (crystallinity-control sentence; the paragraph is in the complete main text, "
      "outside the brief's paper_excerpt window)", q_low,
      [mono("TMTA", "2,4,6-Trimethyl-1,3,5-triazine", None), mono("DFB", "1,4-diformylbenzene", None)],
      cond(solvents=[{"name": "n-butanol", "volume_or_ratio": "n-butanol/o-dichlorobenzene = 3/7"},
                      {"name": "o-dichlorobenzene", "volume_or_ratio": "n-butanol/o-dichlorobenzene = 3/7"}],
           temperature=None, time=None, catalyst=None,
           method=("same Knoevenagel condensation as g-C18N3-COF but with the binary-solvent ratio inverted "
                   "(n-butanol/o-DCB 3/7 instead of 7/3), which is the only preparative variable the paper states; "
                   "the product is the deliberately low-crystallinity reference sample (fwhm(100) 0.380°) used to "
                   "separate the crystallinity effect from the knot effect")),
      si_only=False, conf="medium",
      notes="作者自制样品，论文句子本身是制备描述（'the low-crystalline g-C18N3-COF was achieved in a binary solvent of "
            "n-butanol/o-dichlorobenzene, 3/7'），溶剂比例与母体不同、按规则单独成条，故判 SYNTHESIZED（置信 medium）。"
            "该句没有重述投料量、温度、时间与碱，只补 solvents 一项，其余留 null；单体名沿用 SI 的 g-C18N3-COF 制备段。"
            "SI Figure S1/S24/S25/S26 只是它的表征图，没有第二个制备段。")
    ,
    M("g-C18N3-COF film", "SYNTHESIZED",
      "Supporting Information, 1. Materials and Methods - Electrochemical measurements (slurry/film recipe; the "
      "paragraph lies in the complete SI file, outside the brief's si_excerpt window)", q_slurry,
      [mono("g-C18N3-COF", None, "5 mg")],
      copy.deepcopy(FILM), share=["g-C33N3-COF film"], si_only=True, conf="medium",
      notes="膜（粉体成膜）与粉体是不同形态、不同条件，按规则单独成条：SI 电化学测量段逐字给出 5 mg COF 粉 + 1 mL nBuOH、"
            "超声 30 min 制浆、150 μL 涂布 ITO、空气干燥、环氧封边，无加热反应步骤。si_only=true 因为该段在 SI 文件里、"
            "brief 的 si_excerpt 窗口截在它之前。温度/时间栏留 null：论文只给超声 30 min 与 'air drying'，没有成膜反应"
            "温度或固化时间，不推测。材料名取自 SI Figure S11 与正文 'g-C18N3-COF film'。")
    ,
    M("g-C33N3-COF film", "SYNTHESIZED",
      "Supporting Information, 1. Materials and Methods - Electrochemical measurements (same slurry/spreading recipe "
      "as the g-C18N3-COF film; paragraph is in the complete SI file)", q_slurry,
      [mono("g-C33N3-COF", None, "5 mg")],
      copy.deepcopy(FILM), share=["g-C18N3-COF film"], si_only=True, conf="medium",
      notes="与 g-C18N3-COF film 共用同一段制浆/涂布操作（SI 用 '5 mg of COF powder' 泛指两种 COF），正文 'The same "
            "measurements were also performed on g-C33N3-COF film' 与 SI Figure S12/S14 证明该膜确实制得，故判 "
            "SYNTHESIZED；因 SI 段落未区分两者、投料只写 'COF powder'，规模与厚度细节（60-180 μL 系列）只在 SI 针对 "
            "g-C18N3-COF 给出，此处不抄。溶胶体积 1 mL nBuOH/5 mg 为通用写法，未给该膜专属数值。")
    ,
    M("g-C18N3-COF after loading with 3 wt% Pt", "SYNTHESIZED",
      "Supporting Information, 1. Materials and Methods - Photocatalytic hydrogen evolution (paragraph is in the "
      "complete SI file, outside the brief's si_excerpt window)", q_pt,
      [mono("g-C18N3-COF", None, "50 mg"),
       mono("H2PtCl6", None, None)],
      copy.deepcopy(PTC), si_only=True, conf="medium",
      notes="金属化（负载 Pt 助催化剂）是独立步骤，按规则不与母体 g-C18N3-COF 合并：SI 逐字写 '3 wt% of platinum (Pt) "
            "as cocatalyst was loaded into the network of photocatalyst by in situ photodeposition method using "
            "H2PtCl6'，母体粉体 50 mg 分散在 100 mL 1 M 抗坏血酸水溶液、超声 15 min。论文没有给 H2PtCl6 的称量、"
            "沉积时间与温度（5 °C 是光解水反应的恒温水温，不能当沉积温度），相应字段一律留 null。"
            "SI Figure S18 证明载 Pt 后样品存在且 Pt 分散均匀。si_only=true（段落在 SI 文件、超出 brief 窗口）。")
    ,
    M("g-C18N3-COF-Grinding", "CITED_ONLY",
      "Main text, Results and Discussion (grinding experiment) - no preparative procedure in main text or SI", q_grind,
      [],
      cond(None, None, None, None,
           "mechanical grinding of the as-made g-C18N3-COF powder under an Ar atmosphere ('a typical grinding "
           "treatment'); no monomer, solvent, temperature or time is given for this step"),
      si_only=False, conf="medium",
      notes="样品确为作者自制（研磨态对照），但正文只说 'a typical grinding treatment'（同句的 'an Ar atmosphere' 之间被期刊页脚打断，非连续原句）、"
            "SI 只有 Figure S27/S28 的 SEM/PXRD/产氢对比，没有任何制备段或操作参数，两条门槛都不满足（门槛不许放宽），"
            "故仍判 CITED_ONLY，monomers 与四个条件字段留空。")
    ,
    M("COF-LZU1", "CITED_ONLY",
      "Main text, Results and Discussion (comparison sentence) - not a synthesis paragraph", q_lzu,
      [],
      cond(None, None, None, None,
           "not synthesized by this work's own procedure: the paper calls it 'the well-known imine-linked COF-LZU1' "
           "and SI 2.14 only gives a schematic synthetic route (Figure S29), no procedure text"),
      si_only=False, conf="high",
      notes="正文把它作为已知亚胺框对比样（H2 产率 1.4 μmol h−1），SI 目录 2.14/Figure S29 只有一张 'Schematic synthetic "
            "route of COF-LZU1' 示意图，图里的单质/条件在 PDF 文本层没有文字，SI 与正文都没有它的制备段文字，"
            "按门槛判 CITED_ONLY，单体与条件留 null，不猜 TAPB/DFB 投料。")
]
write(S1, {"doi": b1["doi"], "safe": S1,
           "paper_title_zh": "Knoevenagel 缩合制备未取代烯烃连接的半导体性二维三嗪核共价有机框架（粉体、低结晶对照、薄膜与载 Pt）",
           "review_paper": False, "materials": mats1,
           "missed_zh": (
               "本轮由 SI 补齐 g-C18N3-COF 与 g-C33N3-COF 的 solvents/temperature/time/catalyst 四项并把两者判为 "
               "SYNTHESIZED，另新增膜（g-C18N3-COF film、g-C33N3-COF film）与载 Pt（3 wt% Pt）三条 SI 里的制备/加工条目，"
               "以及低结晶对照 g-C18N3-COF-Low（只补上溶剂比 3/7）。"
               "模型化合物 TST（2,4,6-tri((E)-styryl)-1,3,5-s-triazine，TMTA 310 mg + 苯甲醛 1061.2 mg + KOH，50 mL CH3OH、"
               "80 °C/24 h）在 SI 有完整制备段，但它是小分子模型化合物而非 COF，故未立条目。"
               "g-C18N3-COF-Grinding 与 COF-LZU1 仍缺制备段（前者正文只写 'typical grinding treatment'，后者只有示意图），"
               "保留 CITED_ONLY。BET 表面积、孔径、带隙、载流子寿命、产氢速率等属表征与性能，未提取。")})

# ===========================================================================
# 2) 10.1021/prechem.3c00118
# ===========================================================================
S2 = "10.1021_prechem.3c00118"
b2, ORIG[S2] = load(S2)

q_gen = Q(S2, "The synthesis of 2D materials/TAPT-OMePDA COF was described here as an example",
          "heated at 120°C for 3 days.")
q_main57 = Q(S2, "The 2D materials explored in this study included ball-milled hBN and TMDs",
             "using a mixture of 1,4-dioxane and mesitylene in a 1:1 volume ratio.")
q_ratio = Q(S2, "Next, we investigated how the ratio of 2D materials used influences",
            "decreased from 57.4 wt % to 16.7 wt % to 7.4 wt %.")
q_fpda = Q(S2, "Moreover, we achieved considerable composite yields in all cases", "and 87.3% for TAPT-BPDA (Figures 2a−c).")
q_tapb = Q(S2, "Furthermore, when we replaced the amine monomer with a TAPB-based backbone",
           "as evidenced by the PXRD patterns (Figure 2d and Figure S20).")
q_3p3 = Q(S2, "we also investigated different node-linker topologies", "PXRD analysis further verified good crystallinity of both COFs (Figures 2e, f).")
q_dilute = Q(S2, "we employed a low initial concentration of 2D materials (1 mg/mL)",
             "a yellowish hBN/TAPT-FPDA heterostructure was successfully obtained.")
q_acoh = Q(S2, "As a control experiment, hBN/TAPT-FPDA hybrids were grown under the same conditions",
           "as shown in Figure 3b and Figure S25.")
q_film = Q(S2, "hBN/TAPT-OHPDA was prepared according to the general synthesis method described above.",
           "Pure COFs and pure hBN films were fabricated using the same condition.")
q_cmplx = Q(S2, "3 mg of MoS2 was first dispersed in CHCl3 and sonicated for 30 mins.",
            "The mixture was stirred for 24 hours and directly used for measurement.")

SECT_GEN = "Supporting Information, Experimental Methods - General procedure for the synthesis of 2D materials/COF hybrids"
TAPT_FULL = "2,4,6-tris(4-aminophenyl)-1,3,5-triazine"
OMEPDA_FULL = "2,5-dimethoxyterephthaldehyde (printed as 2,5-dimethoxyterephthalaldehyde in the SI Materials list)"
SOLV_GEN = [{"name": "1,4-dioxane", "volume_or_ratio": "0.5 ml (1:1 v/v with mesitylene)"},
            {"name": "mesitylene", "volume_or_ratio": "0.5 ml (1:1 v/v with 1,4-dioxane)"}]
SOLV_NOSPEC = [{"name": "1,4-dioxane",
                "volume_or_ratio": "1:1 v/v with mesitylene per the SI general procedure; volume not restated for this "
                                   "diluted series"},
               {"name": "mesitylene",
                "volume_or_ratio": "1:1 v/v with 1,4-dioxane per the SI general procedure; volume not restated for "
                                   "this diluted series"}]
METHOD_GEN = ("solvothermal imine condensation catalysed by the dispersed 2D material itself (Lewis-acid catalyst): "
              "the 2D material is sonicated in 0.5 ml 1,4-dioxane + 0.5 ml mesitylene for 30 min, OMePDA then TAPT "
              "added and sonicated until dissolved, transferred to a sealed Pyrex tube, heated in an oven at 120 °C "
              "for 3 days; product separated and washed with THF, acetone and hexane, dried in a vacuum oven at 80 °C "
              "overnight. No added acid catalyst (control experiments with 0.2 ml 6 M AcOH are reported separately)")


def gen_mats(nm, cat_amt, twod_name, diam_full_name, share_list, extra_notes, conf="high", quote=None):
    c = cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
             catalyst={"name": "%s (2D-material Lewis-acid catalyst)" % twod_name, "amount": cat_amt},
             method=METHOD_GEN)
    return M(nm, "SYNTHESIZED", SECT_GEN, quote or q_gen,
             [mono("TAPT", TAPT_FULL, "0.04 mol (printed in the SI; 0.04 mmol from the NH2/CHO charge-balance)", None),
              mono("OMePDA", OMEPDA_FULL, "0.06 mmol", None)], c,
             share=share_list, si_only=False, conf=conf, notes=extra_notes)


mats2 = [
    gen_mats("hBN/TAPT-OMePDA", "57.4 wt % relative to the total weight of COF monomers, concentration 15 mg/mL",
             "ball-milled hBN", TAPT_FULL, ["MoS2/TAPT-OMePDA", "MoSe2/TAPT-OMePDA", "WS2/TAPT-OMePDA"],
             "SI 的通用制备段（'General procedure for the synthesis of 2D materials/COF hybrids'）逐字给出 "
             "OMePDA 0.06 mmol、TAPT 0.04 mol（原文把 mmol 印成 mol）、1,4-dioxane 0.5 ml + mesitylene 0.5 ml、"
             "120 °C/3 days 与后处理，正文再给 2D 材料用量 '57.4 wt % relative to the total weight of COF monomers, "
             "with a concentration of 15 mg/mL' 与 'ball milled hBN'，两条门槛都满足，判 SYNTHESIZED（上一轮无 SI 时"
             "这些杂化物只能在正文结果段点名，全为 CITED_ONLY）。hBN 需先与尿素球磨 2 h（SI）。复合产率 80.6%"
             "（球磨 hBN）/43.7%（原始 hBN），写在 notes 不占字段。四者共用同一段通用方法，故互为 share_recipe_with。")
    ,
    gen_mats("MoS2/TAPT-OMePDA", "57.4 wt % relative to the total weight of COF monomers, concentration 15 mg/mL",
             "MoS2", TAPT_FULL, ["hBN/TAPT-OMePDA", "MoSe2/TAPT-OMePDA", "WS2/TAPT-OMePDA"],
             "同一段 SI 通用方法制备（'the targeted amount of MoS2, MoSe2, WS2, or ball-milled hBN was first sonicated "
             "in 0.5 ml 1,4-dioxane and 0.5 ml mesitylene'），正文 'The loading ratio of 2D materials was 57.4 wt %' "
             "给出 MoS2 用量，FT-IR/PXRD/SEM（Figures 1b, S2, S6）与 TGA 证明 TAPT-OMePDA 框架构建在 MoS2 上，"
             "判 SYNTHESIZED。MoS2 需另做 MoS2-OMePDA 配合物对照（单独成条）。")
    ,
    gen_mats("MoSe2/TAPT-OMePDA", "57.4 wt % relative to the total weight of COF monomers, concentration 15 mg/mL",
             "MoSe2", TAPT_FULL, ["hBN/TAPT-OMePDA", "MoS2/TAPT-OMePDA", "WS2/TAPT-OMePDA"],
             "SI 通用方法同法制备（MoSe2 在 'the targeted amount of MoS2, MoSe2, WS2, or ball-milled hBN' 之列），"
             "正文 57.4 wt %/15 mg/mL 给出用量，FT-IR（Figure S4）与 SEM（Figure S8）确认杂化结构，判 SYNTHESIZED。"
             "MoSe2 纯度 99.9% 来自 SI Materials（购买），是 2D 组分而非 COF 单体。")
    ,
    gen_mats("WS2/TAPT-OMePDA", "57.4 wt % relative to the total weight of COF monomers, concentration 15 mg/mL",
             "WS2", TAPT_FULL, ["hBN/TAPT-OMePDA", "MoS2/TAPT-OMePDA", "MoSe2/TAPT-OMePDA"],
             "SI 通用方法同法制备，正文 57.4 wt %/15 mg/mL 给用量，FT-IR（Figure S3）与 SEM（Figure S7 "
             "'WS2/TAPT-OMePDA hybrids heterostructure'）确认，判 SYNTHESIZED。")
    ,
    M("hBN/TAPT-OMePDA (16.7 wt % hBN)", "SYNTHESIZED",
      "Main text, Results and Discussion (catalyst-ratio series) with the SI General procedure as the recipe "
      "(SI Figs. S16/S18 report this sample)", q_ratio,
      [mono("TAPT", TAPT_FULL, None), mono("OMePDA", OMEPDA_FULL, None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "ball-milled hBN (2D-material Lewis-acid catalyst)", "amount": "16.7 wt %"},
           method=("same general solvothermal imine condensation as the 57.4 wt % sample, only the hBN loading is "
                   "lowered to 16.7 wt %; FWHM(2.8°) 0.90°, BET 1309 m2/g (results data, not synthesis)")),
      share=[], si_only=False, conf="medium",
      notes="催化剂用量不同的系列样品按规则单独成条（与 57.4 wt % 是不同条件）：正文逐字写 'the catalysis ratio "
            "decreased from 57.4 wt % to 16.7 wt % to 7.4 wt %'，SI Figure S16/S18 亦称 'hBN/TAPT-OMePDA hybrids using "
            "16.7 wt% hBN as the catalyst'，故判 SYNTHESIZED；但论文没有重述这一档的单体投料，monomers 的 amount 留 "
            "null（溶剂/温度/时间沿用通用方法段）。")
    ,
    M("hBN/TAPT-OMePDA (7.4 wt % hBN)", "SYNTHESIZED",
      "Main text, Results and Discussion (catalyst-ratio series) with the SI General procedure as the recipe "
      "(SI Figs. S17/S19 report this sample)", q_ratio,
      [mono("TAPT", TAPT_FULL, None), mono("OMePDA", OMEPDA_FULL, None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "ball-milled hBN (2D-material Lewis-acid catalyst)", "amount": "7.4 wt %"},
           method=("same general solvothermal imine condensation, hBN loading lowered to 7.4 wt %; FWHM(2.8°) 0.75°, "
                   "BET 1302 m2/g (results data, not synthesis); at this loading some hybrids lose the sheet-like "
                   "morphology and are completely covered by COF (SI Fig. S19b)")),
      share=[], si_only=False, conf="medium",
      notes="同上，7.4 wt % 档单独成条；投料量论文未给，amount 留 null。")
    ,
    M("hBN/TAPT-FPDA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPT-FPDA pair); naming and 57.4 wt % hBN loading from the main text/Figure 2", q_gen,
      [mono("TAPT", TAPT_FULL, None),
       mono("FPDA", "2,3,5,6-tetrafluoroterephthalaldehyde", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure (2D material sonicated in 1,4-dioxane/mesitylene 1:1, sealed Pyrex tube, "
                  "120 °C for 3 days, washed with THF/acetone/hexane, dried at 80 °C overnight)"),
      share=["hBN/TAPT-OHPDA", "hBN/TAPT-BPDA", "hBN/TAPB-FPDA", "hBN/TAPB-PDA", "hBN/TAPT-BTCA", "hBN/TAPT-TFPA"],
      si_only=False, conf="medium",
      notes="SI 通用方法明写 'the same general approach was used to synthesize the different 2D materials/COF hybrids'，"
            "正文 Figure 2 与结果段给出 '86.5% for TAPT-FPDA' 的复合产率、SI Figure S21/S23 亦点名 hBN/TAPT-FPDA，"
            "故判 SYNTHESIZED 并沿用通用方法条件。该档（57.4 wt %）的单体投料论文没有给数值，只有 FPDA 的浓度属于"
            "稀溶液的另一条，故 monomers 的 amount 留 null、不搬 0.06/0.04 mmol（那是 OMePDA/TAPT 的）。"
            "溶剂比例与温度时间取自通用方法段，属同法制备，故与其它 hBN/COF 互为 share_recipe_with。")
    ,
    M("hBN/TAPT-OHPDA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPT-OHPDA pair); naming, 57.4 wt % hBN loading and the 87.3% composite yield are stated in the "
      "main text (Figure 2b), the yield sentence itself is quoted verbatim in notes_zh", q_gen,
      [mono("TAPT", TAPT_FULL, None),
       mono("OHPDA", "2,5-dihydroxy-1,4-benzenedicarboxaldehyde", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure (1,4-dioxane/mesitylene 1:1, sealed Pyrex tube, 120 °C for 3 days; THF/"
                  "acetone/hexane washing, 80 °C vacuum drying)"),
      share=["hBN/TAPT-FPDA", "hBN/TAPT-BPDA", "hBN/TAPB-FPDA", "hBN/TAPB-PDA", "hBN/TAPT-BTCA", "hBN/TAPT-TFPA"],
      si_only=False, conf="medium",
      notes="正文 'we achieved considerable composite yields in all cases, with 86.5% for TAPT-FPDA, 87.3% for TAPT−OHPDA, and 87.3% for TAPT-BPDA' 与 SI "
            "'Preparation for hBN/COF film' 段的 'hBN/TAPT-OHPDA was prepared according to the general synthesis "
            "method described above' 都把它指回同一段通用方法，判 SYNTHESIZED。OHPDA 全名取自 Figure 2 图注 "
            "'OHPDA = 2,5-dihydroxy-1,4-benzenedicarboxaldehyde'；注意它不在 SI Materials 购买清单里，投料量未给，"
            "amount 留 null。成膜条目另立一条。")
    ,
    M("hBN/TAPT-BPDA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPT-BPDA pair); naming and the 87.3% composite yield are stated in the main text (Figure 2c), "
      "the yield sentence is quoted verbatim in notes_zh", q_gen,
      [mono("TAPT", TAPT_FULL, None),
       mono("BPDA", "5,5'-dialdehyde-2,2'-bipyridine", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure (1,4-dioxane/mesitylene 1:1, sealed Pyrex tube, 120 °C for 3 days)"),
      share=["hBN/TAPT-FPDA", "hBN/TAPT-OHPDA", "hBN/TAPB-FPDA", "hBN/TAPB-PDA", "hBN/TAPT-BTCA", "hBN/TAPT-TFPA"],
      si_only=False, conf="medium",
      notes="正文逐字 'we achieved considerable composite yields in all cases, with 86.5% for TAPT-FPDA, 87.3% for "
            "TAPT−OHPDA, and 87.3% for TAPT-BPDA (Figures 2a−c)' 是作者自己的制备陈述，配 SI 通用方法段同法制备，"
            "判 SYNTHESIZED；BPDA 为吡啶二醛（购买自 Yanshen），投料量论文未给，amount 留 null。孔径 4.0 nm 属结果。")
    ,
    M("hBN/TAPB-FPDA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPB-FPDA pair); naming comes from the main text (Figure 2d), which states that the amine "
      "monomer was replaced by a TAPB-based backbone; PXRD (Fig. 2d, S20) proves the sample was made", q_gen,
      [mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", None),
       mono("FPDA", "2,3,5,6-tetrafluoroterephthalaldehyde", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure, with the amine monomer replaced by the TAPB-based backbone (no triazine "
                  "node)"),
      share=["hBN/TAPT-FPDA", "hBN/TAPT-OHPDA", "hBN/TAPT-BPDA", "hBN/TAPB-PDA", "hBN/TAPT-BTCA", "hBN/TAPT-TFPA"],
      si_only=False, conf="medium",
      notes="正文 'when we replaced the amine monomer with a TAPB-based backbone, successful COF formation was still "
            "obtained in the case of TAPB-FPDA and TAPB-PDA'，即沿用通用方法、只换胺单体，判 SYNTHESIZED。"
            "该条没有产率数值（论文只给 PXRD 证据），投料未给，amount 留 null。")
    ,
    M("hBN/TAPB-PDA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPB-PDA pair); naming comes from the main text (TAPB backbone swap) and SI Figure S20 "
      "'PXRD of hBN/TAPB-PDA composites using 57.4% hBN as the catalyst'", q_gen,
      [mono("TAPB", "1,3,5-tris(4-aminophenyl)benzene", None),
       mono("PDA", "terephthalaldehyde", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure with the TAPB backbone and terephthalaldehyde (PDA)"),
      share=["hBN/TAPT-FPDA", "hBN/TAPT-OHPDA", "hBN/TAPT-BPDA", "hBN/TAPB-FPDA", "hBN/TAPT-BTCA", "hBN/TAPT-TFPA"],
      si_only=False, conf="medium",
      notes="同上，正文点名 TAPB-PDA、SI Figure S20 'PXRD of hBN/TAPB-PDA composites using 57.4% hBN as the catalyst' "
            "证实样品制成，判 SYNTHESIZED；PDA 全名取自 SI Materials 'terephthalaldehyde (PDA)'。投料未给，留 null。")
    ,
    M("hBN/TAPT-BTCA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPT-BTCA pair, '3 + 3' topology); naming and the 75.7% yield are stated in the main text "
      "(Figure 2e), whose sentence 'hBN effectively catalyzed the synthesis of TAPT-BTCA and TAPT-TFPA COFs' is "
      "quoted verbatim in notes_zh", q_gen,
      [mono("TAPT", TAPT_FULL, None),
       mono("BTCA", "benzene-1,3,5-tricarbaldehyde", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure, '3 + 3' node-linker topology (trialdehyde + triamine)"),
      share=["hBN/TAPT-FPDA", "hBN/TAPT-OHPDA", "hBN/TAPT-BPDA", "hBN/TAPB-FPDA", "hBN/TAPB-PDA", "hBN/TAPT-TFPA"],
      si_only=False, conf="medium",
      notes="正文 'hBN effectively catalyzed the synthesis of TAPT-BTCA and TAPT-TFPA COFs with yields of 75.7% and "
            "80.5%' 是作者自己的制备陈述，配 SI 通用方法，判 SYNTHESIZED。BTCA/TFPA 全名取自 Figure 2 图注。"
            "注意 3+3 拓扑下按 SI 通用方法的 'there was an equimolar ratio of NH2 and CHO groups in the reaction mixture' 应为 1:1，但论文没有给这条的投料，molar_ratio 留 null、不做推算。")
    ,
    M("hBN/TAPT-TFPA", "SYNTHESIZED",
      SECT_GEN + " (applied to the TAPT-TFPA pair, '3 + 3' topology); naming and the 80.5% yield are stated in the main text "
      "(Figure 2f), the same sentence as for TAPT-BTCA is quoted in notes_zh", q_gen,
      [mono("TAPT", TAPT_FULL, None),
       mono("TFPA", "tris(4-formylphenyl)amine", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 3, "unit": "days"},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "57.4 wt %"},
           method="same general procedure, '3 + 3' node-linker topology with the tris(4-formylphenyl)amine node"),
      share=["hBN/TAPT-FPDA", "hBN/TAPT-OHPDA", "hBN/TAPT-BPDA", "hBN/TAPB-FPDA", "hBN/TAPB-PDA", "hBN/TAPT-BTCA"],
      si_only=False, conf="medium",
      notes="同 TAPT-BTCA 段（正文逐字 'hBN effectively catalyzed the synthesis of TAPT-BTCA and TAPT-TFPA COFs'），"
            "判 SYNTHESIZED；TFPA 全名取自 Figure 2 图注与 SI Materials 'tris(4-formylphenyl)amine (TFPA)'。投料未给。")
    ,
    M("hBN/TAPT-FPDA sheets (1 mg/mL hBN, 0.008 mmol/mL TAPT and 0.012 mmol/mL FPDA)", "SYNTHESIZED",
      "Main text, Results and Discussion (diluted-sheet synthesis paragraph) + SI Figs. S22/S23/S25 captions", q_dilute,
      [mono("TAPT", TAPT_FULL, "0.008 mmol/mL", None),
       mono("FPDA", "2,3,5,6-tetrafluoroterephthalaldehyde", "0.012 mmol/mL", None)],
      cond(solvents=copy.deepcopy(SOLV_NOSPEC), temperature=T(120),
           time={"value": "4 h (yellowish solids already visible) + an additional 68 h", "unit": None},
           catalyst={"name": "hBN (2D-material Lewis-acid catalyst)", "amount": "1 mg/mL"},
           method=("dilute solvothermal imine condensation (same solvent system and 120 °C, but with the 2D material "
                   "at 1 mg/mL and monomers at 0.008/0.012 mmol/mL) run under hydrothermal conditions in a sealed "
                   "tube; yellowish solids after 4 h, additional 68 h to give the sheet-retaining hBN/TAPT-FPDA "
                   "heterostructure")),
      share=[], si_only=False, conf="high",
      notes="稀溶液配方与 57.4 wt % 档条件不同（浓度、投料、时间分段），按规则单独成条：正文逐字给出 hBN 1 mg/mL、"
            "TAPT 0.008 mmol/mL、FPDA 0.012 mmol/mL、4 h + 68 h、120 °C，SI Figure S22/S23 图注重复同一组浓度，"
            "判 SYNTHESIZED（本轮补上 catalyst 用量与时间分段）。溶剂体积未给（通用方法的 0.5 ml+0.5 ml 属通用档），"
            "故 solvents 只写名字与通用比例并注明；温度 120 °C 来自正文同一句 'after 4 h at 120 °C'。")
    ,
    M("hBN/TAPT-FPDA synthesized with AcOH as catalyst", "SYNTHESIZED",
      "Main text, Results and Discussion (AcOH control paragraph) + the control-experiments sentence at the end of "
      "the SI General procedure and SI Fig. S25 caption", q_acoh,
      [mono("TAPT", TAPT_FULL, "0.008 mmol/mL", None),
       mono("FPDA", "2,3,5,6-tetrafluoroterephthalaldehyde", "0.012 mmol/mL", None)],
      cond(solvents=copy.deepcopy(SOLV_GEN), temperature=T(120), time={"value": 72, "unit": "h"},
           catalyst={"name": "acetic acid aqueous solution (6 M) added on top of 1 mg/mL hBN", "amount": "0.2 ml"},
           method=("identical to the diluted hBN/TAPT-FPDA synthesis except that 6 M AcOH is added, giving fast "
                   "uncontrolled polymerisation: non-uniform COF coating and aggregated features after 72 h, broad "
                   "PXRD shoulder at 2.8° (results, not synthesis)")),
      si_only=False, conf="high",
      notes="对照组条件不同（加 6 M AcOH、72 h），按规则单独成条。正文 'grown under the same conditions but with the "
            "additional introduction of 6 M AcOH' + 'After 72 h under these conditions' 给时间与催化剂角色，SI "
            "通用方法末句 'For control experiments using AcOH, all the experimental procedures were the same except "
            "0.2 ml of 6M AcOH was added' 给催化剂用量；注意 SI 用 'except'、正文用 'additional'，两处措辞略有出入，"
            "数值照抄不做取舍。单体浓度沿用 SI Figure S25 图注给的同条件数值（1 mg/mL hBN、0.008/0.012 mmol/mL）。")
    ,
    M("hBN/TAPT-OHPDA film", "SYNTHESIZED",
      "Supporting Information, Experimental Methods - Preparation for hBN/COF film and flow-through dye removal", q_film,
      [mono("hBN/TAPT-OHPDA", "the 2D-material/COF hybrid made by the general procedure", "5 mg")],
      cond(solvents=[{"name": "toluene", "volume_or_ratio": "7.5 mL (for 5 mg hBN/TAPT-OHPDA)"}],
           temperature=None, time={"value": 1, "unit": "h (sonication for dispersion)"},
           catalyst=None,
           method=("physical film formation (different form from the powder, so a separate entry): 5 mg of the "
                   "as-made hBN/TAPT-OHPDA hybrid mixed with 7.5 mL toluene, sonicated 1 h to a fully dispersed "
                   "solution, then vacuum-assisted filtration through a 0.22 μm microfiltration (MF) membrane, dried "
                   "and mounted in a Sartorius syringe filter for dye rejection. The hybrid itself was made by the "
                   "general 2D-material/COF procedure at hBN 1 mg/mL, TAPT 0.008 mmol/mL and OHPDA 0.012 mmol/mL")),
      si_only=False, conf="high",
      notes="膜与粉体分别成条：SI 'Preparation for hBN/COF film' 段逐字给出 5 mg 杂化物 + 7.5 mL 甲苯、超声 1 h、"
            "真空抽滤成膜，并给出该杂化物本身的浓度配方（hBN 1 mg/mL、TAPT 0.008 mmol/mL、OHPDA 0.012 mmol/mL，"
            "按 'general synthesis method described above'）。温度栏留 null（成膜无加热步骤，80 °C 是粉体干燥温度）。"
            "论文同段写 'Pure COFs and pure hBN films were fabricated using the same condition'，但纯 COF 膜没有专名，"
            "故未单独立条目。toluene 作为分散溶剂写进 solvents，不列入 monomers（成膜是物理加工，不引入新单体）。")
    ,
    M("MoS2-OMePDA complex", "SYNTHESIZED",
      "Supporting Information, Experimental Methods - Preparation of MoS2-OMePDA complex", q_cmplx,
      [mono("MoS2", "molybdenum disulfide", "3 mg"),
       mono("OMePDA", OMEPDA_FULL, "1 mg")],
      cond(solvents=[{"name": "CHCl3", "volume_or_ratio": "not specified"}],
           temperature=None, time={"value": 24, "unit": "hours"}, catalyst=None,
           method="non-solvothermal Lewis acid-base complexation control: MoS2 dispersed in CHCl3 by 30 min "
                  "sonication, OMePDA added, stirred 24 h and used directly for FT-IR measurement (SI Fig. S13; the "
                  "aldehyde C=O band shifts 1669 -> 1675 cm-1)"),
      si_only=False, conf="medium",
      notes="SI 有独立制备段并给全 3 mg MoS2 / 1 mg OMePDA / CHCl3 / 24 h，判 SYNTHESIZED；它是配合物对照而非 COF "
            "框架（论文称 'complex'），单体角色按论文原文写进 monomers，CHCl3 体积未给故留 null，温度未给留 null。")
]
write(S2, {"doi": b2["doi"], "safe": S2,
           "paper_title_zh": "以无机二维材料（hBN/TMDs）同时作催化剂与结构组分通用合成 COF/二维材料杂化物及其成膜染料去除",
           "review_paper": False, "materials": mats2,
           "missed_zh": (
               "本轮以 SI 的 'General procedure for the synthesis of 2D materials/COF hybrids' 为统一制备段，把 4 个 "
               "TAPT-OMePDA 杂化（hBN/MoS2/MoSe2/WS2）与 7 个换单体的 hBN/COF 杂化、2 个 hBN 用量档（16.7/7.4 wt %）、"
               "稀溶液 hBN/TAPT-FPDA 片、加 AcOH 对照、hBN/TAPT-OHPDA 膜与 MoS2-OMePDA 配合物共 17 条判为 SYNTHESIZED，"
               "solvents（1,4-dioxane/均三甲苯 0.5 ml+0.5 ml, 1:1）、temperature（120 °C）、time（3 days）、"
               "catalyst（2D 材料 57.4/16.7/7.4 wt % 或 1 mg/mL、AcOH 0.2 ml 6 M）四项均由 SI+正文补齐。"
               "论文只给 OMePDA/TAPT 的 mmol 投料（且把 TAPT 印成 '0.04 mol'），其它单体对（FPDA/OHPDA/BPDA/TAPB/PDA/"
               "BTCA/TFPA）没给投料量，故 amount 与 molar_ratio 留 null，仅稀溶液档给 0.008/0.012 mmol/mL 浓度。"
               "SI 还提到 'Pure COFs and pure hBN films'（同法成膜的纯 COF 膜、纯 hBN 膜）与未命名的 hBN/TAPT-FPDA "
               "TEM/FT-IR 样品，论文未给专名与独立投料，故未立条目；hBN 与尿素球磨 2 h 的前处理、Rhodamine 6G 流动"
               "脱色与循环实验属测试条件，未提。")})

# ===========================================================================
# 3) 10.1038/am.2017.209
# ===========================================================================
S3 = "10.1038_am.2017.209"
b3, ORIG[S3] = load(S3)

q_cfm = Q(S3, "The OBUs, Tp (D3h) and the individual diamine (Pa)", "to obtain the deep-red-colored COFs.")
q_post = Q(S3, "The TpPa-NO2 droplets exiting the heating bath in the first step were merged",
           "vacuum drying at 150 °C provided activated TpPa-NH2.")
q_pd = Q(S3, "To establish the utility of these COFs, we performed a proof-of-", "active catalyst (Figure 4a).")
q_ptxt = Q(S3, "Herein, the process included heating the powder material at 120 °C in water",
           "a few minutes for TpPa- H.")
q_si = Q(S3, "Figure S8: TGA curves for the as-synthesized CFM-COFs at 100 oC for a 15 min reaction",
         "in water at 120 oC, demonstrating their stability up to at least 300 oC.")

DIAMINE = {"TpPa-H": ("Pa-H", "1,4-phenylene-diamine"),
           "TpPa-Me": ("Pa-Me", "2,5-dimethyl-1,4-phenylenediamine"),
           "TpPa-NO2": ("Pa-NO2", "2-nitro-1,4-phenylenediamine")}
SECT_CFM = ("Materials and Methods, COF synthesis using a CFM technique (main-text Methods; the paragraph is in the "
            "complete text file, outside the brief's paper_excerpt window). Supporting Information captions "
            "(Figs. S2-S7) confirm the working temperature/time as 100 oC for a 15 min reaction")
SHARE3 = ["TpPa-H", "TpPa-Me", "TpPa-NO2"]


def cfm_method(pa):
    return ("continuous flow of microdroplets (CFM) in a transparent PTFE capillary: the organic building units are "
            "partially dissolved in 2 ml DMA/water (9:1 v/v), 200 μl 6 M aqueous acetic acid added for pre-mixing, "
            "fed with a Harvard PHD 2000 syringe pump at 20-80 μl min−1 through a T-junction against a "
            "silicone oil/FC-40 carrier flowing at 60-240 μl min−1; droplets carried through coiled PTFE tubing in a "
            "silicone oil bath at the desired temperature (80-100 °C, 100 °C used), residence time 15 min = reaction "
            "time; droplets collected, washed with n-hexane (to remove silicone oil) and then with 10 ml each of dry "
            "DMA, acetone and DCM, vacuum-dried at 150 °C for 12 h; deep-red COF powder. A separate post-treatment "
            "(heating the powder at 120 °C in water, filtering and drying under vacuum; ~1 h for TpPa-NO2, a few "
            "minutes for TpPa-H) precedes the N2 sorption data")


mats3 = []
for nm in ["TpPa-H", "TpPa-Me", "TpPa-NO2"]:
    pa, pfull = DIAMINE[nm]
    mats3.append(M(nm, "SYNTHESIZED", SECT_CFM, q_cfm,
                   [mono("Tp", "1,3,5-triformylphloroglucinol", None, "2"),
                    mono(pa, pfull, None, "3")],
                   cond(solvents=[{"name": "dimethylacetamide (DMA)", "volume_or_ratio": "2 ml DMA/water, 9:1 v/v"},
                                  {"name": "water", "volume_or_ratio": "2 ml DMA/water, 9:1 v/v"}],
                        temperature=T(100), time={"value": 15, "unit": "min"},
                        catalyst={"name": "aqueous acetic acid (6 M)", "amount": "200 μl"},
                        method=cfm_method(pa)),
                   share=[x for x in SHARE3 if x != nm], si_only=False, conf="high",
                   notes="正文 Materials and Methods 的 'COF synthesis using a CFM technique' 段逐字给出两个 OBU 的"
                         "名称（Tp + %s）、2:3 摩尔比、DMA/水 9:1 2 ml、6 M 醋酸 200 μl、油浴温度与 15 min 停留时间"
                         "以及完整后处理，判 SYNTHESIZED。上一轮缺的 catalyst（醋酸）、time（15 min）、solvents、"
                         "temperature 本轮全部补齐：温度取 SI 图注反复出现的 'at 100 oC for a 15 min reaction'"
                         "（正文 Methods 给的是 80-100 °C 可调范围并说明 15 min 停留时间最合适），故 temperature=100 °C "
                         "同时有正文范围与 SI 图注两处支撑。论文没有给单体称量（mg/mmol），amount 留 null；"
                         "molar_ratio 照正文 'in a 2:3 molar ratio'（Tp:二胺）分别记 2 与 3。Tp 由文献方法自制的说明"
                         "在 Methods 首句（'1,3,5-Triformylphloroglucinol (Tp) was synthesized using a known procedure'），"
                         "但不属于本框制备段。" % pa))
mats3.append(M("TpPa-NH2", "SYNTHESIZED",
               "Materials and Methods, Serial post-synthetic modification of the COFs (main-text Methods paragraph)",
               q_post,
               [mono("TpPa-NO2", "nitro-substituted β-ketoenamine COF made above (framework precursor, kept as the "
                                 "constituent of the product)", None)],
               cond(solvents=[{"name": "DMA/ethanol (9:1 v/v, solvent of the SnCl2 solution)",
                               "volume_or_ratio": "9:1 v/v; volume not specified"},
                              {"name": "n-hexane", "volume_or_ratio": "5 ml (wash)"},
                              {"name": "DMA", "volume_or_ratio": "5 ml (wash)"},
                              {"name": "acetone", "volume_or_ratio": "20 ml (wash)"}],
                    temperature=T(50), time={"value": 10, "unit": "min"},
                    catalyst=None,
                    method=("serial in-line post-synthetic modification (a distinct step, not merged with the parent "
                            "COF): TpPa-NO2 droplets from the first heating bath merged with anhydrous SnCl2 in "
                            "DMA/ethanol at a second T-junction, combined droplets passed through a heating bath at "
                            "50 °C for a 10 min residence time, collected over dry n-hexane and washed; the dried "
                            "reddish-brown powder then treated with 5 ml 1 M HCl for 10 min, washed with 30 ml 1 M "
                            "HCl, water and 20 ml acetone and vacuum-dried at 150 °C to give activated TpPa-NH2 "
                            "(SI Figs. S19-S21: PXRD/SEM/TEM retained, SBET 177 m2/g)")),
               si_only=False, conf="high",
               notes="还原脱硝是独立的串联通路后修饰步骤，单独成条、不抄母体 TpPa-NO2 的 100 °C/15 min。正文 Methods "
                     "'Serial post-synthetic modification of the COFs' 段逐字给出 50 °C、10 min 停留时间、SnCl2/DMA-"
                     "ethanol、HCl 处理与 150 °C 真空干燥，判 SYNTHESIZED。SnCl2 是化学计量的还原剂、论文未标其当量，"
                     "且 SnCl2/HCl 都不进产物组成，故不列入 monomers、只写进 method，catalyst 留 null；DMA/EtOH 的 "
                     "9:1 v/v 取自正文结果段同一还原操作的描述（'a SnCl2 solution in DMA/EtOH (9:1, v/v)'）；"
                     "母体 TpPa-NO2 的投料量论文没给，amount 留 null。"))
mats3.append(M("Pd(OAc)2-TpPa-H (1)", "SYNTHESIZED",
               "Main text, Results and Discussion + Fig. 4a scheme labels (Pd(OAc)2, DCM, 24 h stirring); the "
               "Methods section only documents its catalytic use", q_pd,
               [mono("post-treated TpPa-H", "β-ketoenamine COF made above", None),
                mono("Pd(OAc)2", "palladium(II) acetate, loaded onto the COF", "7.06 wt% Pd in the product")],
               cond(solvents=[{"name": "DCM", "volume_or_ratio": "not specified"}],
                    temperature=None, time={"value": 24, "unit": "h (stirring, per Fig. 4a)"},
                    catalyst=None,
                    method=("postsynthetic metal loading (distinct step): post-treated TpPa-H stirred with Pd(OAc)2 "
                            "in DCM for 24 h to give the Pd(OAc)2-TpPa-H (1) active catalyst; Pd content 7.06 wt% "
                            "by ICP-AES (SI Fig. S14 prints Pdinitial 7.05 wt%), Pd 3d5/2/Pd 3d3/2 at 337.7/343.2 eV, "
                            "SBET drops from 632 to 400 m2 g−1")),
               si_only=False, conf="medium",
               notes="金属化（负载 Pd(OAc)2）按规则单独成条。制备描述在结果段与 Figure 4a 示意图标注（'Pd(OAc)2 DCM, "
                     "24h stirring'），Methods 只有它的催化应用段，故 confidence 记 medium；温度论文未给留 null，"
                     "时间取图上的 24 h 搅拌。Pd 含量正文 7.06 wt% 与 SI Figure S14 的 7.05 wt% 不一致，两处数值都写进"
                     "notes/monomers、不做取舍。Suzuki-Miyaura 反应条件（0.5 mol% 催化剂、1.0 mmol 芳卤、1.5 mmol 苯硼酸、"
                     "2.0 mmol K2CO3、5 ml p-xylene、回流 150 °C/4 h）属应用而非材料制备，未当作本材料条件。"))
write(S3, {"doi": b3["doi"], "safe": S3,
           "paper_title_zh": "微液滴连续流（CFM）强化合成 β-酮亚胺连接共价有机框架并联级后修饰为氨基框与 Pd 负载催化剂",
           "review_paper": False, "materials": mats3,
           "missed_zh": (
               "本轮把 5 条全部判为 SYNTHESIZED 并补齐 solvents/temperature/time/catalyst：三个 TpPa 框由正文 Methods "
               "的 CFM 制备段给出全部四项（醋酸 200 μl、DMA/水 9:1 2 ml、100 °C、15 min），TpPa-NH2 由串级后修饰段给出 "
               "50 °C/10 min，Pd(OAc)2-TpPa-H 由 Figure 4a 给出 DCM/24 h。回收到的 SI（docx 文本层）只有 Table S1 与 "
               "Figure S1-S21 的图注，没有文字制备段：它只补充确认了 100 oC/15 min、后处理 'post-treated CFM-COFs in "
               "water at 120 oC'、Pd 含量 7.05 wt% 与 SBET/TGA 等表征数值。三个框的单体 mg/mmol 投料、Pd(OAc)2 的用量"
               "与 SnCl2 当量论文都没给，全部留 null。'post-treated TpPa-H/TpPa-Me/TpPa-NO2' 是母体的水热后处理态"
               "（120 °C 水、TpPa-NO2 约 1 h、TpPa-H 几分钟，TpPa-Me 时长未给），论文未给独立名称，故写进母体条目的 "
               "method 而未单独立条。Si 里 Table S1 'Summary of organic building units' 的取代基明细在文本层缺失。")})

# ===========================================================================
# 4) 10.1038/s41467-024-51250-8
# ===========================================================================
S4 = "10.1038_s41467-024-51250-8"
b4, ORIG[S4] = load(S4)

q_mem_bth = Q(S4, "The active layers of the COF were synthesized through interface polymerization on the surface of a "
                  "PES ultrafiltration membrane", "residual monomers and the catalyst (Supplementary Fig. 27a).")
q_mem_tph = Q(S4, "COF-TpTph/PES. The active layers of the COF were synthesized through interface polymerization",
              "residual monomers and the catalyst (Supplementary Fig. 27b).")
q_powder = Q(S4, "A 10 mL of Schlenk tube was loaded with Tp (22.0 mg, 0.105 mmol)",
             "The resulting COF-TpBth powder was isolated as a brown powder.")
q_si_setup = Q(S4, "Supplementary Figure 1 | Schematic illustration of the setup for COF-TpBth/PES fabrication",
               "while Tp is dissolved in an ethyl acetate and mesitylene solution.")
q_graf = Q(S4, "Supplementary Figure 23 | Evaluation of the long-term catalytic performance of Bthba and COF-TpBth "
              "powder catalysts", "in the presence of either Bthba (2.6 µmol, 1.5 mg) or COF-TpBth powder (1.2 mg).")

TP_FULL = "1,3,5-triformylphloroglucinol"
BTH_FULL = "2,5-bis(2-(dimethylamino)ethoxy)terephthalohydrazide"
TPH_FULL = "terephthalohydrazide"

mats4 = [
    M("COF-TpBth/PES", "SYNTHESIZED",
      "Methods, Material synthesis - COF-TpBth/PES (main-text Methods; the paragraph is in the complete text file, "
      "outside the brief's paper_excerpt window). Corroborated by SI Supplementary Figure 1 (setup for COF-TpBth/PES "
      "fabrication via interface polymerization)", q_mem_bth,
      [mono("Tp", TP_FULL, "22.0 mg, 0.105 mmol", None),
       mono("Bth", BTH_FULL, "57.8 mg, 0.15 mmol", None)],
      cond(solvents=[{"name": "acetic acid aqueous solution (1 M) - aqueous side, Bth solution",
                      "volume_or_ratio": "7 mL per compartment (diffusion cell, 7 cm3 each)"},
                     {"name": "ethyl acetate (EtOAc) - organic side, Tp solution",
                      "volume_or_ratio": "part of 7 mL EtOAc/mesitylene, V/V = 1/9"},
                     {"name": "mesitylene - organic side, Tp solution",
                      "volume_or_ratio": "part of 7 mL EtOAc/mesitylene, V/V = 1/9"}],
           temperature=T(35), time={"value": 3, "unit": "days"},
           catalyst={"name": "acetic acid aqueous solution", "amount": "1 M, 7 mL (aqueous phase)"},
           method=("liquid-solid-liquid interfacial polymerization on a superhydrophilic PES ultrafiltration support: "
                   "the PES disc stands vertically in the middle of a home-made two-compartment diffusion cell "
                   "(7 cm3 each); an aqueous 1 M acetic acid solution of Bth is put on one side and a solution of Tp "
                   "in EtOAc/mesitylene (1/9 v/v) on the other; the interface is held at 35 °C for 3 days, then the "
                   "membrane is rinsed with methanol to remove residual monomers and catalyst. COF active layer "
                   "~0.035 mg by the paper's own calculation (r = 0.75 cm, 200 nm by cross-sectional SEM, density "
                   "assumed 1 g cm−3), ~0.15 µmol tertiary-amine active sites")),
      share=["COF-TpTph/PES"], si_only=False, conf="high",
      notes="膜（COF-TpBth/PES）与粉体（COF-TpBth powder）是不同形态、不同条件，按规则分别成条。制备段在正文 Methods "
            "里逐字给出两个单体的 mg/mmol（Tp 22.0 mg/0.105 mmol，Bth 57.8 mg/0.15 mmol）、两相溶剂与体积、"
            "1 M 醋酸水溶液 7 mL、35 °C/3 days 与甲醇淋洗，四条条件字段（solvents/temperature/time/catalyst）齐全，"
            "判 SYNTHESIZED。回收到的 SI 没有文字制备段，只有 Supplementary Figure 1 图注复述 'dissolving Bth in an "
            "acetic acid aqueous solution, while Tp is dissolved in an ethyl acetate and mesitylene solution'、"
            "Supplementary Figure 27a 的成膜示意图与成膜装置/接触角/染料截留等表征；故 si_only 记 false（依据在正文）。"
            "摩尔比论文没写、只给投料，molar_ratio 留 null。")
    ,
    M("COF-TpTph/PES", "SYNTHESIZED",
      "Methods, Material synthesis - COF-TpTph/PES (main-text Methods paragraph)", q_mem_tph,
      [mono("Tp", TP_FULL, "22.0 mg, 0.105 mmol", None),
       mono("Tph", TPH_FULL, "29.1 mg, 0.15 mmol", None)],
      cond(solvents=[{"name": "acetic acid aqueous solution (1 M) - aqueous side, Tph solution",
                      "volume_or_ratio": "7 mL per compartment (diffusion cell, 7 cm3 each)"},
                     {"name": "ethyl acetate (EtOAc) - organic side, Tp solution",
                      "volume_or_ratio": "part of 7 mL EtOAc/mesitylene, V/V = 1/9"},
                     {"name": "mesitylene - organic side, Tp solution",
                      "volume_or_ratio": "part of 7 mL EtOAc/mesitylene, V/V = 1/9"}],
           temperature=T(35), time={"value": 3, "unit": "days"},
           catalyst={"name": "acetic acid aqueous solution", "amount": "1 M, 7 mL (aqueous phase)"},
           method=("same liquid-solid-liquid interfacial polymerization on PES as COF-TpBth/PES, with the "
                   "unsubstituted terephthalohydrazide (Tph) instead of the dimethylamino-terminated Bth, so the "
                   "membrane exposes weakly basic amide-nitrogen sites (CDCl3-IR, Supplementary Fig. 22)")),
      share=["COF-TpBth/PES"], si_only=False, conf="high",
      notes="正文 Methods 'COF-TpTph/PES' 制备段逐字给出 Tp 22.0 mg/0.105 mmol + Tph 29.1 mg/0.15 mmol、1 M 醋酸水溶液 "
            "7 mL、EtOAc/均三甲苯 1/9 7 mL、35 °C/3 days，与 COF-TpBth/PES 共用同一扩散池界面聚合法（除胺单体与投料"
            "不同外条件相同），故填 share_recipe_with。该膜用于对比 Knoevenagel 反应（0.5 M/0.05 bar 得 23% 转化），"
            "属性能不属条件。Tph 单体本身由对苯二甲酸二乙酯 + 水合肼在乙醇/甲苯回流过夜制得（Methods 同节），"
            "是单体不是 COF，未单独立条目。")
    ,
    M("COF-TpBth powder", "SYNTHESIZED",
      "Methods, Material synthesis - COF-TpBth powder (main-text Methods paragraph)", q_powder,
      [mono("Tp", TP_FULL, "22.0 mg, 0.105 mmol", None),
       mono("Bth", BTH_FULL, "57.8 mg, 0.15 mmol", None)],
      cond(solvents=[{"name": "ethanol", "volume_or_ratio": "1.02 mL"},
                     {"name": "mesitylene", "volume_or_ratio": "0.18 mL"}],
           temperature=T(85), time={"value": 3, "unit": "days"},
           catalyst={"name": "aqueous acetic acid (6 M)", "amount": "0.1 mL"},
           method=("solvothermal β-ketoenamine (imine then tautomerisation) condensation in a 10 mL Schlenk tube: "
                   "Tp + Bth + ethanol 1.02 mL + mesitylene 0.18 mL + 6 M aqueous acetic acid 0.1 mL, briefly "
                   "sonicated, then heated in an oven at 85 °C for 3 days; precipitate filtered, Soxhlet-extracted "
                   "with methanol and acetone for 2 days and air-dried at ambient temperature for 24 h; brown powder")),
      si_only=False, conf="high",
      notes="粉体条目独立成条（与膜同单体但溶剂体系、温度与容器都不同，不共用配方，故 share_recipe_with 留空）。"
            "正文 Methods 逐字给出投料、乙醇 1.02 mL/均三甲苯 0.18 mL、6 M 醋酸 0.1 mL、85 °C/3 days 与索氏提取，"
            "solvents/temperature/time/catalyst 四项齐全。摩尔比未写，molar_ratio 留 null。")
    ,
]
write(S4, {"doi": b4["doi"], "safe": S4,
           "paper_title_zh": "在 PES 支撑上界面聚合生长碱性 COF-TpBth 膜反应器，用于强化 Knoevenagel 缩合催化",
           "review_paper": False, "materials": mats4,
           "missed_zh": (
               "三条 COF 材料（COF-TpBth/PES、COF-TpTph/PES、COF-TpBth powder）的 solvents/temperature/time/catalyst "
               "在正文 Methods 的 Material synthesis 制备段里都齐全，本轮据此把膜与粉体按不同形态拆成独立条目、"
               "两者同法成膜的填 share_recipe_with；SI（Supplementary Information 的 Methods 只有 CDCl3 吸附、"
               "接触时间/TOF/活化能计算与 MD 模拟）没有给任何新的制备数值，只以 Supplementary Figure 1 图注复述界面聚合"
               "的相分配（Bth 在醋酸水相、Tp 在乙酸乙酯/均三甲苯相）、Supplementary Figure 27 给成膜示意，故 si_only "
               "全部 false。未立条目的对象：shredded/timmed COF membrane（把 COF-TpBth/PES 剪碎作批次对照，无自身制备"
               "条件）、纯 PES 膜、均相催化剂 Bthba 与 Tphba（Bth/Tph 0.5 mmol + 苯甲醛 1.0 mmol，乙醇 10 mL、50 °C "
               "搅拌 12 h；它们不是 COF）、单体 Bth/Tph 与双酯前体的合成，以及 COF-TpTph 粉体（正文只说 'the "
               "corresponding COF powder'，没给制备段）。"
               "SI Figure S23 的克级放大批次实验（苯甲醛 286.7 mmol/30.4 g、丙二腈 315.3 mmol/20.8 g、乙醇 573 mL、"
               "COF-TpBth powder 1.2 mg）是反应规模而非 COF 合成规模，未当作独立材料条件。")})

# ===========================================================================
# self-check
# ===========================================================================
print()
print("=" * 70)
SAFES = [S1, S2, S3, S4]
fails = []
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = ORIG[safe]
    hay = squash(src["paper_excerpt"]) + squash(src["si_excerpt"]) + squash(src["si_text"]) + squash(src["main_text"])
    hay_brief = squash(src["paper_excerpt"]) + squash(src["si_excerpt"])
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    for mat in tr["materials"]:
        q = mat.get("evidence_quote") or ""
        sq = squash(q)
        cs = [sq[i:i + 24] for i in range(0, len(sq), 24)]
        cs = [c for c in cs if len(c) >= 12]
        miss = [c for c in cs if c and c not in hay]
        mb = [c for c in cs if c and c not in hay_brief]
        cov = 1 - len(miss) / max(len(cs), 1)
        where = "brief" if not mb else "SI-file/main-text only"
        st = (mat.get("status") or "").upper()
        verdict = "OK"
        if st == "SYNTHESIZED" and cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, mat["material_name_in_paper"], "chunk coverage %.0f%%" % (100 * cov)))
        if len(q) < 80:
            verdict = "SHORT"
            fails.append((safe, mat["material_name_in_paper"], "quote only %d chars" % len(q)))
        print("   [%-11s] %-52s len=%4d cov=%3.0f%% src=%-26s -> %s"
              % (st, mat["material_name_in_paper"][:52], len(q), 100 * cov, where, verdict))
        print("        | %s" % q[:110].replace("\n", " "))

print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)

print()
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    n = {}
    f = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
    for m in tr["materials"]:
        st = (m.get("status") or "UNKNOWN")
        n[st] = n.get(st, 0) + 1
        if st != "SYNTHESIZED":
            continue
        c = m.get("conditions") or {}
        for k in f:
            v = c.get(k)
            if v not in (None, [], {}, ""):
                f[k] += 1
    print("%-32s total=%2d %s fields=%s" % (safe, len(tr["materials"]), n, f))

# ---- verbatim check for every '...' fragment used inside notes_zh/evidence_section ----
print()
print("=" * 70)
print("quoted-fragment check (notes_zh + evidence_section)")
bad = 0
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = ORIG[safe]
    hayx = "".join(squashx(src[k]) for k in PRIORITY)
    for m in tr["materials"]:
        text = (m.get("notes_zh") or "") + " " + (m.get("evidence_section") or "")
        for frag in re.findall(r"'([^'\n]{12,})'", text):
            fs = squashx(frag)
            if len(fs) < 12:
                continue
            if fs not in hayx:
                bad += 1
                print("  MISS %-26s %s :: %r" % (safe, m["material_name_in_paper"][:26], frag[:90]))
print("non-verbatim fragments:", bad)
