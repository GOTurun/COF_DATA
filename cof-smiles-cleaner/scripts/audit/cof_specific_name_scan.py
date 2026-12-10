# -*- coding: utf-8 -*-
"""Scan a paper's cached body/SI for SPECIFIC COF product names the DB has not
collected — the productive route that beat the abstract-generic wall.

Given a DOI (or a file of DOIs), read its cached full text, find sentences that
both (a) contain a synthesis verb and (b) name a whole-token COF label, then keep
labels absent from the DB (normalised). Emits candidate new-row records with the
verbatim sentence + the paper DOI. Output is CANDIDATES: each still needs an
independent reader before a human approves inserting a row.

Usage:
  python 工作_si_main/cof_specific_name_scan.py --dois 数据文件/_new_labels_ondisk.json
  python 工作_si_main/cof_specific_name_scan.py --doi 10.1002/adma.202207245
"""
import argparse, json, re, glob, os, collections

DB = "数据文件/cof_data_smiles_dois.json"
NORM = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
VERB = re.compile(r"synthesi[sz]|prepar|fabricat|condens|polymeri[sz]|assembl|was grown|obtained", re.I)
# specific product label: an alphanumeric code + optional -COF(-num)/COF-num, NOT a bare class word
LABEL = re.compile(r"\b((?:[A-Z][A-Za-z0-9]{1,15}(?:[-–][A-Za-z0-9]{1,8}){0,3}|[A-Za-z0-9]{1,8}[-–]?\d[A-Za-z0-9\-]*)\s*-?\s*COFs?(?:-\d+)?)\b")
GENERIC = re.compile(r"^(?:[23]d|nanosheet|porous|crystalline|conjugated|ionic|mixed|multivariate|fluorescent|chiral|the|a)?[-–]?COFs?$", re.I)


def slug(d): return d.replace("/", "_").replace(":", "")

def fulltext(doi):
    s = slug(doi); t = []
    for base in ("工作_si_main/text_body", "工作_si_main/text_si"):
        for f in glob.glob(os.path.join(base, "%s__*" % s)):
            try: t.append(re.sub(r"\s+", " ", open(f, encoding="utf-8", errors="replace").read()))
            except Exception: pass
    for f in glob.glob("_repo/cof-smiles-cleaner/paper_text/**/%s__*" % s, recursive=True):
        try: t.append(re.sub(r"\s+", " ", open(f, encoding="utf-8", errors="replace").read()))
        except Exception: pass
    return " ".join(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doi", default="")
    ap.add_argument("--dois", default="", help="json file: list, or {rows:[{doi,...}]}")
    ap.add_argument("--out", default="数据文件/_specific_newnames.json")
    a = ap.parse_args()

    rows = json.load(open(DB, encoding="utf-8"))
    have = set(NORM((r.get("cof_name") or "").split(" (")[0]) for r in rows if r.get("cof_name"))
    have |= set(NORM(r.get("cof_name") or "") for r in rows if r.get("cof_name"))

    dois = []
    if a.doi:
        dois = [a.doi]
    if a.dois:
        d = json.load(open(a.dois, encoding="utf-8"))
        if isinstance(d, dict):
            dois = [x.get("doi") for x in d.get("rows", [])]
        else:
            dois = d
    dois = [x for x in dois if x]

    cands = []
    for doi in dois:
        t = fulltext(doi)
        if not t:
            continue
        for m in LABEL.finditer(t):
            nm = m.group(1).strip(" -–().")
            n = NORM(nm)
            if len(n) < 5 or n in have or GENERIC.match(nm):
                continue
            # require a synthesis verb in the surrounding ~200 chars
            lo = max(0, m.start() - 160); hi = min(len(t), m.end() + 160)
            ctx = t[lo:hi]
            if not VERB.search(ctx):
                continue
            # whole-token check: label not merely a substring of a longer token in text
            cands.append({"label": nm, "norm": n, "doi": doi, "verbatim_snippet": ctx.strip()[:400]})
    # dedup by (norm, doi)
    seen = set(); uniq = []
    for c in cands:
        k = (c["norm"], c["doi"])
        if k in seen: continue
        seen.add(k); uniq.append(c)
    json.dump({"count": len(uniq), "rows": uniq}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("verdict_specific_names: %d DB-absent specific labels from %d papers" % (len(uniq), len(dois)))
    for c in uniq[:25]:
        print("  %-20s %s" % (c["label"][:18], c["doi"][:26]))


if __name__ == "__main__":
    main()
