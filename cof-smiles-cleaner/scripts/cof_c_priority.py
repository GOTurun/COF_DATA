"""Rank C-list by 'has real synthesis recipe in SI' evidence, output download list.

Evidence per C-DOI:
  - "Synthesis of <Label>" heading (strongest)
  - "<Label> was synthesized/prepared/obtained/fabricated ..." passive (strong)
  - "<Label>-COF" mention near (measured|typical|general) procedure (medium)
  - Monomer+mg/mmol quantities within ±500 chars of Label (quality signal)
  - Temperature+time co-occurrence (real recipe)
Then filter to those where at least one label has "recipe evidence >= 2 signals".
Output: 清单C_优先正文下载_20261204.csv sorted by evidence score desc.
"""
import sys, os, csv, re, json, glob
sys.stdout.reconfigure(encoding="utf-8")
os.chdir(r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF")

def N(s): return re.sub(r"\s+", " ", re.sub(r"[^\x20-\x7e]+", " ", s or "")).strip()

SYN_HEAD = re.compile(r"(?i)\b(?:Synthesis|Preparation|Fabrication|Preparative\s+Synthesis|General\s+(?:procedure|synthesis|method))(?:\s+of|\s+for)?\s+([A-Z][A-Za-z0-9\-\u0300-\u036F]{2,40}(?:-COF|COF-|COFs?[-\s]|MCOF|PcCOF|AzoCOF|iCOF)[A-Za-z0-9\-]*)", re.M)
PASSIVE = re.compile(r"([A-Z][A-Za-z0-9\-\u0300-\u036F]{2,40}(?:-COF|COF-|MCOF)[A-Za-z0-9\-]*)\s+was\s+(?:synthesized|prepared|fabricated|obtained|formed|created|designed|engineered|successfully)", re.I)
TYPICAL = re.compile(r"(?i)\b(?:Typically|In\s+a\s+typical|In\s+a\s+typical\s+(?:procedure|synthesis|experiment)|\d+\s+mg[^.]{0,80}(?:was|were)\s+(?:added|dissolved|mixed|placed)[^.]{0,80}(?:to|in)\s+(?:a|an)[^.]{0,50}?(?:autoclave|flask|tube))")
AMT = re.compile(r"\d+\.?\d*\s*(?:mg|mmol|μmol|umol|g(?![a-z])|mol%|equiv)\b", re.I)
TEMP = re.compile(r"\b\d{2,3}(?:\.\d+)?\s*°\s*C\b|\b\d{2,3}(?:\.\d+)?\s*K\b|\bat\s+\d{2,3}\s*degree", re.I)
TIME = re.compile(r"\b\d{1,3}\s*(?:h|hours?|min|days?|d\b)\b", re.I)
SOLVENT = re.compile(r"\b(?:DMF|Dioxane|mesitylene|THF|DMAc|NMP|MeOH|EtOH|n-BuOH|1-butanol|1,4-dioxane|toluene|CH2Cl2|DCM|CHCl3|aniline|acetic acid|AcOH|dioxane|mesitylene|benzene)\b", re.I)

c = list(csv.DictReader(open("数据文件/清单C_缺正文_有SI_20261204.csv", encoding="utf-8-sig")))
db = json.load(open("数据文件/cof_data_smiles_dois.json", encoding="utf-8"))
db_n = {re.sub(r"[^a-z0-9]", "", (r.get("cof_name") or "").lower()) for r in db}

results = []
for r in c:
    doi = r["doi"]
    s = doi.replace("/", "_")
    si_files = glob.glob(f"工作_si_main/text_si/{s}__SI*__mu.txt") + glob.glob(f"_repo/cof-smiles-cleaner/si_text/**/{s}__SI*", recursive=True)
    if not si_files: continue
    try:
        t = N(open(si_files[0], encoding="utf-8", errors="replace").read())
    except Exception:
        continue
    if len(t) < 500: continue
    # find candidate labels
    labels = set()
    head_hits = SYN_HEAD.findall(t)
    pass_hits = PASSIVE.findall(t)
    for x in head_hits + pass_hits:
        # strip trailing words that leaked in ("HIS-COF TFBZ-CHO" → "HIS-COF")
        lab = re.match(r"([A-Z][A-Za-z0-9\-\u0300-\u036F]*?(?:-COF|COF-|MCOF|PcCOF|AzoCOF|iCOF)[A-Za-z0-9\-]*)", x.strip(" -–()."))
        if not lab: continue
        lab = lab.group(1)
        if len(lab) < 5 or lab.endswith("COFs"): continue
        n = re.sub(r"[^a-z0-9]", "", lab.lower())
        if n in db_n: continue  # already in DB
        if not re.search(r"(?:-COF|COF-|MCOF|PcCOF|AzoCOF|iCOF)", lab): continue
        labels.add(lab)
    if not labels:
        continue
    # quality signals
    sig = {
        "has_head": len(head_hits) > 0,
        "has_passive": len(pass_hits) > 0,
        "amount": bool(AMT.search(t)),
        "temp": bool(TEMP.search(t)),
        "time": bool(TIME.search(t)),
        "solvent": bool(SOLVENT.search(t)),
        "typical": bool(TYPICAL.search(t)),
    }
    score = sum(1 for v in sig.values() if v)
    recipe_ok = (sig["amount"] or sig["typical"]) and (sig["temp"] or sig["time"])
    # tier 1: strong evidence — recipe signals
    if sig["has_head"] and sig["amount"] and (sig["temp"] or sig["time"]):
        tier = "1-必下"
    elif sig["has_head"] and recipe_ok:
        tier = "1-必下"
    elif sig["has_passive"] and recipe_ok:
        tier = "1-必下"
    elif sig["has_head"]:
        tier = "2-推荐"
    elif sig["has_passive"]:
        tier = "2-推荐"
    elif recipe_ok and score >= 4:
        tier = "3-备选"
    elif score >= 3:
        tier = "3-备选"
    else:
        continue
    results.append({
        "doi": doi, "publisher": r["publisher"],
        "tier": tier,
        "candidate_labels": "; ".join(sorted(labels)[:6]),
        "n_labels": len(labels),
        "evidence_score": score,
        "has_head": sig["has_head"],
        "amount": sig["amount"],
        "temp": sig["temp"], "time": sig["time"], "solvent": sig["solvent"],
        "typical": sig["typical"],
        "si_size": os.path.getsize(si_files[0]),
        "target_body_filename": f"{s}__main.pdf",
        "doi_url": f"https://doi.org/{doi}",
    })

# sort: tier then score desc, then n_labels desc
TIER_ORDER = {"1-必下": 0, "2-推荐": 1, "3-备选": 2}
results.sort(key=lambda x: (TIER_ORDER[x["tier"]], -x["evidence_score"], -x["n_labels"], x["publisher"], x["doi"]))
print(f"shortlisted C-entries worth body download: {len(results)}")
import collections
by_tier = collections.Counter(x["tier"] for x in results)
print("by tier:", dict(by_tier))
by_pub = collections.Counter(x["publisher"] for x in results)
print("by publisher:", dict(by_pub.most_common()))
print("top 15 preview:")
for x in results[:15]:
    print(f"  {x['tier']} | score {x['evidence_score']} | {x['publisher']:8s} | {x['doi'][:36]:36s} | {x['candidate_labels'][:50]}")

out = "数据文件/清单C_优先正文下载_20261204.csv"
cols = ["doi", "publisher", "tier", "candidate_labels", "n_labels", "evidence_score", "has_head", "amount", "temp", "time", "solvent", "typical", "si_size", "target_body_filename", "doi_url"]
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for x in results: w.writerow(x)
print(f"\nwrote {out}")
