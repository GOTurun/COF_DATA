# -*- coding: utf-8 -*-
"""Turn the SI-main package into a queryable dataset and link it to the COF database.

The package is a database in its own right: 296 source papers, 843 structure
readings (MolScribe), 359 unique monomers and two sets of retrosynthesis
predictions for them. Until now it only reached the database as lead notes on
`paper_reports`; this builds the missing layer.

Three rules come from the project's evidence ladder and are enforced here:

  * A monomer reading is evidence about a structure, never about provenance.
    Nothing here writes `paper_doi`; the DOI of a source paper is a bibliographic
    fact from Crossref, not a synthesis claim.
  * ASKCOSv2 / AiZynthFinder output is a model prediction. It is stored under
    `routes` with `kind = "predicted"` so it can never be mistaken for a
    literature procedure in `synthesis_conditions`.
  * Paper-to-record links reuse the same canonical-SMILES subset test as
    crossmatch.py, so the dataset and the annotations agree by construction.

Run:  python build_db.py
"""
import json
import os
import sys
import zipfile
from collections import Counter, defaultdict

import openpyxl
from rdkit import Chem, RDLogger
import cli_help  # noqa: E402  (--help answers, never jobs)

RDLogger.DisableLog("rdApp.*")
sys.stdout.reconfigure(encoding="utf-8")

WORK = os.path.dirname(os.path.abspath(__file__))
COF = os.path.dirname(WORK)
DB = os.path.join(COF, "数据文件", "cof_data_smiles_dois.json")
OUT = os.path.join(COF, "数据文件", "si_main_db.json")
TODO = os.path.join(COF, "数据文件", "si_main_papers_todo.json")
SRC = r"C:\Users\zh447\Downloads\SI-main"

PAPER_DOI = "10.1021/acs.chemmater.6c00008"
SI_DOI = PAPER_DOI + ".s001"
CAVEAT = ("单体结构来自他人用 MolScribe 对论文结构图的机器识别，是化学证据而非合成实据；"
          "routes 是 ASKCOSv2 / AiZynthFinder 的模型预测，不是文献做过实验的路线。")


def canon(smi):
    m = Chem.MolFromSmiles(str(smi or ""))
    return Chem.MolToSmiles(m) if m else None


def load_readings():
    """The 843-row sheet is the authors' own table: detected SMILES, manual
    corrections, and an RDKit-cleaned column. RDKit_clean is what the rest of
    the package was built on, so it wins; the raw detection is kept for audit."""
    wb = openpyxl.load_workbook(os.path.join(SRC, "2D_COF_843_mols.xlsx"),
                                read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))[1:]
    wb.close()
    out = []
    for article_id, suffix, mol_id, detect, corrected, clean, flag in rows:
        if not mol_id:
            continue
        smi = clean or corrected or detect
        out.append({
            "mol_id": str(mol_id).strip(),
            "article_id": str(int(article_id)).zfill(3) if isinstance(article_id, (int, float))
            else str(article_id).strip().zfill(3),
            "suffix": None if suffix is None else int(suffix),
            "smiles_molscribe": detect,
            "smiles_corrected": corrected,
            "smiles_rdkit_clean": clean,
            "smiles": smi,
            "canonical_smiles": canon(smi),
            "flag": flag,
            "source": "MolScribe reading in SI-main 2D_COF_843_mols.xlsx",
        })
    return out


def load_unique():
    path = os.path.join(SRC, "Unique_359.txt")
    out = []
    for i, line in enumerate(open(path, encoding="utf-8")):
        s = line.strip()
        if s:
            out.append({"unique_index": i, "smiles": s, "canonical_smiles": canon(s)})
    return out


def askcos_path(path):
    g = path.get("graph") or {}
    nodes = path.get("nodes") or []
    steps = [n.get("smiles") for n in nodes if n.get("type") == "reaction" and n.get("smiles")]
    prec = [{"smiles": n.get("smiles"), "ppg": n.get("ppg")}
            for n in nodes if n.get("type") == "chemical" and n.get("terminal")]
    return {"depth": g.get("depth"), "precursor_cost": g.get("precursor_cost"),
            "n_steps": len(steps), "steps": steps, "precursors": prec}


