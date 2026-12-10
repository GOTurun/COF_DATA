# -*- coding: utf-8 -*-
"""COF B-queue extraction builder (MY 4 papers only).

Papers: 10.1021_jacs.7b10642, 10.1002_advs.201801116 (review),
        10.1002_anie.202414658, 10.1016_j.cej.2024.149986

Evidence quotes are sliced as CONTIGUOUS RAW substrings from text/<safe>.txt or
the brief's paper_excerpt so they are literally verbatim. Two self-checks run:
  (a) verbatim 24-char chunk coverage vs briefs/+text/
  (b) position: not in title/abstract block, and not in the front 12% / 1500 chars.
"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")

BASE = os.path.dirname(os.path.abspath(__file__))


def read_raw(rel):
    return open(os.path.join(BASE, rel), encoding="utf-8", errors="ignore").read().replace("\x00", "")


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def flex(phrase):
    return re.compile(r"\s+".join(re.escape(t) for t in phrase.split()))


def span(raw, a, b):
    m1 = flex(a).search(raw)
    if not m1:
        raise SystemExit("start not found: %r" % a[:45])
    m2 = flex(b).search(raw, m1.end())
    if not m2:
        raise SystemExit("end not found: %r" % b[:45])
    return raw[m1.start():m2.end()]


def section_of(flat, pos):
    marks = [(m.start(), m.group()) for m in re.finditer(r"=====.*?=====", flat)]
    cur = "(before first marker)"
    for start, label in marks:
        if pos >= start:
            cur = label.strip("= ")
        else:
            break
    return cur


ABSTRACT_PHRASES = re.compile(
    r"(?:herein,? (?:we|the)|in this (?:work|study|paper)|as illustrated in|scheme \d+\.)", re.I)

# ---- source texts ----------------------------------------------------------
TX_jacs = read_raw(r"text\10.1021_jacs.7b10642.txt")
TX_anie = read_raw(r"text\10.1002_anie.202414658.txt")
TX_cej = read_raw(r"text\10.1016_j.cej.2024.149986.txt")
EX_adv = json.load(open(os.path.join(BASE, "briefs", "10.1002_advs.201801116.json"), encoding="utf-8"))["paper_excerpt"]

# ---- verbatim quotes (contiguous raw slices) -------------------------------
j1 = span(TX_jacs, "TPB-DMTP-COF (hereafter", "was initially chosen as a host material")
j2 = span(TX_jacs, "COF-V, BET = 1150", "the condensation of 1,3,5-tris(4-")
j3 = span(TX_jacs, "S14) was obtained by the condensation", "2,5-dihydroxyterephthalaldehyde")
j4 = span(TX_jacs, "further treatment of COF-OH with a NaOH aqueous", "solution yielded COF-ONa")

a1 = span(TX_anie, "The COFs of ECUT-COF-50 and ECUT-COF-51 are", "two-step strategy as follows")
a2 = span(TX_anie, "ECUT-COF-50 and ECUT-COF-51 are prepared by the second-step", "Schiff-base condensation reaction under acidic")

c1 = span(TX_cej, "To synthesize PIQ, TABQ", "vacuum for 24 h")

v_tpbd = span(EX_adv, "synthesis of spherical", "COF-TpBd was selected for the GC stationary phase")
v_ctf1 = span(EX_adv, "CTF-1@SiO2 microspheres were prepared through the regular trimerization", "onto the surface of cyano")
v_lzu1 = span(EX_adv, "pioneered to synthesize an imine-based COF", "as a novel stationary phase for OT-CEC")
v_ccof5 = span(EX_adv, "to prepare a 3D chiral imine-linked", "methane and chiral")
v_ccof6 = span(EX_adv, "3D chiral amide-linked COF, CCOF-6", "postsynthetic oxidation of the imine linkages")
v_bta = span(EX_adv, "synthesized a hydrazone-based chiral", "based on a bottom-up")

LOCAL = "证据取自本地全文正文，非 brief 节选；"


def mol(name, full=None, amount=None):
    return {"name": name, "full_name": full, "amount": amount, "molar_ratio": None}


def cond(method=None):
    return {"solvents": [], "temperature": None, "time": None, "catalyst": None, "method": method}


def m(name, status, section, quote, monomers, conditions, notes, si_only=False, conf="medium", share=None):
    return {"material_name_in_paper": name, "status": status, "evidence_section": section,
            "evidence_quote": quote, "monomers": monomers, "conditions": conditions,
            "share_recipe_with": share or [], "si_only": si_only, "confidence": conf, "notes_zh": notes}


papers = [
    # 1) JACS enzyme@COF
    {"doi": "10.1021/jacs.7b10642", "safe": "10.1021_jacs.7b10642",
     "paper_title_zh": "共价有机框架中酶的孔环境调控与性能增强", "review_paper": False,
     "materials": [
        m("COF-OMe (TPB-DMTP-COF)", "CITED_ONLY", "Results and Discussion (Materials Preparation)", j1,
          [mol("DMTP", "dimethoxyterephthaldehyde"), mol("TPB", "1,3,5-tris(4-aminophenyl)benzene")],
          cond("solvothermal Schiff-base condensation (solvent/temp/time/catalyst in SI)"),
          LOCAL + "正文只给出两种单体(DMTP+TPB)的缩合，未给用量/溶剂/温度/时间，操作细节在 SI，本 brief 无 SI，故判 CITED_ONLY。",
          si_only=True),
        m("COF-V", "CITED_ONLY", "Results and Discussion", j2,
          [mol("TPB", "1,3,5-tris(4-aminophenyl)benzene"), mol("2,5-divinylterephthalaldehyde", "2,5-divinylterephthalaldehyde")],
          cond("solvothermal Schiff-base condensation (details in SI)"),
          LOCAL + "正文点名单体(TPB+2,5-二乙烯基对苯二甲醛)但无操作参数，细节在缺失的 SI。", si_only=True),
        m("COF-OH", "CITED_ONLY", "Results and Discussion", j3,
          [mol("TPB", "1,3,5-tris(4-aminophenyl)benzene"), mol("2,5-dihydroxyterephthalaldehyde", "2,5-dihydroxyterephthalaldehyde")],
          cond("solvothermal Schiff-base condensation (details in SI)"),
          LOCAL + "正文给出单体(TPB+2,5-二羟基对苯二甲醛)但无用量/条件，细节在缺失的 SI。", si_only=True),
        m("COF-ONa", "CITED_ONLY", "Results and Discussion", j4,
          [], cond("post-synthetic NaOH treatment of COF-OH (details in SI)"),
          LOCAL + "COF-ONa 为 COF-OH 经 NaOH 水溶液后处理所得(非直接缩合)，无操作细节(在缺失 SI)。", si_only=True),
     ],
     "missed_zh": "正文还制备了非 COF 的无定形多孔聚合物 POP-OMe/POP-V(仅点名 DMSO 溶剂)及外购/文献材料 MCM-41、PCN-128y，均不属 COF 提取范围；四个 COF 的完整制备程序在 SI，brief 无 SI。"},
    # 2) ADVS review
    {"doi": "10.1002/advs.201801116", "safe": "10.1002_advs.201801116",
     "paper_title_zh": "多孔有机框架：分析化学中的先进材料（综述）", "review_paper": True,
     "materials": [
        m("COF-TpBd", "CITED_ONLY", "Review body - GC stationary phases", v_tpbd, [], cond(),
          "综述转述他人(Tp+BD 缩合)用于 GC 固定相的制备，非本文自制。", conf="high"),
        m("CTF-1", "CITED_ONLY", "Review body - HPLC", v_ctf1, [], cond(),
          "综述引述 CTF-1 由对苯二甲腈三聚生长在 SiO2 上，属他人工作。", conf="high"),
        m("COF-LZU1", "CITED_ONLY", "Review body - OT-CEC", v_lzu1, [], cond(),
          "综述引述 Niu 等自制亚胺键 COF-LZU1 作 OT-CEC 固定相，非本文合成。", conf="high"),
        m("CCOF-5", "CITED_ONLY", "Review body - chiral HPLC", v_ccof5, [], cond(),
          "综述引述 Han 等自下而上制备的 3D 手性亚胺 COF，非本文自制。", conf="high"),
        m("CCOF-6", "CITED_ONLY", "Review body - chiral HPLC", v_ccof6, [], cond(),
          "CCOF-5 亚胺键后氧化所得手性酰胺 COF，综述转述他人工作。", conf="high"),
        m("BtaMth-COF", "CITED_ONLY", "Review body - chiral HPLC", v_bta, [], cond(),
          "综述引述 Zhang 等制备的腙键手性 COF，非本文自制。", conf="high"),
     ],
     "missed_zh": "这是一篇多孔有机框架在分析化学中应用的综述，讨论了几十种 COF/CTF/PAF(TpPa-1、CTpPa、POF-1/2/3、COF-5 等)，均由文献转述、无本文自制制备段；仅列代表性 COF 且全判 CITED_ONLY。"},
    # 3) ANIE ECUT COFs
    {"doi": "10.1002/anie.202414658", "safe": "10.1002_anie.202414658",
     "paper_title_zh": "氰基功能化 D-A-π-D 共价有机框架整体光合成过氧化氢", "review_paper": False,
     "materials": [
        m("ECUT-COF-50", "CITED_ONLY", "Results and Discussion (synthetic strategy)", a1,
          [mol("BTAC", "3,3',3''-(benzene-1,3,5-triyl)tris(2-(4-aminophenyl)acrylonitrile)"),
           mol("TC", "trithiophene-2,5,8-tricarbaldehyde")],
          cond("two-step (Knoevenagel then solvothermal Schiff-base condensation); procedural detail in SI"),
          LOCAL + "正文只给两步策略与单体(BTAC+TC)及'酸性 Schiff 碱缩合/solvothermal'，无用量/溶剂名/温度/时间/催化剂用量，完整程序在缺失的 SI，故 CITED_ONLY。",
          si_only=True),
        m("ECUT-COF-51", "CITED_ONLY", "Results and Discussion (synthetic strategy)", a2,
          [mol("BTAC", "3,3',3''-(benzene-1,3,5-triyl)tris(2-(4-aminophenyl)acrylonitrile)"),
           mol("TB", "4,4',4''-(1,3,5-triazine-2,4,6-triyl)tribenzaldehyde")],
          cond("two-step (Knoevenagel then solvothermal Schiff-base condensation); procedural detail in SI"),
          LOCAL + "同段给出单体 BTAC+TB，但仅有策略描述无操作参数，细节在缺失 SI。", si_only=True),
     ],
     "missed_zh": "中间体 BTAC 由 AC(4-aminobenzyl cyanide)+BT(苯均三醛)经 Knoevenagel 反应制得，正文亦无用量/条件；两 COF 的 solvothermal 完整配方(单体用量、溶剂体积、酸催化剂、温度、时间)在 SI，brief 无 SI。"},
    # 4) CEJ PIQ-COF
    {"doi": "10.1016/j.cej.2024.149986", "safe": "10.1016_j.cej.2024.149986",
     "paper_title_zh": "氧化还原活性聚酰亚胺-醌共价有机框架负极用于水系质子电池", "review_paper": False,
     "materials": [
        m("PIQ-COF (PIQ)", "SYNTHESIZED", "2. Material and methods - 2.1 Synthesis", c1,
          [mol("TABQ", "2,3,5,6-tetraaminobenzoquinone", "0.2 mmol, 33.6 mg"),
           mol("NTCDA", "naphthalenetetracarboxylic dianhydride", "0.4 mmol, 107 mg")],
          {"solvents": [{"name": "NMP (N-methyl-2-pyrrolidone)", "volume_or_ratio": "3 mL"},
                        {"name": "DMF (N,N-dimethylformamide)", "volume_or_ratio": "3 mL"}],
           "temperature": {"value": 180, "unit": "\u00b0C"},
           "time": {"value": 5, "unit": "days"},
           "catalyst": {"name": "isoquinoline", "amount": "1.6 mL"},
           "method": "solvothermal in Schlenk tube, degassed/purged with Ar x3, 100 rpm magnetic stirring"},
          LOCAL + "2.1 Synthesis 段给出单体(TABQ+NTCDA)及用量、溶剂(NMP/DMF)、催化剂(异喹啉)、温度(180°C)、时间(5天)，满足 SYNTHESIZED 判据；TABQ 本身按文献方法制备。",
          conf="high"),
     ],
     "missed_zh": "正极 CuHCF(六氰合铁酸铜，非 COF)未纳入提取；TABQ 单体按文献方法自制。brief 的 experimental 块被截断为参考文献，制备段取自本地全文正文。"},
]


# ---- self-check ------------------------------------------------------------
def verbatim(quote, hay_squash):
    q = squash(quote)
    cs = [q[i:i+24] for i in range(0, len(q), 24)]
    cs = [c for c in cs if len(c) >= 12]
    miss = [c for c in cs if c not in hay_squash]
    cov = (len(cs) - len(miss)) / len(cs) if cs else 0.0
    return cov, miss


def position_ok(quote, safe):
    bj = json.load(open(os.path.join(BASE, "briefs", safe + ".json"), encoding="utf-8"))
    excerpt = bj.get("paper_excerpt") or ""
    flat_ex = norm(excerpt)
    q = norm(quote)
    pos = flat_ex.find(q[:80])
    if pos >= 0:
        sect = section_of(flat_ex, pos)
        if "abstract" in sect.lower():
            return False, "excerpt section=%s (ABSTRACT)" % sect
        if ABSTRACT_PHRASES.search(q[:120]) and pos < 2600:
            return False, "abstract phrase in excerpt"
        return True, "excerpt section=%s pos=%d" % (sect, pos)
    full = os.path.join(BASE, "text", safe + ".txt")
    tf = norm(open(full, encoding="utf-8", errors="ignore").read().replace("\x00", "")) if os.path.exists(full) else ""
    fpos = tf.find(q[:80])
    if fpos >= 0:
        return (not (fpos < 1500 or fpos < 0.12 * len(tf))), "fulltext pos=%d/%d (%.1f%%)" % (fpos, len(tf), 100 * fpos / len(tf))
    hs, ns = squash(tf), squash(q)
    p = hs.find(ns[:60])
    if p < 0:
        return False, "not found anywhere"
    pct = p / len(hs) * 100
    return (pct >= 12), "fulltext squashed ~%.1f%%" % pct


problems = 0
for tr in papers:
    safe = tr["safe"]
    d = os.path.join(BASE, "traces_B", safe)
    os.makedirs(d, exist_ok=True)
    json.dump(tr, open(os.path.join(d, "extract.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bj = json.load(open(os.path.join(BASE, "briefs", safe + ".json"), encoding="utf-8"))
    hay = squash(bj.get("paper_excerpt") or "") + squash(bj.get("si_excerpt") or "") + squash(read_raw(os.path.join("text", safe + ".txt")))
    counts = {}
    print("\n==== %s  (review=%s) ====" % (safe, tr["review_paper"]))
    for mm in tr["materials"]:
        counts[mm["status"]] = counts.get(mm["status"], 0) + 1
        cov, miss = verbatim(mm["evidence_quote"], hay)
        pok, why = position_ok(mm["evidence_quote"], safe)
        tag = "OK" if (cov >= 1.0 and pok) else "PROBLEM"
        if tag == "PROBLEM":
            problems += 1
        print(" [%-10s] %-22s verbatim=%.0f%% position=%s %s" % (
            mm["status"], mm["material_name_in_paper"][:22], 100 * cov, "PASS" if pok else "FAIL", tag))
        print("       ->", why)
        for c in miss[:3]:
            print("       MISSCHUNK:", c)
    print(" counts:", counts)

print("\n---- json.load validation ----")
for tr in papers:
    fp = os.path.join(BASE, "traces_B", tr["safe"], "extract.json")
    json.load(open(fp, encoding="utf-8"))
    print("valid:", tr["safe"], "problems_total=", problems)
print("DONE problems=%d" % problems)
