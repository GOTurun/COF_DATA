# -*- coding: utf-8 -*-
"""Cross-check the SI-main paper list against the COF database, two ways at once.

The supporting information gives, per source paper, the building blocks a model
read off the structures in that paper. Our database gives, per COF record, the
monomers we believe went into it plus the DOI we believe the record came from.
Comparing them on chemical identity (canonical SMILES) and on literature identity
(DOI) surfaces three things worth acting on, and none of them is a write:

  confirm      - the record's DOI is the paper whose monomers match: two
                 independent routes agree.
  add_paper    - the monomers match a record that carries no DOI, and the paper
                 is identified here: a lead to chase, still needs a verbatim
                 synthesis paragraph before the DOI goes in.
  smiles_diff  - the record credits a paper this index also lists, but the
                 building blocks read out of that paper disagree: one of the two
                 structure interpretations is wrong.

Run:  python crossmatch.py
"""
import json
import os
import re
import sys

from rdkit import RDLogger, Chem
import cli_help  # noqa: E402  (--help answers, never jobs)

RDLogger.DisableLog("rdApp.*")
sys.stdout.reconfigure(encoding="utf-8")

WORK = os.path.dirname(os.path.abspath(__file__))
COF = os.path.dirname(WORK)
DB = os.path.join(COF, "数据文件", "cof_data_smiles_dois.json")
OUT = os.path.join(WORK, "si_main_crossmatch.json")


def canon(smi):
    m = Chem.MolFromSmiles(str(smi or ""))
    return Chem.MolToSmiles(m) if m else None


def main():
    cli_help.answer_if_help(__doc__)
    data = json.load(open(DB, encoding="utf-8"))
    dois = json.load(open(os.path.join(WORK, "si_main_dois.json"), encoding="utf-8"))
    idx = json.load(open(os.path.join(WORK, "si_main_index.json"), encoding="utf-8"))
    by_aid = {p["article_id"]: p for p in idx["papers"]}

    row_smiles, row_doi = {}, {}
    for i, rec in enumerate(data):
        s = frozenset(c for c in (canon((l or {}).get("smiles"))
                                  for l in (rec.get("ligands") or [])) if c)
        if len(s) >= 2:
            row_smiles.setdefault(s, []).append(i)
        d = (rec.get("paper_doi") or "").lower()
        if d:
            row_doi.setdefault(d, []).append(i)

    out = {"confirm": [], "add_paper": [], "smiles_diff": [], "unmatched_papers": []}
    for aid, v in sorted(dois.items()):
        m = (v.get("match") or {}).get("doi")
        m = m.lower() if m else None
        p = by_aid.get(aid, {})
        allc = frozenset(p.get("canonical_smiles") or [])
        # rows that match on the full monomer set rather than one shared block
        strong = {i for s, rows in row_smiles.items() if s <= allc for i in rows}
        if m and m in row_doi:
            doi_rows = set(row_doi[m])
            if strong & doi_rows:
                out["confirm"].append({"article_id": aid, "doi": m, "db_idx": sorted(strong & doi_rows),
                                       "si_main_monomers": sorted(allc),
                                       "cof_names": [data[i].get("cof_name") for i in sorted(strong & doi_rows)],
                                       "paper_match": [data[i].get("paper_match") for i in sorted(strong & doi_rows)],
                                       "paper": "%s %s" % (v.get("year"), v.get("author"))})
            else:
                out["smiles_diff"].append({
                    "article_id": aid, "doi": m, "doi_rows": sorted(doi_rows),
                    "cof_names": [data[i].get("cof_name") for i in sorted(doi_rows)],
                    "db_monomers": sorted({c for i in doi_rows
                                           for c in (canon((l or {}).get("smiles"))
                                                     for l in (data[i].get("ligands") or [])) if c}),
                    "si_main_monomers": sorted(allc),
                    "paper": "%s %s %s" % (v.get("year"), v.get("author"),
                                           (v.get("match") or {}).get("crossref_title", "")[:70])})
            continue
        if strong:
            nodoi = [i for i in sorted(strong) if not (data[i].get("paper_doi") or "")]
            out["add_paper"].append({
                "article_id": aid, "doi": m, "db_idx": sorted(strong),
                "rows_without_doi": nodoi,
                "cof_names": [data[i].get("cof_name") for i in sorted(strong)],
                "si_main_monomers": sorted(allc),
                "paper": "%s %s" % (v.get("year"), v.get("author")),
                "paper_file": p.get("paper_file"), "si_file": p.get("si_file"),
                "si_main_has_fulltext": False})
        elif not m:
            out["unmatched_papers"].append({"article_id": aid,
                                            "title_slug": v.get("title_slug"),
                                            "year": v.get("year"), "author": v.get("author")})

    stats = {"db_rows": len(data), "si_main_papers": len(dois),
             "papers_with_doi": sum(1 for v in dois.values() if (v.get("match") or {}).get("doi")),
             "confirm": len(out["confirm"]), "add_paper": len(out["add_paper"]),
             "smiles_diff": len(out["smiles_diff"]),
             "unmatched_papers": len(out["unmatched_papers"]),
             "rows_touched": len({i for k in ("confirm", "add_paper")
                                  for e in out[k] for i in e.get("db_idx", [])})}
    out["stats"] = stats
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(stats, indent=1, ensure_ascii=False))
    for k in ("confirm", "add_paper", "smiles_diff"):
        print("\n== %s (%d)" % (k, len(out[k])))
        for e in out[k][:8]:
            print("  ", e.get("article_id"), e.get("doi"), "|", str(e.get("cof_names"))[:70])
    print("->", OUT)


if __name__ == "__main__":
    main()
