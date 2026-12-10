# -*- coding: utf-8 -*-
"""Fast name join: which DB cof_names appear literally in each 1022_1 paper.

Index trick: bucket DB names by their first joined token, scan paper tokens,
and only run the boundary regex for names sharing that token.
"""
import json, os, re, sys, collections

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
TEXTS = os.path.join(WORK, "text")
sys.stdout.reconfigure(encoding="utf-8")

data = json.load(open(os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json"), encoding="utf-8"))
jobs = json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
A_safe = {j["safe"] for j in jobs if j.get("db_n")}
done = {j["safe"] for j in jobs if j.get("already_1022_1")}

SYN = re.compile(r"\b(sync\S{0,3}thes|prepar|fabricat|solvotherm|polymeriz|condens|"
                 r"typical procedure|general procedure|was added|sealed|reflux)\w*", re.I)
NEG = re.compile(r"\b(as reported|according to (?:the )?literature|commercial|purchase|"
                 r"obtained from|previously reported|provided by|bought)", re.I)


def join(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


names = {}                     # joined name -> [idx]
for idx, e in enumerate(data):
    jn = join(e.get("cof_name"))
    if 4 <= len(jn) <= 60:
        names.setdefault(jn, []).append(idx)

bucket = collections.defaultdict(set)   # first token -> names starting with it
for jn in names:
    # first alphanumeric run of the ORIGINAL name is the discriminating token
    first = join(re.split(r"[\s\-_,()=/]+", str(next(e.get("cof_name") for e in data
                             if join(e.get("cof_name")) == jn)))[0])
    if len(first) >= 3:
        bucket[first].add(jn)
    for w in re.findall(r"[A-Za-z]{4,}", str(next(e.get("cof_name") for e in data
                          if join(e.get("cof_name")) == jn))):
        bucket[join(w)].add(jn)
print("DB names:", len(names), "buckets:", len(bucket))

pat_cache = {}
def pat(jn):
    if jn not in pat_cache:
        pat_cache[jn] = re.compile(r"(?<![0-9a-z])%s(?![0-9a-z])" % re.escape(jn))
    return pat_cache[jn]

out = []
for j in jobs:
    safe = j.get("safe")
    if not safe or safe in done or safe in A_safe or str(safe).startswith("NODOI"):
        continue
    p = os.path.join(TEXTS, safe + ".txt")
    if not os.path.exists(p):
        continue
    raw = open(p, encoding="utf-8", errors="ignore").read()
    jt = join(raw)
    offs = [i for i, ch in enumerate(raw) if ch.isalnum()]
    cand = set()
    for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9._/+-]{2,}", raw):
        cand |= bucket.get(join(tok), set())
    hits = []
    for jn in cand:
        ms = list(pat(jn).finditer(jt))
        if not ms:
            continue
        syn = neg = 0
        for m in ms[:6]:
            k = min(m.start(), len(offs) - 1)
            window = raw[max(0, offs[k] - 450):offs[k] + 450]
            if SYN.search(window):
                syn += 1
            if NEG.search(window):
                neg += 1
        hits.append({"name": jn, "cof_names": [data[i].get("cof_name") for i in names[jn]],
                     "idxs": names[jn], "occ": len(ms), "syn_ctx": syn, "cite_ctx": neg})
    hits.sort(key=lambda h: (-h["syn_ctx"], -h["occ"]))
    out.append({"safe": safe, "doi": j.get("doi"), "title": j["zipfile"], "hits": hits[:12]})

print("papers examined:", len(out))
print("papers with >=1 literal cof_name hit:", sum(1 for o in out if o["hits"]))
strong = [o for o in out if any(h["syn_ctx"] >= 1 for h in o["hits"])]
print("papers with a hit in synthesis context:", len(strong))
json.dump(out, open(os.path.join(WORK, "name_join.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for o in strong[:20]:
    print("  %-28s %s" % (o["safe"][:28], [h["cof_names"][0] for h in o["hits"][:3]]))
print("-> name_join.json")
