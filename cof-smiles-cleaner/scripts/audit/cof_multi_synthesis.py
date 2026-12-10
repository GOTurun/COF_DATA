# -*- coding: utf-8 -*-
"""B: multi-synthesis registry. For rows that already have a DOI, find OTHER
papers in the harvest that ALSO claim to synthesize the same COF label but with
a DIFFERENT DOI — evidence that the material has multiple published synthesis
routes. Supplementary only; never changes the row's primary DOI.

Also emits A: the readable mismatch-review list from condition_mismatch --verified.
"""
import json, re, collections, glob, os, sys

DB = "数据文件/cof_data_smiles_dois.json"
HARVEST = "数据文件/_cof_harvest.jsonl"
NORM = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
VERB = re.compile(r"synthesi[sz]|prepar|fabricat|condens|polymeriz|grown", re.I)


def main():
    rows = json.load(open(DB, encoding="utf-8"))
    # harvest label -> set of dois claiming synthesis of it (unglued norm match in title/abstract)
    paper_labels = []   # (normlabel, doi)
    for line in open(HARVEST, encoding="utf-8"):
        line=line.strip()
        if not line: continue
        d=json.loads(line); doi=d.get("doi") or ""
        hay=(d.get("title") or "")+" "+(d.get("abstract") or "")
        if not VERB.search(hay): continue
        # find COF-ish labels mentioned
        for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9\.\-\(\)]{2,26}?\s*-?\s*COFs?\b|COF[-–]?\d[A-Za-z0-9\-]*", hay):
            nm=m.group(0).strip(" -().")
            if len(nm)>=5 and not re.search(r"\s",nm):
                paper_labels.append((NORM(nm), doi, nm))
    idx_labels = collections.defaultdict(set)
    for nl, doi, raw in paper_labels:
        idx_labels[nl].add(doi)

    multi = []
    for i, r in enumerate(rows):
        nm = (r.get("cof_name") or "").split(" (")[0].strip()
        if not nm: continue
        n = NORM(nm); have = r.get("paper_doi")
        if not have: continue          # only rows that already have a primary DOI
        others = [d for d in idx_labels.get(n, ()) if d and d.lower() != have.lower()]
        if others:
            sc = r.get("synthesis_conditions") or {}
            monos = [l.get("name") for l in (r.get("ligands") or []) if isinstance(l,dict) and l.get("name")]
            multi.append({"idx": i, "cof_name": nm, "primary_doi": have,
                          "other_synthesis_papers": sorted(others)[:6],
                          "n_other": len(others),
                          "primary_monomers": [x.split("(")[-1].rstrip(")") for x in monos[:3]],
                          "primary_conditions": {"T": (sc.get("temperature") or {}).get("value"),
                                                 "time": (sc.get("time") or {}).get("value"),
                                                 "cat": (sc.get("catalyst") or {}).get("name")}})
    multi.sort(key=lambda x: -x["n_other"])
    out = {"at": "2026-11-28",
           "note": "Materials already in the DB whose label is claimed-synthesized by OTHER papers too (besides the row's primary DOI). Each entry is a candidate for an additional synthesis-method record after body/SI verification + reader. NOT auto-written.",
           "rows_with_alternatives": len(multi), "records": multi}
    json.dump(out, open("数据文件/_multi_synthesis_records.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # A: readable mismatch review list
    cen = json.load(open("数据文件/_census_verified_20261128.json", encoding="utf-8"))
    items = cen if isinstance(cen, list) else cen.get("results") or cen.get("per_row") or []
    below = []
    for x in items:
        if isinstance(x, dict) and x.get("share") is not None and x["share"] < 0.5 and x.get("doi"):
            below.append(x)
    L = ["# 已有 DOI 但存值命中率 <0.5 的行（审阅清单，不自动撤销）",
         "", "低命中率有两种无害解释：SI 从未落地（该抓）、或该行合并了两篇（该拆）。撤销 DOI 是数据所有者的决定。",
         "", "行号 | 材料名 | 现有 DOI | 命中率 | 已印存值数 | 归属tier", "|---|---|---|---|---|---|"]
    for x in sorted(below, key=lambda z: z["share"]):
        L.append("| %s | %s | %s | %.2f | %d | %s |" % (
            x.get("idx"), (rows[x["idx"]].get("cof_name") or "")[:24], x.get("doi"),
            x.get("share", 0), x.get("present", x.get("matched", 0)), x.get("tier") or x.get("paper_match") or ""))
    open("数据文件/_mismatch_review_20261128.md", "w", encoding="utf-8").write("\n".join(L))
    print("A: mismatch<0.5 rows listed:", len(below))
    print("B: rows with alternative synthesis papers:", len(multi))
    for x in multi[:12]:
        print("  idx%-5d %-18s primary=%s + %d others: %s" % (
            x["idx"], x["cof_name"][:16], x["primary_doi"][:22], x["n_other"], x["other_synthesis_papers"][:2]))
    print("wrote 数据文件/_multi_synthesis_records.json and 数据文件/_mismatch_review_20261128.md")


if __name__ == "__main__":
    main()
