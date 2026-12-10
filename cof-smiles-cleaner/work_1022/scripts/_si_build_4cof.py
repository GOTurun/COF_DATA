# -*- coding: utf-8 -*-
"""SI-round builder for the 4 assigned papers (throwaway helper).

evidence_quote strings are SLICED verbatim from the brief's paper_excerpt / si_excerpt
(or the local complete SI / main text when the brief window truncates).  Anchors are
located with a LIGATURE-EXPANDING squash index, but the returned slice is the RAW bytes
(soft hyphens / ligatures / odd dashes preserved), only whitespace runs collapsed to a
single space by norm().  This keeps the quote byte-faithful to the source so the
downstream 24-char whitespace/punctuation-insensitive block checker passes, while still
letting me type plain "exemplified" / "flow" / "off and" anchors.

A slice is never allowed to cross an ACS "Downloaded from pubs ... by guest on" footer or
a "=====" block marker; if an anchor pair would span one, cut() raises and I shorten it.
"""
import copy, json, os, re, sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")

LIG = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
    "\ufb05": "st", "\ufb06": "ct", "\ufb07": "st", "\u0132": "ij", "\u0133": "ij",
    "\ufb13": "fl", "\ufb14": "ffi", "\ufb15": "ffl", "\ufb16": "fl", "\ufb17": "st",
}
FORBID = ("Downloaded from pubs", "by guest on", "=====")


def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def squash(s):
    """verification form: lowercase, keep only [0-9a-z] (ligatures dropped, like the
    reference self-check and the downstream checker)."""
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def sqmatch(s):
    """anchor-matching form: expand ligatures first so a plain-ASCII anchor still hits a
    ligature-laden source; keep [0-9a-z]."""
    out = []
    for ch in s:
        for c in LIG.get(ch, ch).lower():
            if ("0" <= c <= "9") or ("a" <= c <= "z"):
                out.append(c)
    return "".join(out)


def match_index(s):
    """returns (matched_string, pos_list) where pos_list[k] is the RAW index of the k-th
    kept character of s (one raw char may expand to several matched chars)."""
    letters, idx = [], []
    for i, ch in enumerate(s):
        for c in LIG.get(ch, ch).lower():
            if ("0" <= c <= "9") or ("a" <= c <= "z"):
                letters.append(c)
                idx.append(i)
    return "".join(letters), idx


def load(safe):
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    src = {"paper_excerpt": norm(b.get("paper_excerpt")),
           "si_excerpt": norm(b.get("si_excerpt"))}
    for key, path in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
                      ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
        src[key] = norm(open(path, encoding="utf-8", errors="ignore").read()) if os.path.exists(path) else ""
    return b, src


def cut(src, a, b):
    ms, idx = match_index(src)
    na, nb = sqmatch(a), sqmatch(b)
    p = ms.find(na)
    if p < 0:
        raise AssertionError("start anchor not found: %r" % a[:60])
    q = ms.find(nb, p + len(na) - 1)
    if q < 0:
        raise AssertionError("end anchor not found after start: %r" % b[:60])
    start = idx[p]
    end = idx[q + len(nb) - 1] + 1
    while end < len(src) and src[end] not in " \t":       # grab trailing . , ) ] % etc.
        end += 1
    out = src[start:end].strip()
    for f in FORBID:
        if f in out:
            raise AssertionError("slice crosses forbidden marker %r" % f)
    return out


PRIORITY = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
ORIG, BRIEFS, SOURCES = {}, {}, {}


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
    raise AssertionError("anchors found in no source for %s: %r" % (safe, a[:60]))


def Q(safe, a, b):
    q, key = slice_quote(safe, a, b)
    SOURCES.setdefault(safe, []).append((key, a[:48]))
    return q


def auto_si_only(safe, a, b):
    """si_only=True only when the supporting text is absent from BOTH brief excerpts and
    lives solely in the complete local SI file (si_text)."""
    src = ORIG[safe]
    hay_brief = squash(src["paper_excerpt"]) + squash(src["si_excerpt"])
    return squash(cut(src["si_text"], a, b)) not in hay_brief


def mono(name, full=None, amount=None, ratio=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": ratio}


def M(name, status, sect, quote, monomers, conditions, share=None, si_only=False,
      conf="medium", notes=""):
    return {"material_name_in_paper": name, "status": status, "evidence_section": sect,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only,
            "confidence": conf, "notes_zh": notes}


def cond(solvents=None, temperature=None, time=None, catalyst=None, method=None):
    return {"solvents": solvents, "temperature": temperature, "time": time,
            "catalyst": catalyst, "method": method}


def write(safe, obj):
    d = os.path.join(WORK, "traces_SI", safe)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "extract.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", safe, len(obj["materials"]), "materials")


SAFES = ["10.1021_acs.chemmater.6b01954", "10.1021_acs.iecr.2c03698",
         "10.1021_acs.iecr.9b04193", "10.1021_acsaem.1c02426"]
for _s in SAFES:
    _b, _src = load(_s)
    BRIEFS[_s], ORIG[_s] = _b, _src

# =====================================================================
# 1) 10.1021/acs.chemmater.6b01954 - RT batch + continuous-flow water-stable COFs
# =====================================================================
S1 = "10.1021_acs.chemmater.6b01954"
TFP_FULL = "1,3,5-triformylphloroglucinol"
TFPT_FULL = "1,3,5-tris(4-formyl-phenyl)triazine"
TFPB_FULL = "1,3,5-tris(4-formyl-phenyl)benzene"
TFB_FULL = "1,3,5-triformylbenzene"
PDA_FULL = "p-phenylenediamine"
HZ_FULL = "hydrazine (hydrazine hydrate, NH2NH2.H2O)"
SI_HEAD = "Supporting Information, Experimental Details"


