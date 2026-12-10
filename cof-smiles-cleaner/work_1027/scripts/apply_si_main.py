# -*- coding: utf-8 -*-
"""Write the SI-main cross-check into the database - append only, nothing else.

The supporting information of the Chem. Mater. retrosynthesis paper is a third
party's machine reading of the structures drawn in 296 published COF papers. It is
strong as chemical evidence (the same building blocks read two independent ways)
and weak as provenance evidence (nobody quoted a synthesis paragraph), so it is
allowed to annotate records and never to set a paper_doi.

`paper_reports` is the existing append-only extra-literature list; every entry here
says which relation it is and that the source is a structure reading, so a human
comparing recipes can discount it accordingly.

Run:  python apply_si_main.py            # dry run, prints counts and a sample
      python apply_si_main.py --apply    # backs up the database, then writes
"""
import argparse
import collections
import json
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

WORK = os.path.dirname(os.path.abspath(__file__))
COF = os.path.dirname(WORK)
DB = os.path.join(COF, "数据文件", "cof_data_smiles_dois.json")
CM = os.path.join(WORK, "si_main_crossmatch.json")
MAX_LEADS = 3
BACKLOG = os.path.join(COF, "数据文件", "si_main_download_todo.json")

RELATION = {"confirm": "monomer-set-corroboration",
            "add_paper": "monomer-set-lead",
            "smiles_diff": "monomer-set-conflict"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    cm = json.load(open(CM, encoding="utf-8"))
    dois = json.load(open(os.path.join(WORK, "si_main_dois.json"), encoding="utf-8"))
    data = json.load(open(DB, encoding="utf-8"))

    stats = collections.Counter()
    touched = collections.defaultdict(list)
    backlog = []
    for kind, entries in RELATION.items():
        for e in cm.get(kind) or []:
            v = dois.get(e["article_id"]) or {}
            m = v.get("match") or {}
            rec = {"paper_doi": e.get("doi"),
                   "paper_title": m.get("crossref_title"),
                   "paper_year": m.get("crossref_year") or v.get("year"),
                   "paper_journal": m.get("journal"),
                   "safe": None,
                   "material_name_in_paper": None,
                   "relation": RELATION[kind],
                   "match_how": "canonical_smiles",
                   "si_main_article_id": e["article_id"],
                   "note_zh": ("该论文里机器读出的单体组合与库中记录的单体组合一致"
                                   if kind != "smiles_diff" else
                                   "该论文被本索引收录，但它读出的单体与库中记录不一致"),
                   "si_main_monomers": e.get("si_main_monomers") or
                                        (e.get("canonical_smiles")),
                   "db_monomers": e.get("db_monomers"),
                   "caveat_zh": "来源是他人对论文结构图的机器识别（MolScribe），"
                                "不是本文实验段的逐字实据，只作对照线索，不据此认定 DOI"}
            # Leads go on the rows that actually lack a DOI; stamping every record
            # that shares a common pair of building blocks would bury the reports
            # that came from a real synthesis paragraph.
            if kind == "add_paper":
                rows = e.get("rows_without_doi") or [] if e.get("doi") else []
            elif kind == "smiles_diff":
                rows = e.get("doi_rows") or []
            else:
                rows = e.get("db_idx") or []
            for i in rows:
                if i < len(data):
                    touched[i].append(rec)
                    stats["row-" + RELATION[kind]] += 1
            if kind == "add_paper" and (e.get("rows_without_doi") or []):
                backlog.append({"article_id": e["article_id"], "doi": e.get("doi"),
                                "title": m.get("crossref_title") or v.get("title_slug"),
                                "year": v.get("year"), "author": v.get("author"),
                                "paper_file": e.get("paper_file"), "si_file": e.get("si_file"),
                                "db_idx_without_doi": e["rows_without_doi"],
                                "cof_names": e.get("cof_names")})
        stats["entries-" + RELATION[kind]] = len(cm.get(kind) or [])

    # A record that matches 15 different papers on building blocks alone tells us
    # nothing about which one it came from, so that pile stays in the backlog file.
    for i in [k for k, v in touched.items() if len(v) > MAX_LEADS]:
        stats["capped-generic-rows"] += 1
        stats["capped-generic-annotations"] += len(touched[i])
        touched.pop(i)

    if args.apply:
        for i, recs in touched.items():
            data[i].setdefault("paper_reports", [])
            existing = {(x.get("si_main_article_id"), x.get("relation"))
                        for x in data[i]["paper_reports"]}
            for r in recs:
                if (r["si_main_article_id"], r["relation"]) in existing:
                    stats["already-present"] += 1
                    continue
                data[i]["paper_reports"].append(r)
        bak = DB + ".bak_" + time.strftime("%Y%m%d_%H%M%S")
        shutil.copyfile(DB, bak)
        json.dump(data, open(DB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("backup:", bak)
    json.dump({"stats": {"papers": len(dois), "with_doi": sum(
                  1 for v in dois.values() if (v.get("match") or {}).get("doi")),
                  "leads": len(backlog)},
               "papers": backlog},
              open(BACKLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(dict(stats), indent=1, ensure_ascii=False))
    print("rows to annotate:", len(touched), " backlog ->", BACKLOG, len(backlog))
    for i in sorted(touched)[:6]:
        print("  idx %-5s %-24s %s" % (i, (data[i].get("cof_name") or "")[:24],
                                       [r["relation"] for r in touched[i]]))


if __name__ == "__main__":
    main()