def askcos_graph(graph):
    """The virtual set was dumped as one search graph per linker instead of the
    per-path lists the unique set uses, so a route has to be read out of it.

    A chemical is solvable when it is a purchasable terminal, or when some
    disconnection of it has every precursor solvable; a reaction is solvable
    when all of its precursors are. Walking the parent-most chemical this way
    reproduces the same question the path files answer directly."""
    nodes = {n["id"]: n for n in graph.get("nodes") or []}
    kids = defaultdict(list)
    has_parent = set()
    for e in graph.get("edges") or []:
        kids[e["from"]].append(e["to"])
        has_parent.add(e["to"])

    def buyable(n):
        return bool(n.get("terminal")) and isinstance(n.get("ppg"), (int, float))

    memo, route = {}, {}

    def solve(nid, seen=()):
        if nid in memo:
            return memo[nid]
        n = nodes.get(nid) or {}
        if n.get("type") == "chemical":
            if buyable(n):
                memo[nid] = True
                return True
            ok = False
            for r in kids.get(nid, []):
                if r not in seen and solve(r, seen + (nid,)):
                    ok = True
                    route.setdefault(nid, r)
                    break
            memo[nid] = ok
            return ok
        ok = bool(kids.get(nid)) and all(solve(c, seen + (nid,)) for c in kids[nid])
        memo[nid] = ok
        return ok

    roots = [n for n in nodes.values()
             if n.get("type") == "chemical" and n["id"] not in has_parent]
    solved = any(solve(r["id"]) for r in roots)
    # follow the first successful branch to count steps and collect precursors
    steps, precursors = [], []
    if solved:
        cur = next(r["id"] for r in roots if memo.get(r["id"]))
        guard = 0
        while cur in route and guard < 64:
            rid = route[cur]
            steps.append(rid)
            for c in kids.get(rid, []):
                cn = nodes.get(c) or {}
                if not kids.get(c):
                    if buyable(cn):
                        precursors.append({"smiles": c, "ppg": cn.get("ppg")})
                else:
                    cur = c
                    break
            guard += 1
    return {"solved": solved, "n_nodes": len(nodes),
            "n_buyable_terminals": sum(1 for n in nodes.values() if buyable(n)),
            "n_roots": len(roots), "n_steps": len(steps),
            "root_smiles": roots[0]["id"] if roots else None,
            "steps": steps[:8], "precursors": precursors[:12]}


def load_askcos():
    out = {}
    with zipfile.ZipFile(os.path.join(SRC, "predicted_ASKCOSv2.zip")) as zf:
        for name in zf.namelist():
            if not name.endswith(".json") or "/._" in name or "__MACOSX" in name:
                continue
            subset = name.split("/")[1]
            key = os.path.basename(name)[:-5]
            try:
                d = json.loads(zf.read(name))
            except Exception:
                out.setdefault(subset, {})[key] = {"solved": False, "error": "unreadable json"}
                continue
            if "dataGraph" in d:
                rec = askcos_graph(d["dataGraph"])
                rec["format"] = "dataGraph"
            else:
                paths = ((d.get("result") or {}).get("paths") or [])
                rec = {"solved": bool(paths), "n_paths": len(paths),
                       "status_code": d.get("status_code"), "format": "paths"}
                if paths:
                    rec["best"] = askcos_path(paths[0])
                    rec["stats"] = ((d.get("result") or {}).get("stats") or {})
            out.setdefault(subset, {})[key] = rec
    return out


def aizynth_route(route):
    tmpl = route.get("templates") or []
    nodes = route.get("final_nodes") or []
    return {"n_steps": len(tmpl),
            "max_depth": max([t.get("depth") or 0 for t in tmpl], default=0),
            "steps": [t.get("reaction_smiles") for t in tmpl if t.get("reaction_smiles")],
            "precursors": [{"smiles": n.get("smiles"), "in_stock": n.get("in_stock"),
                            "depth": n.get("depth")} for n in nodes]}


def load_aizynth():
    out = {}
    with zipfile.ZipFile(os.path.join(SRC, "predicted_AiZynthFinder.zip")) as zf:
        for name in zf.namelist():
            if "/._" in name or "__MACOSX" in name:
                continue
            subset = name.split("/")[1]
            if name.endswith(".json.gz"):
                # the virtual set ships as one table rather than one file per
                # monomer; only the summary columns are kept, the search trees
                # are megabytes of nodes nothing downstream reads.
                import gzip
                try:
                    t = json.loads(gzip.decompress(zf.read(name)))
                except Exception:
                    continue
                for row in t.get("data") or []:
                    keep = {k: v for k, v in row.items()
                            if k not in ("trees", "profiling", "policy_used_counts",
                                         "stock_info", "top_scores")}
                    keep["solved"] = bool(row.get("is_solved")) or (row.get("number_of_solved_routes") or 0) > 0
                    keep["smiles"] = row.get("target")
                    keep["format"] = "table"
                    out.setdefault(subset, {})[str(row.get("index"))] = keep
                continue
            if not name.endswith(".json"):
                continue
            key = os.path.basename(name).replace("_routes_info", "")[:-5]
            try:
                d = json.loads(zf.read(name))
            except Exception:
                out.setdefault(subset, {})[key] = {"solved": False, "error": "unreadable json"}
                continue
            routes = d.get("routes") or {}
            rec = {"solved": bool(routes), "n_routes": len(routes), "smiles": d.get("smiles")}
            if routes:
                best = routes[sorted(routes)[0]]
                rec["best"] = aizynth_route(best)
                stock = [n for n in (best.get("final_nodes") or []) if n.get("in_stock")]
                rec["n_precursors_in_stock"] = len(stock)
            out.setdefault(subset, {})[key] = rec
    return out


