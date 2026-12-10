# -*- coding: utf-8 -*-
"""Prepare per-paper audit inputs for the 1022_1 batch.

two queues:
  A) papers whose DOI is already a DB paper_doi but not yet audited
  B) papers whose DOI is not in the DB -> deterministic ligand-name candidate
     matching against all 2711 entries (a paper that really synthesizes a
     material names its monomers, so ligand hits + condition agreement is the
     evidence base; the agent then has to confirm the synthesis paragraph)
"""
import json, os, re, sys, collections

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
TXT = os.path.join(WORK, "text")
IN = os.path.join(WORK, "inputs")
os.makedirs(IN, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")

jobs = json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
data = json.load(open(os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json"), encoding="utf-8"))

def join(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())

def aliases(name):
    """'2,4,6-triformylphloroglucinol (Tp)' -> both forms, split on parentheses."""
    n = str(name or "").strip()
    out = set()
    for part in re.findall(r"([^()]+)", n):
        j = join(part)
        if len(j) >= 6:                 # skip 1-5 letter noise
            out.add(j)
    return out

by_doi = collections.defaultdict(list)
for idx, e in enumerate(data):
    d = (e.get("paper_doi") or "").lower()
    if d:
        by_doi[d].append(idx)

# ligand alias -> entry indices
alias_idx = collections.defaultdict(set)
for idx, e in enumerate(data):
    for lig in e.get("ligands") or []:
        for a in aliases(lig.get("name")):
            alias_idx[a].add(idx)
print("distinct ligand aliases:", len(alias_idx))

NUM = re.compile(r"(\d{2,3})\s*(?:°\s*C|oC|\bC\b)")
HOUR = re.compile(r"for\s+(?:about\s+|approximately\s+)?(\d+(?:\.\d+)?)\s*(h|hour|day|d)\b", re.I)

def slim(idx):
    e = data[idx]
    sc = e.get("synthesis_conditions") or {}
    cat = sc.get("catalyst") or {}
    return {
        "idx": idx,
        "cof_name": e.get("cof_name"),
        "paper_doi": e.get("paper_doi"),
        "paper_match": e.get("paper_match"),
        "ligands": [{"name": l.get("name"), "amount": l.get("amount"),
                     "molar_ratio": l.get("molar_ratio")}
                    for l in e.get("ligands") or []],
        "solvents": [{"name": s.get("name"), "volume_or_ratio": s.get("volume_or_ratio")}
                     for s in sc.get("solvents") or []],
        "temperature": sc.get("temperature"),
        "time": sc.get("time"),
        "catalyst": {"name": cat.get("name"), "amount": cat.get("amount")} if isinstance(cat, dict) else cat,
        "method": sc.get("method"),
    }

queueA, queueB = [], []
for j in jobs:
    if not j.get("safe") or j["safe"].startswith("NODOI"):
        continue
    tf = os.path.join(TXT, j["safe"] + ".txt")
    if not os.path.exists(tf):
        continue
    text = open(tf, encoding="utf-8", errors="ignore").read()
    jtext = join(text)
    if j.get("db_n") and not j.get("already_1022_1"):
        recs = [slim(i) for i in by_doi[j["doi"].lower()]]
        queueA.append({"doi": j["doi"], "safe": j["safe"], "title": j["zipfile"], "db": recs})
        json.dump({"doi": j["doi"], "title": j["zipfile"], "db_records": recs,
                   "paper_text": text[:26000]},
                  open(os.path.join(IN, j["safe"] + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        continue
    if j.get("already_1022_1"):
        continue
    # ---- queue B: ligand-hit candidates ----
    hits = collections.Counter()
    for a, idxs in alias_idx.items():
        if a in jtext:
            for i in idxs:
                hits[i] += 1
    cands = []
    for i, n in hits.most_common(12):
        if n < 2:
            continue
        e = data[i]
        ligs = [l.get("name") for l in e.get("ligands") or []]
        hit_ligs = [l for l in ligs if any(a in jtext for a in aliases(l))]
        if len(hit_ligs) < 2 and len(ligs) > 1:
            continue
        cands.append({"idx": i, "cof_name": e.get("cof_name"),
                      "db_doi": e.get("paper_doi"),
                      "ligands_in_paper": hit_ligs,
                      "db_temperature": (e.get("synthesis_conditions") or {}).get("temperature"),
                      "db_time": (e.get("synthesis_conditions") or {}).get("time"),
                      "db_solvents": [s.get("name") for s in (e.get("synthesis_conditions") or {}).get("solvents") or []]})
    if cands:
        queueB.append({"doi": j.get("doi"), "safe": j["safe"], "title": j["zipfile"], "n_cand": len(cands)})
        json.dump({"doi": j.get("doi"), "title": j["zipfile"], "candidates": cands,
                   "paper_text": text[:26000]},
                  open(os.path.join(IN, "CAND_" + j["safe"] + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)

print("queue A (DOI in DB, unaudited):", len(queueA))
for q in queueA:
    print("   ", q["safe"], [r["cof_name"] for r in q["db"]])
print("queue B (ligand candidates):", len(queueB))
json.dump({"A": queueA, "B": queueB}, open(os.path.join(WORK, "queues.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("inputs ->", IN, "|", os.path.join(WORK, "queues.json"))
noB = [j["safe"] for j in jobs if j.get("db_n") == 0 and not j.get("already_1022_1")
       and not str(j.get("safe", "")).startswith("NODOI")
       and not any(q["safe"] == j["safe"] for q in queueB)]
print("papers with NO candidate at all:", len(noB))
json.dump(noB, open(os.path.join(WORK, "no_candidate.json"), "w", encoding="utf-8"), indent=1)