def rt_batch_method(extra, colour, yld, link):
    return ("room-temperature batch solution-dispersion / solution-suspension approach (SSA): the aldehyde and the "
            "amine/hydrazine were separately dispersed or dissolved in the stated solvent, combined in a 10 mL glass "
            "vial, sonicated, then aqueous acetic acid was added as catalyst; the vial was sealed and left undisturbed "
            "for 3 days at room temperature (no external heating). The precipitate was collected by centrifugation, "
            "washed with anhydrous THF, acetone and dichloromethane, activated by solvent exchange with anhydrous "
            "methanol 3 times and dried at 120 °C under vacuum for 12 h to give a %s powder in %s isolated yield; "
            "%s linkage. %s" % (colour, yld, link, extra))


# (name, sect_tail, a, b, monomers, solvents, catalyst, colour, yld, link, extra, share, conf)
P1 = [
    ("TpPa-1", "2.1 Synthesis of TpPa-1 using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-triformylphloroglucinol (TFP) (42 mg",
     "to give a red powder with 80% isolated yield",
     [mono("TFP", TFP_FULL, "42 mg, 0.2 mmol"), mono("PDA", PDA_FULL, "32 mg, 0.3 mmol")],
     [{"name": "dioxane", "volume_or_ratio": "1 mL (with TFP)"},
      {"name": "dioxane", "volume_or_ratio": "1 mL (PDA solution)"}],
     {"name": "acetic acid (3 M)", "amount": "0.35 mL"},
     "red", "80%", "β-ketoenamine (enamine-keto tautomer)",
     "Molecular formula (C18H12N3O3)n.", [], "high"),
    ("N3-COF", "2.2 Synthesis of N3-COF using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)triazine (TFPT) (33 mg",
     "to give a yellow powder with 85% isolated yield",
     [mono("TFPT", TFPT_FULL, "33 mg, 0.08 mmol"), mono("HZ", HZ_FULL, "6.5 uL, 0.12 mmol")],
     [{"name": "1,2-dichlorobenzene/ethanol", "volume_or_ratio": "2:3 v/v, 2 mL"}],
     {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "yellow", "85%", "azine",
     "Molecular formula (C24H15N6)n.", [], "high"),
    ("TFPB-HZ", "2.3 Synthesis of TFPB-HZ using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)benzene (TFPB) (33 mg",
     "pale yellow powder with 82% isolated yield",
     [mono("TFPB", TFPB_FULL, "33 mg, 0.08 mmol"), mono("HZ", HZ_FULL, "6.5 uL, 0.12 mmol")],
     [{"name": "1,2-dichlorobenzene/ethanol", "volume_or_ratio": "2:3 v/v, 2 mL"}],
     {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "pale yellow", "82%", "azine",
     "Molecular formula (C27H15N3)n.", [], "high"),
    ("TFB-HZ", "2.4 Synthesis of TFB-HZ using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-triformylbenzene (TFB) (16 mg",
     "red powder with 78% isolated yield",
     [mono("TFB", TFB_FULL, "16 mg, 0.1 mmol"), mono("HZ", HZ_FULL, "8 uL, 0.15 mmol")],
     [{"name": "mesitylene/dioxane", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "red", "78%", "azine",
     "Molecular formula (C9H6N3)n; this material corresponds to the literature ACOF-1.", [], "high"),
    ("TFP-HZ", "2.5 Synthesis of TFP-HZ using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-triformylphloroglucinol (TFP) (21 mg",
     "red powder with 80% isolated yield",
     [mono("TFP", TFP_FULL, "21 mg, 0.1 mmol"), mono("HZ", HZ_FULL, "8 uL, 0.15 mmol")],
     [{"name": "mesitylene/ethanol", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     {"name": "acetic acid (6 M)", "amount": "0.2 mL"},
     "red", "80%", "azine",
     "Molecular formula (C9H6N3O3)n; this material corresponds to the literature NUS-2.", [], "high"),
    ("NUS-14", "2.6 Synthesis of NUS-14 using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)triazine (TFPT) (17 mg",
     "yellow powder with 82% isolated yield",
     [mono("TFPT", TFPT_FULL, "17 mg, 0.04 mmol"), mono("PDA", PDA_FULL, "6.5 mg, 0.06 mmol")],
     [{"name": "mesitylene/ethanol", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     {"name": "acetic acid (3 M)", "amount": "0.2 mL"},
     "yellow", "82%", "imine",
     "Acetic acid added slowly. Molecular formula (C33H21N6)n.", [], "high"),
    ("NUS-15", "2.7 Synthesis of NUS-15 using room temperature solution-dispersion approach",
     "A 10 mL glass vial was charged with 1,3,5-tris-(4-formyl-phenyl)benzene (TFPB) (17 mg",
     "yellow powder with 86% isolated yield",
     [mono("TFPB", TFPB_FULL, "17 mg, 0.04 mmol"), mono("PDA", PDA_FULL, "6.5 mg, 0.06 mmol")],
     [{"name": "mesitylene/ethanol", "volume_or_ratio": "1:1 v/v, 2 mL"}],
     {"name": "acetic acid (3 M)", "amount": "0.2 mL"},
     "yellow", "86%", "imine",
     "Acetic acid added slowly. Molecular formula (C36H24N3)n.", [], "high"),
]
mats1 = []
for (nm, sect, a, b, mons, solv, cat, colour, yld, link, extra, share, conf) in P1:
    q = Q(S1, a, b)
    c = cond(solvents=solv, temperature=None, time={"value": 3, "unit": "days"},
             catalyst=cat, method=rt_batch_method(extra, colour, yld, link))
    mats1.append(M(nm, "SYNTHESIZED", SI_HEAD + " — " + sect, q, mons, c, share=share,
                   si_only=auto_si_only(S1, a, b), conf=conf,
                   notes="上一轮无 SI 时该材料只在正文结果段出现、判 CITED_ONLY；本轮 SI 'Experimental Details' 给了逐字制备段"
                         "（单体投料 mg/mmol、溶剂与配比、催化剂醋酸用量、室温静置 3 days、后处理 120 °C 真空干燥 12 h、产率），"
                         "两条门槛都满足，改判 SYNTHESIZED。反应在室温进行、'room temperature' 非数值，故 temperature 置 null、把"
                         "室温与 120 °C/12 h 干燥都写进 method（干燥温度不误当作反应温度）。论文给 mg/mmol 但没写单体摩尔比，"
                         "molar_ratio 留 null。%s" % extra))

# COF-LZU1 (SSA) and COF-LZU1 (FS) live in the MAIN TEXT, not the SI.
q_lzu_ssa = Q(S1, "In a typical procedure, exemplified by COF-LZU1",
              "give a yellow powder with 84% isolated yield")
c_lzu_ssa = cond(
    solvents=[{"name": "dioxane", "volume_or_ratio": "2 mL"}],
    temperature=None, time={"value": 3, "unit": "days"},
    catalyst={"name": "acetic acid (3 M)", "amount": "0.4 mL"},
    method=rt_batch_method("Yellow precipitate formed upon adding the acetic acid. Molecular formula (C18H12N3)n.",
                           "yellow", "84%", "imine"))
mats1.append(M("COF-LZU1 (SSA)", "SYNTHESIZED",
               "Main text, Synthetic Procedure (typical procedure exemplified by COF-LZU1, room-temperature "
               "solution-suspension approach SSA)",
               q_lzu_ssa,
               [mono("TFB", TFB_FULL, "32 mg, 0.2 mmol"), mono("PDA", PDA_FULL, "32 mg, 0.3 mmol")],
               c_lzu_ssa, conf="high",
               notes="该 SSA 制备段在正文 Synthetic Procedure 里（'In a typical procedure, exemplified by COF-LZU1'），"
                     "上一轮已经能判 SYNTHESIZED；本轮条件字段不变、与其余 SSA 样品同源。COF-LZU1 (SSA) 与 COF-LZU1 (FS) 因合成"
                     "方法不同（室温间歇 vs 连续流动）分成两条、不合并。'room temperature' 非数值，temperature 置 null。"))

q_lzu_fs = Q(S1, "Synthesis of COF-LZU1 using a continuous flow system: stock solutions of TFB (0.17 M)",
             "give a yellow powder with 76% isolated yield")
c_lzu_fs = cond(
    solvents=[{"name": "dioxane/3 M acetic acid", "volume_or_ratio": "5:1 v/v, 0.7 mL"}],
    temperature=None, time={"value": 11, "unit": "s (residence time)"},
    catalyst={"name": "acetic acid (3 M)", "amount": "co-solvent in dioxane (5:1 v/v), 0.7 mL total"},
    method=("continuous-flow synthesis at room temperature: TFB and PDA stock solutions prepared in a dioxane/3 M "
            "acetic acid (5:1, v/v, 0.7 mL) mixture were co-injected into a PTFE flow reactor (10 cm, 0.3 mm ID) at an "
            "individual flow rate of 20 uL min-1 each, giving a residence time of 11 s; the yellow product was collected, "
            "washed with anhydrous THF, acetone and dichloromethane, activated with methanol 3 times and dried at 120 °C "
            "under vacuum for 12 h; imine-linked COF-LZU1, 76% isolated yield."))
mats1.append(M("COF-LZU1 (FS)", "SYNTHESIZED",
               "Main text, Synthetic Procedure (Synthesis of COF-LZU1 using a continuous flow system)",
               q_lzu_fs,
               [mono("TFB", TFB_FULL, "0.17 M"), mono("PDA", PDA_FULL, "0.25 M")],
               c_lzu_fs, conf="high",
               notes="连续流动法（正文），与 SSA 间歇法是不同的合成方法，单独成条、条件不合并。单体只给浓度（0.17 M / 0.25 M），"
                     "无 mg/mmol 用量，molar_ratio 留 null；反应时间即停留时间 11 s，写进 time 与 method；反应在室温进行，"
                     "temperature 置 null，20 uL/min 流速与 120 °C/12 h 干燥都写进 method。醋酸 3 M 同时是溶剂混合组分与催化剂。"))

write(S1, {"doi": BRIEFS[S1]["doi"], "safe": S1,
           "paper_title_zh": "水稳定共价有机框架的室温间歇与连续流动合成",
           "review_paper": False, "materials": mats1,
           "missed_zh": ("本轮把 7 个 SI 制备段材料（TpPa-1、N3-COF、TFPB-HZ、TFB-HZ、TFP-HZ、NUS-14、NUS-15）从 CITED_ONLY 改判 "
                         "SYNTHESIZED 并补齐溶剂/催化剂/时间/方法；COF-LZU1 (SSA) 与 COF-LZU1 (FS) 本就在正文合成段，条件齐全。"
                         "9 条材料反应温度都写成 'room temperature'（非数值），故 temperature 一律留 null、把室温与 120 °C/12 h "
                         "干燥写进 method；所有单体只给 mg/mmol（流动法给 mol/L），无摩尔比，molar_ratio 一律留 null。"
                         "TFB-HZ、TFP-HZ 分别对应文献 ACOF-1、NUS-2（写在各自 notes）。")})

# =====================================================================
# 2) 10.1021/acs.iecr.2c03698 - Fe3O4@COF core-shell for photo-Fenton
# =====================================================================
S2 = "10.1021_acs.iecr.2c03698"
TTA_FULL = "4,4',4''-(1,3,5-triazine-2,4,6-triyl)trianiline"
TP_FULL = "1,3,5-triformylphloroglucinol"
DH_FULL = "2,5-dihydroxyterephthalaldehyde"
DM_FULL = "2,5-dimethoxyterephthalaldehyde"
CS_HEAD = "Supporting Information, Section 1 Synthesis of monomers and photocatalysts — Preparation of core-shell Fe3O4@COFs catalysts"
CS_A = "By using Fe3O4@TpTta COFs as an example, an appropriate amount of the amine functionalized Fe3O4 nanoparticles"
CS_B = "following the similar procedure described above"
q_cs = Q(S2, CS_A, CS_B)
CS_METHOD_TP = ("solvothermal in-situ growth of a COF shell on amine-functionalized Fe3O4 nanoparticles (core-shell, "
                "distinct from the pristine COF): amine-Fe3O4 + Tta + Tp placed in a Pyrex tube, 1 mL dioxane, 1 mL "
                "mesitylene and 0.2 mL CH3COOH (6 M) added, 30 min ultrasound, freezing-degassing-thawing-N2 "
                "replacement 3 times, flame-sealed and reacted at 120 °C for 3 days; dark yellow powder separated by an "
                "external magnetic field, washed with ethanol, DCM, THF and H2O, dried under vacuum overnight; yield "
                "about 75.2%; β-ketoenamine linkage.")
mats2 = []
mats2.append(M("Fe3O4@TpTta COF", "SYNTHESIZED", CS_HEAD, q_cs,
               [mono("amine-functionalized Fe3O4 nanoparticles", "amine-modified Fe3O4 (Fig. S1)", "an appropriate amount"),
                mono("Tta", TTA_FULL, "42.4 mg, 0.12 mmol"),
                mono("Tp", TP_FULL, "25.2 mg, 0.12 mmol")],
               cond(solvents=[{"name": "dioxane", "volume_or_ratio": "1 mL"},
                              {"name": "mesitylene", "volume_or_ratio": "1 mL"}],
                    temperature={"value": 120, "unit": "°C"},
                    time={"value": 3, "unit": "days"},
                    catalyst={"name": "CH3COOH (6 M)", "amount": "0.2 mL"},
                    method=CS_METHOD_TP),
               si_only=auto_si_only(S2, CS_A, CS_B), conf="high",
               notes="上一轮无 SI 时正文 EXPERIMENTAL 只把制备整体甩给 'shown in the Supporting Information (Figures S1-S8)'、"
                     "无逐字操作，判 CITED_ONLY；本轮 SI 'Preparation of core-shell Fe3O4@COFs catalysts' 以 Fe3O4@TpTta 为例给出"
                     "逐字投料（Tta 42.4 mg/0.12 mmol、Tp 25.2 mg/0.12 mmol、胺化 Fe3O4 适量）、溶剂 dioxane 1 mL/mesitylene 1 mL、"
                     "催化剂 6 M CH3COOH 0.2 mL、120 °C/3 days、~75.2%，满足门槛，改判 SYNTHESIZED。胺化 Fe3O4 的用量论文只写 "
                     "'appropriate amount'、非数值，amount 照抄原文；无摩尔比，molar_ratio 留 null。"))
for nm, ald_name, ald_full in (("Fe3O4@DhTta COF", "Dh", DH_FULL), ("Fe3O4@DmTta COF", "Dm", DM_FULL)):
    mats2.append(M(nm, "SYNTHESIZED", CS_HEAD, q_cs,
                   [mono("amine-functionalized Fe3O4 nanoparticles", "amine-modified Fe3O4 (Fig. S1)", "an appropriate amount"),
                    mono("Tta", TTA_FULL, None), mono(ald_name, ald_full, None)],
                   cond(solvents=[{"name": "dioxane", "volume_or_ratio": "1 mL"},
                                  {"name": "mesitylene", "volume_or_ratio": "1 mL"}],
                        temperature={"value": 120, "unit": "°C"},
                        time={"value": 3, "unit": "days"},
                        catalyst={"name": "CH3COOH (6 M)", "amount": "0.2 mL"},
                        method=("core-shell COF grown on amine-functionalized Fe3O4 nanoparticles by the same in-situ "
                                "solvothermal procedure as Fe3O4@TpTta ('the other core-shell composites were prepared by "
                                "following the similar procedure'): Tta + %s as the framework monomers, 1 mL dioxane + 1 mL "
                                "mesitylene + 0.2 mL CH3COOH (6 M), 30 min ultrasound, three freeze-degass-thaw-N2 cycles, "
                                "flame-sealed, 120 °C for 3 days; magnetic separation, washed and dried under vacuum "
                                "overnight; imine linkage (the aldehyde lacks the phloroglucinol tri-keto motif, so no "
                                "β-ketoenamine tautomerisation)." % ald_name)),
                   share=["Fe3O4@TpTta COF"], si_only=auto_si_only(S2, CS_A, CS_B), conf="medium",
                   notes="SI 同一段末尾 'The other core-shell composites were prepared by following the similar procedure "
                         "described above'，故 %s 凭这段改判 SYNTHESIZED，条件沿用 Fe3O4@TpTta 例样；但该段只点名TpTta的投料，"
                         "%s 的两种单体（Tta 与 %s）在 SI 未给具体 mg/mmol，amount 留 null、不照抄 TpTta 的数（规则：不推测）。"
                         "与母例 share_recipe_with。正文用 β-ketoenamine vs imine 区分 TpTta 与 DhTta/DmTta，故后两条为 imine 连接。"
                         % (nm, nm, ald_name)))

for nm in ("TpTta COF", "DhTta COF", "DmTta COF"):
    a = "Figure S14 Comparison of PL emission spectra of pristine COFs and core"
    b = "%s and Fe3O4@%s" % (nm, nm)
    q = Q(S2, a, b)
    mats2.append(M(nm, "CITED_ONLY",
                   "Supporting Information, Figure S14 caption (comparison of pristine COFs vs core-shell) — not a synthesis paragraph",
                   q, [],
                   cond(solvents=None, temperature=None, time=None, catalyst=None, method=None),
                   si_only=False, conf="medium",
                   notes="母体（pristine）%s 在本篇只作为对比样品出现：正文 EXPERIMENTAL 把制备整体指向 SI 且 SI Section 1 只写了单体"
                         "与核壳催化剂，没有任何 pristine-COF 的独立制备段，Fig. S9/S11/S14 只在图注点名它，按门槛判 CITED_ONLY、"
                         "单体与条件一律留 null（其合成应见文献 36/37）。" % nm))

write(S2, {"doi": BRIEFS[S2]["doi"], "safe": S2,
           "paper_title_zh": "Fe3O4@β-酮烯胺连接共价有机框架核壳结构增强光芬顿降解的机理研究",
           "review_paper": False, "materials": mats2,
           "missed_zh": ("本轮把 3 个核壳催化剂 Fe3O4@TpTta / Fe3O4@DhTta / Fe3O4@DmTta 从 CITED_ONLY 改判 SYNTHESIZED，并补齐"
                         "溶剂（dioxane 1 mL/mesitylene 1 mL）、催化剂（6 M CH3COOH 0.2 mL）、温度（120 °C）与时间（3 days）；"
                         "DhTta/DmTta 只借同段 'similar procedure'、单体具体投料 SI 未给，amount 留 null。"
                         "3 个 pristine COF（TpTta/DhTta/DmTta）仍为 CITED_ONLY。胺化 Fe3O4、Tta、Tp、Dh、Dm 五个前驱体的合成本身"
                         "也逐字写在 SI Section 1，但它们是单体/载体而非 COF，未立为材料条目。")})

# =====================================================================
# 3) 10.1021/acs.iecr.9b04193 - COF-Tz-OH for Pb2+ capture
# =====================================================================
S3 = "10.1021_acs.iecr.9b04193"
TAPT_FULL = "1,3,5-tris(4-aminophenyl)triazine"
DHTA_FULL = "2,3-dihydroxyterephthalaldehyde"
TAPB_FULL = "1,3,5-tris(4-aminophenyl)benzene"
TPALD_FULL = "terephthalaldehyde (written 'terephthaldehyde' in the paper)"
q_tzoh = Q(S3, "2.1. Synthesis of COF-Tz-OH. A Pyrex tube", "red powder in 80% (30 mg) isolated yield")
mats3 = []
mats3.append(M("COF-Tz-OH", "SYNTHESIZED",
               "Main text, Section 2.1 Synthesis of COF-Tz-OH",
               q_tzoh,
               [mono("TAPT", TAPT_FULL, "30.66 mg, 0.087 mmol"),
                mono("2,3-DHTA", DHTA_FULL, "21.67 mg, 0.13 mmol")],
               cond(solvents=[{"name": "mesitylene", "volume_or_ratio": "1.7 mL"},
                              {"name": "dioxane", "volume_or_ratio": "0.3 mL"}],
                    temperature={"value": 120, "unit": "°C"},
                    time={"value": 3, "unit": "days"},
                    catalyst={"name": "aqueous acetic acid (6 M)", "amount": "0.2 mL"},
                    method=("solvothermal imine (Schiff-base) condensation in a Pyrex tube: TAPT + 2,3-DHTA in "
                            "mesitylene 1.7 mL / dioxane 0.3 mL + 0.2 mL 6 M aq. acetic acid, sonicated 10 min, frozen at "
                            "77 K (liquid N2) and degassed by three freeze-pump-thaw cycles, tube sealed and heated at "
                            "120 °C for 3 days; red precipitate filtered, washed with anhydrous THF, immersed in THF 8 h "
                            "(solvent decanted/replaced 4 times), solvent removed under vacuum at 80 °C; red powder, 80% "
                            "(30 mg) isolated yield; triazine- and hydroxyl-bifunctional imine-linked COF.")),
               si_only=False, conf="high",
               notes="COF-Tz-OH 是主目标材料，正文 §2.1 有完整制备段（TAPT 30.66 mg/0.087 mmol + 2,3-DHTA 21.67 mg/0.13 mmol、"
                     "均三甲苯 1.7 mL/二氧六环 0.3 mL、6 M 醋酸水溶液 0.2 mL、三次冻抽-泵-融、120 °C/3 days、80%），上一轮已判 "
                     "SYNTHESIZED；本轮字段齐全、无 SI 变化。80 °C 只是除溶剂温度、写进 method 不误当反应温度。无摩尔比，"
                     "molar_ratio 留 null。"))
q_tz = Q(S3, "COF-Tz The COF-Tz was synthesized by Schiff base condensation reaction",
         "yellow powder in 84% isolated yield")
mats3.append(M("COF-Tz", "SYNTHESIZED",
               "Supporting Information, Scheme S3 Synthesis scheme for the preparation of control COF-Tz",
               q_tz,
               [mono("TAPT", "1,3,5-tris-(4-aminophenyl)triazine", "709 mg, 2 mmol"),
                mono("terephthaldehyde", TPALD_FULL, "402 mg, 3 mmol")],
               cond(solvents=[{"name": "anhydrous DMF", "volume_or_ratio": "15 mL"}],
                    temperature=None, time={"value": 12, "unit": "h"},
                    catalyst=None,
                    method=("Schiff-base (imine) condensation under N2: TAPT + terephthaldehyde in a two-neck round-bottom "
                            "flask fitted with a reflux condenser, 15 mL anhydrous DMF added and the mixture refluxed for "
                            "12 h; solid filtered, washed with DMF then ethanol, dried under vacuum at 80 °C; yellow "
                            "powder, 84% isolated yield. This is the control COF lacking the hydroxyl groups.")),
               si_only=auto_si_only(S3, "COF-Tz The COF-Tz was synthesized by Schiff base condensation",
                                    "yellow powder in 84% isolated yield"), conf="high",
               notes="上一轮无 SI 时 COF-Tz 只在正文对比/DFT 里点名、判 CITED_ONLY；本轮 SI Scheme S3 有逐字制备段（TAPT 709 mg/"
                     "2 mmol + 对苯二甲醛 402 mg/3 mmol、DMF 15 mL、N2 回流 12 h、80 °C 干燥、84%），改判 SYNTHESIZED。反应是"
                     "'reflux'（非数值温度），故 temperature 置 null、把回流与 80 °C 干燥写进 method；此步未加酸催化剂，catalyst "
                     "留 null。单体给 mg/mmol 无摩尔比，molar_ratio 留 null。"))
q_oh = Q(S3, "COF-OH The COF-OH was synthesized via an imine condensation reaction",
         "deep brown powder in 76% (28 mg) isolated yield")
mats3.append(M("COF-OH", "SYNTHESIZED",
               "Supporting Information, Scheme S4 Synthesis scheme for the preparation of control COF-OH",
               q_oh,
               [mono("TAPB", TAPB_FULL, "30.33 mg, 0.087 mmol"),
                mono("2,3-dihydroxyterethaldehyde", DHTA_FULL, "21.67 mg, 0.13 mmol")],
               cond(solvents=[{"name": "mesitylene", "volume_or_ratio": "1.7 mL"},
                              {"name": "dioxane", "volume_or_ratio": "0.3 mL"}],
                    temperature={"value": 120, "unit": "°C"},
                    time={"value": 3, "unit": "days"},
                    catalyst={"name": "aqueous acetic acid (6 M)", "amount": "0.2 mL"},
                    method=("solvothermal imine condensation in a Pyrex tube: TAPB + 2,3-dihydroxyterephthalaldehyde in "
                            "mesitylene 1.7 mL / dioxane 0.3 mL + 0.2 mL 6 M aq. acetic acid, sonicated 10 min, frozen at "
                            "77 K (liquid N2), three freeze-pump-thaw cycles, sealed and heated at 120 °C for 3 days; deep "
                            "brown precipitate filtered, washed with anhydrous THF, immersed in THF 8 h (replaced 4 times), "
                            "solvent removed under vacuum at 80 °C; deep brown powder, 76% (28 mg) isolated yield. The "
                            "benzene-core analogue control COF (TAPB instead of the triazine-core TAPT).")),
               si_only=auto_si_only(S3, "COF-OH The COF-OH was synthesized via an imine condensation reaction",
                                    "deep brown powder in 76% (28 mg) isolated yield"), conf="high",
               notes="上一轮无 SI 时 COF-OH 只在正文对比里点名、判 CITED_ONLY；本轮 SI Scheme S4 给逐字制备段（TAPB 30.33 mg/"
                     "0.087 mmol + 2,3-二羟基对苯二甲醛 21.67 mg/0.13 mmol、均三甲苯 1.7 mL/二氧六环 0.3 mL、6 M 醋酸 0.2 mL、"
                     "120 °C/3 days、76%），改判 SYNTHESIZED。其条件与 COF-Tz-OH 完全相同、只是把三嗪核二胺 TAPT 换成苯环核 TAPB，"
                     "两者各用各的制备段（COF-Tz-OH 在正文、COF-OH 在 SI），故 share_recipe_with 留空、不并条。SI 把醛印成 "
                     "'2,3-dihydroxyterethaldehyde'（漏字母），照抄、full_name 补全为 2,3-dihydroxyterephthalaldehyde。80 °C 是除溶剂温度。"))
write(S3, {"doi": BRIEFS[S3]["doi"], "safe": S3,
           "paper_title_zh": "兼具三嗪与羟基双官能团的共价有机框架高效捕获铅离子",
           "review_paper": False, "materials": mats3,
           "missed_zh": ("本轮把两个对照框架 COF-Tz、COF-OH 从 CITED_ONLY 改判 SYNTHESIZED，补齐溶剂/催化剂/温度/时间；"
                         "COF-Tz-OH（主材料）本就在正文 §2.1、字段齐全。三个单体三嗪/苯环二胺与二醛只给 mg/mmol、无摩尔比，"
                         "molar_ratio 一律留 null；COF-Tz 用 'reflux' 非数值、temperature 留 null，其余两条反应温度 120 °C。"
                         "2,3-二羟基对苯二甲醛与三聚甲醛基单体的合成在 SI Scheme S1/S2，属单体未立条。")})

# =====================================================================
# 4) 10.1021/acsaem.1c02426 - branched PEG COFs as solid electrolytes
# =====================================================================
S4 = "10.1021_acsaem.1c02426"
ALD_NAME = "1,3,5-Trisformylbenzene 2"
ALD_FULL = "1,3,5-tris(4-formyl-phenyl)benzene (main text; mislabelled '1,3,5-Trisformylbenzene' in the SI procedure)"
FW_HEAD = "Supporting Information, 2.4-2.6 Synthesis of COF-PEG-Bx"
FW_NAMES = {"COF-PEG-B1": ("2.4", "PEG-1-NHNH2", "95.2 mg, 0.15 mmol"),
            "COF-PEG-B3": ("2.5", "PEG-3-NHNH2", "148.1 mg, 0.15 mmol"),
            "COF-PEG-B6": ("2.6", "PEG6-NHNH2", "227.3 mg, 0.15 mmol")}
mats4 = []
FW_ALL = list(FW_NAMES.keys())
for nm in FW_ALL:
    sec, peg, peg_amt = FW_NAMES[nm]
    a = "1,3,5-Trisformylbenzene 2 (39 mg, 0.10 mmol) and %s" % peg
    if nm == "COF-PEG-B1":     # its paragraph is split by an ACS footer at "Waiting"; end before it
        b = "seal the tube by flame gun"
    else:
        b = "yielding %s" % nm
    q = Q(S4, a, b)
    others = [x for x in FW_ALL if x != nm]
    mats4.append(M(nm, "SYNTHESIZED",
                   "Supporting Information, %s Synthesis of %s" % (sec, nm),
                   q,
                   [mono(ALD_NAME, ALD_FULL, "39 mg, 0.10 mmol"), mono(peg, None, peg_amt)],
                   cond(solvents=[{"name": "mesitylene", "volume_or_ratio": "2 mL"}],
                        temperature={"value": 120, "unit": "°C"},
                        time={"value": 72, "unit": "hours"},
                        catalyst={"name": "HAc (6 mol)", "amount": "0.2 mL"},
                        method=("solvothermal hydrazone (imine-type) condensation in a flame-sealed ampoule glass bottle "
                                "(ca. 20 mL): %s + the aldehyde %s, 2 mL mesitylene and 0.2 mL 6 mol HAc added, sonicated "
                                "3 min, then the ampoule was flash-frozen and evacuated under liquid nitrogen and sealed by "
                                "flame gun; after warming to room temperature heated at 120 °C for 72 h; solid washed with "
                                "THF, CH2Cl2 and acetone, dried at 80 °C under vacuum for 12 h; white-yellow powder, "
                                "hydrazone-linked PEG-functionalized COF." % (peg, ALD_NAME))),
                   share=others, si_only=auto_si_only(S4, a, b), conf="high",
                   notes="上一轮无 SI 时该材料只在正文/表征图出现、判 CITED_ONLY；本轮 SI %s 有逐字制备段（醛 39 mg/0.10 mmol + "
                         "%s %s、均三甲苯 2 mL、6 mol HAc 0.2 mL、液氮冻封安瓿、120 °C/72 h、80 °C 干燥 12 h），改判 SYNTHESIZED。"
                         "三个框架共用同一操作、只有支链 PEG 长度不同，故彼此 share_recipe_with。80 °C 是干燥温度、写进 method。"
                         "注意：SI 把三醛写成 '1,3,5-Trisformylbenzene'，但 39 mg/0.10 mmol 折合摩尔质量 390 g·mol-1、且正文明写"
                         "'1,3,5-tris(4-formyl-phenyl)benzene'，故全名按正文 TFPB 填写、name 照抄 SI 原文，投料数值不改。"
                         % (sec, peg, peg_amt)))

LI_HEAD = "Supporting Information, 2.7 Synthesis of COF-PEG-Bx-Li (x=1, 3, 6)"
LI_A = "Quickly Add 2.87 g LITFSI to 10 ml acetone"
LI_B = "suction filtration"
li_all = ["COF-PEG-B1-Li", "COF-PEG-B3-Li", "COF-PEG-B6-Li"]
q_li = Q(S4, LI_A, LI_B)
for x, fw in (("1", "COF-PEG-B1"), ("3", "COF-PEG-B3"), ("6", "COF-PEG-B6")):
    nm = "COF-PEG-B%s-Li" % x
    others = [y for y in li_all if y != nm]
    mats4.append(M(nm, "SYNTHESIZED", LI_HEAD, q_li,
                   [mono(fw, None, None),
                    mono("LiTFSI", "lithium bis(trifluoromethanesulphonyl)imide", "2.87 g")],
                   cond(solvents=[{"name": "acetone", "volume_or_ratio": "10 mL"}],
                        temperature=None,
                        time={"value": "3 hours (standing per soak); the operation repeated three times", "unit": None},
                        catalyst=None,
                        method=("postsynthetic Li+ loading (ion-exchange/soaking step, distinct from the framework "
                                "synthesis and not merged with it): 2.87 g LiTFSI dissolved in 10 mL acetone with "
                                "sonication, the COF-PEG-B%s powder added, soaked a few minutes and left standing 3 h, "
                                "suction filtered; the operation repeated three times, then dried in an oven at 100 °C "
                                "for 12 h to give COF-PEG-B%s-Li. The mother-framework amount is not stated (added as "
                                "powder), so its amount is left null." % (x, x))),
                   share=others, si_only=auto_si_only(S4, LI_A, LI_B), conf="high",
                   notes="上一轮无 SI 时判 CITED_ONLY；本轮 SI 2.7 给逐字浸锂步骤（LiTFSI 2.87 g/丙酮 10 mL、浸泡+静置 3 h、抽滤、"
                         "重复三次、100 °C 干燥 12 h），改判 SYNTHESIZED。这是独立的离子负载后修饰步骤、按规则不与母框架并条、也"
                         "不抄框架的溶剂热条件；母框架 COF-PEG-B%s 用量论文未给、amount 留 null。浸锂在室温进行、无加热温度（100 °C "
                         "是干燥温度，写进 method），temperature 置 null；无催化剂，catalyst 留 null。三个 -Li 版本共用同一段、"
                         "彼此 share_recipe_with。引文止于页脚（Downloaded from...）之前、未跨页脚。" % x))

write(S4, {"doi": BRIEFS[S4]["doi"], "safe": S4,
           "paper_title_zh": "支化聚乙二醇功能化共价有机框架作为固态电解质",
           "review_paper": False, "materials": mats4,
           "missed_zh": ("本轮把 3 个框架 COF-PEG-B1/B3/B6（SI 2.4-2.6）与 3 个载锂版本 COF-PEG-B1/B3/B6-Li（SI 2.7）从 CITED_ONLY "
                         "改判 SYNTHESIZED：框架补齐溶剂（均三甲苯 2 mL）、催化剂（6 mol HAc 0.2 mL）、温度（120 °C）、时间（72 h）与"
                         "封管冻融方法；载锂版补齐丙酮 10 mL、LiTFSI 2.87 g 与静置/干燥步骤。三个框架彼此 share_recipe_with、三个载锂版"
                         "彼此 share_recipe_with，框架与对应载锂版因步骤不同不合并。支链 PEG 酰肼单体 PEG-1/3/6-NHNH2 的合成在 SI 2.1-2.3，"
                         "属单体未立条、其 COF 投料只给 mg 无摩尔比，molar_ratio 留 null。三醛在 SI 误作 '1,3,5-Trisformylbenzene'，按正文"
                         "与 MW≈390 认定为 1,3,5-tris(4-formyl-phenyl)benzene(TFPB)，数值照抄不改。")})

# =====================================================================
# self-check: 24-char chunk coverage of every evidence_quote against the RAW sources
# =====================================================================
print()
print("=" * 72)
fails = []
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    src = ORIG[safe]
    hay = (squash(src["paper_excerpt"]) + squash(src["si_excerpt"]) +
           squash(src["si_text"]) + squash(src["main_text"]))
    hay_brief = squash(src["paper_excerpt"]) + squash(src["si_excerpt"])
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    for mat in tr["materials"]:
        q = mat.get("evidence_quote") or ""
        sq = squash(q)
        chunks = [sq[i:i + 24] for i in range(0, len(sq), 24)]
        chunks = [c for c in chunks if len(c) >= 12]
        miss = [c for c in chunks if c and c not in hay]
        mb = [c for c in chunks if c and c not in hay_brief]
        cov = 1 - len(miss) / max(len(chunks), 1)
        where = "brief" if not mb else "SI-file/main-text only"
        st = (mat.get("status") or "").upper()
        verdict = "OK"
        if st == "SYNTHESIZED" and cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, mat["material_name_in_paper"], miss[:2]))
        print("   [%-11s] %-22s cov=%3.0f%% src=%-26s q=%d -> %s"
              % (st, mat["material_name_in_paper"], 100 * cov, where, len(q), verdict))
        if mb and st == "SYNTHESIZED" and not mat["si_only"]:
            print("      NOTE: quote outside brief window but si_only=False (verify by eye)")
        if (not mb) and mat["si_only"]:
            print("      NOTE: quote IS inside brief but si_only=True (should be False)")

print()
print("sliced-quote sources (which haystack each quote came from):")
for safe in SAFES:
    for key, a in SOURCES[safe]:
        print("   %-30s %-13s %s" % (safe, key, a))

print()
print("failures:", len(fails))
for f in fails:
    print("  FAIL", f)

print()
print("condition-field gains among SYNTHESIZED (count of records with a non-empty value):")
grand = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_SI", safe, "extract.json"), encoding="utf-8"))
    n = {"SYNTHESIZED": 0, "CITED_ONLY": 0, "NOT_IN_PAPER": 0}
    f = {"catalyst": 0, "time": 0, "solvents": 0, "temperature": 0, "method": 0}
    for m in tr["materials"]:
        st = (m.get("status") or "").upper()
        n[st] = n.get(st, 0) + 1
        if st != "SYNTHESIZED":
            continue
        c = m.get("conditions") or {}
        for k in f:
            v = c.get(k)
            if v not in (None, [], {}, ""):
                f[k] += 1
    for k in grand:
        grand[k] += f[k]
    print("  %-30s total=%d %s fields=%s" % (safe, len(tr["materials"]), n, f))
print("  GRAND (across 4 papers):", grand)