def main():
    cli_help.answer_if_help(__doc__)
    data = json.load(open(DB, encoding="utf-8"))
    idx = json.load(open(os.path.join(WORK, "si_main_index.json"), encoding="utf-8"))
    dois = json.load(open(os.path.join(WORK, "si_main_dois.json"), encoding="utf-8"))

    readings = load_readings()
    unique = load_unique()
    askcos = load_askcos()
    aizynth = load_aizynth()

    # molecule -> database rows, by the same canonical identity the join uses
    row_smiles = defaultdict(set)
    for i, rec in enumerate(data):
        for lig in (rec.get("ligands") or []):
            c = canon((lig or {}).get("smiles"))
            if c:
                row_smiles[c].add(i)

    smi_to_unique = {u["canonical_smiles"]: u["unique_index"] for u in unique if u["canonical_smiles"]}
    mols_by_article = defaultdict(list)
    for m in readings:
        m["unique_index"] = smi_to_unique.get(m["canonical_smiles"])
        m["linked_db_idx"] = sorted(row_smiles.get(m["canonical_smiles"], ()))
        mols_by_article[m["article_id"]].append(m["mol_id"])

    # routes are keyed by monomer number, so attach them to the unique monomer
    for u in unique:
        k = str(u["unique_index"])
        a = askcos.get("Unique_359_ASKCOSv2", {}).get("uniqueMOL_" + k)
        z = aizynth.get("Unique_359_AiZynthFinder", {}).get(k)
        u["from_mol_ids"] = sorted(m["mol_id"] for m in readings
                                   if m["canonical_smiles"] == u["canonical_smiles"])
        u["linked_db_idx"] = sorted(row_smiles.get(u["canonical_smiles"], ()))
        u["routes"] = {
            "kind": "predicted",
            "askcosv2": a,
            "aizynthfinder": z,
        }

    # The two tools number the same virtual linkers differently: AiZynthFinder
    # starts at 0, ASKCOSv2 at 1. Matching root structures show linker[n] is
    # AiZynthFinder's index n-1 for every pair, so the AiZynthFinder index is
    # used as the canonical id and the ASKCOS file is looked up at index+1.
    # One linker (ASKCOS 7 / AiZynthFinder 6) exists on only one side; it is
    # kept rather than dropped, with the missing tool left as null.
    virtual, used = [], set()
    za = aizynth.get("Virtual_109_AiZynthFinder", {})
    zc = askcos.get("Virtual_109_ASKCOSv2", {})
    for num in sorted(za, key=lambda s: int(s)):
        a = zc.get("linker%d" % (int(num) + 1))
        if a:
            used.add(int(num) + 1)
        virtual.append({
            "virtual_index": int(num),
            "name": "linker%d" % int(num),
            "smiles": za[num].get("smiles") or (a or {}).get("root_smiles"),
            "routes": {"kind": "predicted", "askcosv2": a, "aizynthfinder": za[num]},
        })
    for name in sorted(zc, key=lambda s: int("".join(ch for ch in s if ch.isdigit()) or -1)):
        n = int("".join(ch for ch in name if ch.isdigit()) or -1)
        if n in used:
            continue
        virtual.append({
            "virtual_index": None,
            "name": "askcos_only_" + name,
            "smiles": zc[name].get("root_smiles"),
            "routes": {"kind": "predicted", "askcosv2": zc[name], "aizynthfinder": None},
        })

    papers = []
    uniq_can = {u["canonical_smiles"] for u in unique if u["canonical_smiles"]}
    for p in idx["papers"]:
        aid = p["article_id"]
        d = dois.get(aid) or {}
        m = d.get("match") or {}
        doi = (m.get("doi") or "").lower() or None
        rows = sorted(p.get("db_idx") or [])
        body = set(p.get("canonical_smiles") or [])
        # For the papers Crossref could not identify, the records that match on
        # monomers usually already carry a DOI. That is a candidate, not a
        # result: it is what the database believes, so it stays labelled as a
        # hint until a verbatim synthesis paragraph confirms it.
        db_dois = Counter((data[i].get("paper_doi") or "").lower() for i in rows
                          if data[i].get("paper_doi"))
        papers.append({
            "article_id": aid,
            "year": p.get("year"),
            "author": p.get("author"),
            "title_slug": p.get("title_slug"),
            "doi": doi,
            "doi_source": m.get("how") or ("crossref" if doi else None),
            "title": m.get("crossref_title"),
            "journal": d.get("journal"),
            "paper_file": p.get("paper_file"),
            "si_file": p.get("si_file"),
            "n_body_mols": p.get("n_body_mols"),
            "n_si_mols": p.get("n_si_mols"),
            "n_mols_in_843": len(mols_by_article.get(aid, [])),
            "monomers_in_359": sum(1 for c in body if c in uniq_can),
            "canonical_smiles": sorted(body),
            "db_link_kind": p.get("match"),
            "linked_db_idx": rows,
            "linked_cof_names": [data[i].get("cof_name") for i in rows],
            "in_db": bool(rows),
            "doi_hint_from_db": ([{"doi": k, "n_rows": v} for k, v in db_dois.most_common()]
                                 if not doi else None),
        })

    by_kind = Counter(p["db_link_kind"] for p in papers)
    link_rows = Counter(p["db_link_kind"] for p in papers if p["in_db"])
    ask_solved = Counter()
    for u in unique:
        for tool in ("askcosv2", "aizynthfinder"):
            r = (u["routes"] or {}).get(tool)
            if r is None:
                ask_solved[tool + "_missing"] += 1
            else:
                ask_solved[tool + ("_solved" if r.get("solved") else "_unsolved")] += 1
    vsolved = Counter()
    for v in virtual:
        for tool in ("askcosv2", "aizynthfinder"):
            r = (v["routes"] or {}).get(tool)
            if r is None:
                vsolved[tool + "_missing"] += 1
            else:
                vsolved[tool + ("_solved" if r.get("solved") else "_unsolved")] += 1

    mol_linked = sum(1 for m in readings if m["linked_db_idx"])
    rows_covered = len({i for m in readings for i in m["linked_db_idx"]})

    out = {
        "meta": {
            "name": "SI-main: AI-based retrosynthesis of known and unexplored COF monomers",
            "paper_doi": PAPER_DOI,
            "si_doi": SI_DOI,
            "citation": "Chem. Mater. 2026, 38 (15), 7579-7589",
            "source_dir": SRC,
            "caveat_zh": CAVEAT,
            "counts": {
                "papers": len(papers),
                "papers_with_doi": sum(1 for p in papers if p["doi"]),
                "papers_no_doi": sum(1 for p in papers if not p["doi"]),
                "papers_no_doi_with_db_hint": sum(1 for p in papers if not p["doi"] and p["doi_hint_from_db"]),
                "papers_with_db_rows": sum(1 for p in papers if p["in_db"]),
                "readings": len(readings),
                "readings_linked_to_db": mol_linked,
                "unique_monomers": len(unique),
                "virtual_monomers": len(virtual),
                "db_rows_linked": rows_covered,
                "paper_db_link_kind": dict(by_kind),
                "unique_route_status": dict(ask_solved),
                "virtual_route_status": dict(vsolved),
            },
        },
        "papers": papers,
        "monomers": readings,
        "unique_monomers": unique,
        "virtual_monomers": virtual,
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # Two queues fall out of the same data: papers the database has nothing for
    # (need a PDF before anything else) and papers whose DOI never resolved.
    no_rows = [p for p in papers if not p["in_db"]]
    todo = {
        "stats": {"papers": len(papers), "no_db_rows": len(no_rows),
                  "no_db_rows_with_doi": sum(1 for p in no_rows if p["doi"]),
                  "no_db_rows_without_doi": sum(1 for p in no_rows if not p["doi"])},
        "papers": [{"article_id": p["article_id"], "year": p["year"], "author": p["author"],
                    "title": p["title"] or p["title_slug"], "doi": p["doi"],
                    "journal": p["journal"], "n_mols_in_843": p["n_mols_in_843"],
                    "doi_hint_from_db": p["doi_hint_from_db"],
                    "why_zh": "库中无任何记录可对应（单体集合无匹配）" if not p["doi"]
                    else "单体集合与库中行无匹配，需先取 PDF 再走逐字合成段审计"}
                   for p in sorted(no_rows, key=lambda x: (not x["doi"], x["article_id"]))],
    }
    json.dump(todo, open(TODO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(json.dumps(out["meta"]["counts"], indent=1, ensure_ascii=False))
    print("size MB:", round(os.path.getsize(OUT) / 1e6, 2))
    print("->", OUT)
    print("->", TODO, todo["stats"])


if __name__ == "__main__":
    main()
