# -*- coding: utf-8 -*-
"""Index the Chem. Mater. "AI-based retrosynthesis of COF monomers" supporting
information (~/Downloads/SI-main) and cross it against our COF database.

The SI hands over two tables: a per-article index (289 papers, the COF paper that
each monomer set came from) and 843 machine-read monomer rows keyed by the same
article_id. Nothing here is a synthesis procedure, so this run only *describes*
the overlap - it writes no database rows. The output is a join table a human can
use to (a) confirm that a database record's building blocks are what the source
paper actually used and (b) queue the papers we do not have yet.

Run:  python build_index.py
"""
import json
import os
import re
import sys

import xlrd
import openpyxl
from rdkit import RDLogger, Chem
import cli_help  # noqa: E402  (--help answers, never jobs)

RDLogger.DisableLog("rdApp.*")
sys.stdout.reconfigure(encoding="utf-8")

SRC = r"C:\Users\zh447\Downloads\SI-main"
WORK = os.path.dirname(os.path.abspath(__file__))
COF = os.path.dirname(WORK)
DB = os.path.join(COF, "数据文件", "cof_data_smiles_dois.json")
OUT = os.path.join(WORK, "si_main_index.json")

# The names are "2005 - Cote et al. - long-title.pdf" - year, corresponding-author
# surname and a hyphenated slug of the title.
FNAME = re.compile(r"^(?P<year>\d{4})\s*-\s*(?P<author>[^-]+?)(?:\s+et\s+al\.?)?\s*-\s*"
                   r"(?P<slug>.+?)_(SI)?\.pdf$", re.I)


def aid_key(v):
    """article_id is a zero-padded string in the xls but Excel turns some cells into
    numbers, and openpyxl hands back an int - all three spellings mean article 100."""
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    try:
        return str(int(float(s))).zfill(3)
    except ValueError:
        return s.zfill(3)


def smiles_field(row):
    """Prefer the hand-corrected structure; RDKit_clean is the machine reading
    after sanitisation, detect_smiles before."""
    for key in ("corrected_smiles", "RDKit_clean", "detect_smiles"):
        v = row.get(key)
        if v and str(v).strip():
            return key, str(v).strip()
    return None, None


def canon(smi):
    m = Chem.MolFromSmiles(smi)
    return Chem.MolToSmiles(m) if m else None


def main():
    cli_help.answer_if_help(__doc__)
    book = xlrd.open_workbook(os.path.join(SRC, "All_2D_COF_paper_index.xls"))
    sheet = book.sheet_by_index(0)
    hdr = [sheet.cell_value(0, c) for c in range(sheet.ncols)]
    papers = {}
    for r in range(1, sheet.nrows):
        row = dict(zip(hdr, [sheet.cell_value(r, c) for c in range(sheet.ncols)]))
        aid = aid_key(row["article_id"])
        p = papers.setdefault(aid, {"article_id": aid})
        m = FNAME.match(str(row["file_name"]))
        p["si_file" if row["suffix"] == 1 else "paper_file"] = row["file_name"]
        if m:
            p.update(year=m.group("year"), author=m.group("author").strip(),
                     title_slug=m.group("slug").replace("-", " "))

    wb = openpyxl.load_workbook(os.path.join(SRC, "2D_COF_843_mols.xlsx"))["molID"]
    rows = list(wb.values)
    hdr = list(rows[0])
    mols = {}
    for raw in rows[1:]:
        row = dict(zip(hdr, raw))
        aid = aid_key(row["article_id"])
        key, smi = smiles_field(row)
        if not smi:
            continue
        c = canon(smi)
        if not c:
            continue
        e = mols.setdefault(aid, {"body": [], "si": []})
        e["si" if row["suffix"] == 1 else "body"].append(
            {"molID": row["molID"], "smiles": smi, "canonical": c,
             "from": key, "flag": row.get("flag")})

    data = json.load(open(DB, encoding="utf-8"))

    def lig_smiles(rec):
        out = []
        for l in rec.get("ligands") or []:
            c = canon(str(l.get("smiles") or ""))
            if c:
                out.append(c)
        return out

    # monomer-set -> database rows, and single monomer -> rows (the set match is
    # the strong one; the single one only tells us "this block is known")
    by_set, by_single = {}, {}
    for i, rec in enumerate(data):
        s = sorted(set(lig_smiles(rec)))
        if len(s) >= 2:
            by_set.setdefault(tuple(s), []).append(i)
        for c in s:
            by_single.setdefault(c, []).append(i)

    stats = {"articles": len(papers), "with_mols": len(mols),
             "db_rows": len(data),
             "db_rows_with_2plus_smiles": len(by_set),
             "match_kind": {}, "monomers": 0}
    join = []
    for aid in sorted(set(papers) | set(mols)):
        p = papers.get(aid, {})
        e = mols.get(aid, {"body": [], "si": []})
        allc = sorted({m["canonical"] for m in e["body"] + e["si"]})
        stats["monomers"] += len(allc)
        # A paper's body and SI usually describe the same set of blocks; whichever
        # window reproduces a database record's monomer combination is the evidence.
        hits, matched_from = set(), []
        for src_name, lst in (("body", e["body"]), ("si", e["si"])):
            s = tuple(sorted({m["canonical"] for m in lst}))
            if len(s) >= 2 and s in by_set:
                hits.update(by_set[s])
                matched_from.append(src_name)
        kind = ("set_" + "+".join(matched_from)) if matched_from else "none"
        if not matched_from:
            for c in allc:
                hits.update(by_single.get(c, []))
            kind = "single_only" if hits else "none"
        stats["match_kind"][kind] = stats["match_kind"].get(kind, 0) + 1
        join.append({"article_id": aid, "year": p.get("year"),
                     "author": p.get("author"), "title_slug": p.get("title_slug"),
                     "paper_file": p.get("paper_file"), "si_file": p.get("si_file"),
                     "n_body_mols": len(e["body"]), "n_si_mols": len(e["si"]),
                     "canonical_smiles": allc,
                     "match": kind, "db_idx": sorted(hits)})

    json.dump({"stats": stats, "papers": join},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(stats, indent=1, ensure_ascii=False))
    print("->", OUT)


if __name__ == "__main__":
    main()
