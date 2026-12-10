# -*- coding: utf-8 -*-
"""Stricter candidate ranking for the 1022_1 papers whose DOI is not in the DB.

An entry is only a real candidate when EVERY ligand/monomer named in the DB
record is findable in the paper text, and the paper's own solvothermal numbers
(temperature / time / solvent names) can be compared with the DB record.
"""
import json, os, re, sys, collections

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
INPUTS = os.path.join(WORK, "inputs")
TEXTS = os.path.join(WORK, "text")
sys.stdout.reconfigure(encoding="utf-8")

jobs = json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
data = json.load(open(os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json"), encoding="utf-8"))
A_safe = {j["safe"] for j in jobs if j.get("db_n") and not j.get("already_1022_1")}
done_safe = {j["safe"] for j in jobs if j.get("already_1022_1")}


def join(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def aliases(name):
    out = set()
    for part in re.findall(r"([^()]+)", str(name or "")):
        j = join(part)
        if len(j) >= 6:
            out.add(j)
    return out


# paper text per doi-safe
texts = {}
for f in os.listdir(TEXTS):
    if f.endswith(".txt"):
        t = open(os.path.join(TEXTS, f), encoding="utf-8", errors="ignore").read()
        texts[f[:-4]] = (t, join(t))

# DB ligand alias index
alias_idx = collections.defaultdict(set)
for idx, e in enumerate(data):
    for lig in e.get("ligands") or []:
        for a in aliases(lig.get("name")):
            alias_idx[a].add(idx)

# numbers pulled from the paper for agreement checks
C_RE = re.compile(r"(\d{2,3})\s*(?:°\s*C|o ?C)")
T_RE = re.compile(r"(?:for|at)\s+(\d+(?:\.\d+)?)\s*(h|hour|day|d)\b", re.I)


def paper_numbers(t):
    temps = sorted(set(int(m) for m in C_RE.findall(t) if 20 <= int(m) <= 400))
    times = []
    for v, u in T_RE.findall(t):
        try:
            fv = float(v)
        except ValueError:
            continue
        times.append(round(fv * (24 if u.lower() in ("day", "d") else 1), 2))
    return temps, sorted(set(times))


rows = []
for j in jobs:
    safe = j.get("safe")
    if not safe or safe in done_safe or safe in A_safe or str(safe).startswith("NODOI"):
        continue
    tp = texts.get(safe)
    if not tp:
        continue
    raw, jt = tp
    hits = collections.Counter()
    for a, idxs in alias_idx.items():
        if a in jt:
            for i in idxs:
                hits[i] += 1
    ptemps, ptimes = paper_numbers(raw)
    cands = []
    for i, n in hits.items():
        e = data[i]
        ligs = [l.get("name") for l in e.get("ligands") or []]
        if not ligs or len(ligs) > 4:
            continue
        missing = [l for l in ligs if not any(a in jt for a in aliases(l))]
        if missing:
            continue                      # ALL monomers must appear
        sc = e.get("synthesis_conditions") or {}
        dbt = (sc.get("temperature") or {}).get("value") if isinstance(sc.get("temperature"), dict) else None
        dbh = None
        tm = sc.get("time")
        if isinstance(tm, dict) and tm.get("value") is not None:
            dbh = float(tm["value"]) * (24 if str(tm.get("unit", "")).lower().startswith("day") else 1)
        temp_ok = None
        if isinstance(dbt, (int, float)):
            temp_ok = any(abs(dbt - x) <= 5 for x in ptemps)
        time_ok = None
        if dbh is not None:
            time_ok = any(abs(dbh - x) <= max(1.0, 0.1 * dbh) for x in ptimes)
        score = len(ligs) * 3 + (2 if temp_ok else 0) + (1 if time_ok else 0)
        cands.append({"idx": i, "cof_name": e.get("cof_name"), "db_doi": e.get("paper_doi"),
                      "all_ligands_in_paper": ligs, "score": score,
                      "db_temperature": sc.get("temperature"), "db_time": sc.get("time"),
                      "db_solvents": [s.get("name") for s in sc.get("solvents") or []],
                      "temp_agrees": temp_ok, "time_agrees": time_ok})
    cands.sort(key=lambda c: -c["score"])
    cands = cands[:8]
    if not cands:
        rows.append({"safe": safe, "doi": j.get("doi"), "n": 0})
        continue
    json.dump({"doi": j.get("doi"), "title": j["zipfile"],
               "paper_temps": ptemps[:40], "paper_times_h": ptimes[:40],
               "candidates": cands, "paper_text": raw[:30000]},
              open(os.path.join(INPUTS, "CAND_" + safe + ".json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    rows.append({"safe": safe, "doi": j.get("doi"), "n": len(cands)})

c = collections.Counter(r["n"] for r in rows)
print("papers scored:", len(rows))
print("candidate count distribution:", sorted(c.items()))
print("papers with zero candidates:", c[0])
json.dump(rows, open(os.path.join(WORK, "queues_B2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("-> queues_B2.json")
