# -*- coding: utf-8 -*-
"""Join queue-B extraction traces onto the database, deterministically.

An extraction trace (traces_B/<safe>/extract.json) only says what the paper
made. This script decides where that belongs in the database:

  1. same name (punctuation/case insensitive)  -> credit that record
  2. same monomer set (canonical SMILES, else abbreviation) -> credit that record
  3. neither                                    -> new record

Everything else is left to apply_traces.py, which still re-checks the verbatim
quote, refuses to paraphrase an existing value away, and holds any record whose
recipe genuinely disagrees with the paper for manual review.

Run:  python join_b.py            # writes traces_join/<safe>/judge_output.json
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import (BASE, DB, WORK, add_smiles, canon_smi, chem_same, squash,
                          lig_key, build_smiles_map, CKEY)  # noqa: E402

TR_B = os.path.join(WORK, "traces_B")
TR_OUT = os.path.join(WORK, "traces_join")
SL_OUT = os.path.join(WORK, "inputs_join")

sys.stdout.reconfigure(encoding="utf-8")


def monomer_key(monomers):
    """Sorted canonical SMILES when every monomer parses, else sorted
    abbreviations - so 'TFB / 1,3,5-triformylbenzene' and 'TFB' compare equal."""
    smis = []
    for m in monomers or []:
        c = canon_smi(m.get("smiles"))
        if c:
            smis.append(c)
    if smis and len(smis) == len([m for m in monomers if m.get("name")]):
        return ("smi", tuple(sorted(smis)))
    names = sorted({squash(m.get("full_name") or m.get("name")) for m in monomers or []
                    if m.get("full_name") or m.get("name")})
    return ("name", tuple(names)) if names else None


def db_keys(data):
    """(kind, value) -> [idx] for every database record."""
    out = {}
    for i, e in enumerate(data):
        names = [squash(e.get("cof_name"))]
        aliases = re.split(r"[,;/]", str(e.get("cof_name") or ""))
        names += [squash(a) for a in aliases if squash(a)]
        for n in set(names):
            if len(n) >= 4:
                out.setdefault(("cof", n), []).append(i)
        k = lig_key(e.get("ligands") or [])
        if k:
            out.setdefault(("lig", k), []).append(i)
        smis = sorted({canon_smi(l.get("smiles")) for l in e.get("ligands") or []
                       if canon_smi(l.get("smiles"))})
        if smis and len(smis) >= 2:
            out.setdefault(("smi", tuple(smis)), []).append(i)
    return out


def monomers_agree(db_ligands, paper_monomers):
    """A shared name is not enough: COFs are defined by their building blocks.
    Zero matched monomers means the paper made a different material that happens
    to reuse the name (CPF-1, CN-COF), so it must become a new record."""
    if not db_ligands or not paper_monomers:
        return True  # cannot decide, let the recipe conflict gate decide
    hits = 0
    for d in db_ligands:
        # The paper gives each block a short label and a long chemical name; the
        # database usually carries only one of the two spellings, so a monomer
        # matches if either of them agrees.
        for p in paper_monomers:
            spellings = [p.get("name"), p.get("full_name")]
            if any(chem_same({"name": d.get("name"), "smiles": d.get("smiles")},
                             {"name": s, "smiles": p.get("smiles")})
                   for s in spellings if s):
                hits += 1
                break
    return hits > 0


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--traces", default="traces_B",
                    help="extraction folder to join (traces_B, traces_SI, ...)")
    ap.add_argument("--out", default="traces_join", help="where judge_output.json goes")
    ap.add_argument("--inputs", default="inputs_join", help="slice-index inputs folder")
    ap.add_argument("--report", default="join_b_report.json")
    args = ap.parse_args()

    global TR_B, TR_OUT, SL_OUT
    TR_B = os.path.join(WORK, args.traces)
    TR_OUT = os.path.join(WORK, args.out)
    SL_OUT = os.path.join(WORK, args.inputs)

    # A PDF named after the wrong DOI keeps that name in its brief; the identity
    # audit settled the real DOI, so the correction is applied at the join rather
    # than by re-reading 150 papers.
    fixes_path = os.path.join(WORK, "doi_fixes.json")
    doi_fixes = json.load(open(fixes_path, encoding="utf-8")) if os.path.exists(fixes_path) else {}

    data = json.load(open(DB, encoding="utf-8"))
    smi_map = build_smiles_map(data)
    index = db_keys(data)
    # every record already credited to a DOI, used to spot a paper describing the
    # same material twice under slightly different names
    doi_rows = {}
    for i, rec in enumerate(data):
        d = (rec.get("paper_doi") or "").lower()
        if d:
            doi_rows.setdefault(d, []).append(i)
    os.makedirs(TR_OUT, exist_ok=True)
    os.makedirs(SL_OUT, exist_ok=True)
    os.makedirs(TR_B, exist_ok=True)
    stats = {"papers": 0, "synthesized": 0, "by_name": 0, "by_monomers": 0,
             "new": 0, "cited_only": 0, "ambiguous": 0, "name_reused": 0,
             "monomer_split": 0, "alias_review": 0, "doi_corrected": 0,
             "same_paper_near_name": 0}
    report = []

    for safe in sorted(os.listdir(TR_B)):
        f = os.path.join(TR_B, safe, "extract.json")
        if not os.path.exists(f):
            continue
        tr = json.load(open(f, encoding="utf-8"))
        doi = (tr.get("doi") or "").lower()
        doi_fix_note = None
        if doi_fixes.get(safe) and doi == doi_fixes[safe].get("from", "").lower():
            doi = doi_fixes[safe]["to"].lower()
            doi_fix_note = doi_fixes[safe].get("why_zh")
            stats["doi_corrected"] += 1
            print("   DOI corrected for %s: %s" % (safe, doi))
        for mat in tr.get("materials") or []:
            # monomer identity is decided by canonical SMILES when the database
            # already knows the compound under this name
            mat["monomers"] = add_smiles(mat.get("monomers") or [], smi_map)
        out_materials = []
        slice_rows = {}
        row = {"safe": safe, "doi": doi, "synth": 0, "hit": 0, "new": 0, "cited": 0}
        for mat in tr.get("materials") or []:
            status = (mat.get("status") or "").upper()
            if status != "SYNTHESIZED":
                if status in ("CITED_ONLY", "NOT_IN_PAPER"):
                    stats["cited_only"] += 1
                row["cited"] += 1
                out_materials.append({"material_name_in_paper": mat.get("material_name_in_paper"),
                                      "status": status,
                                      "evidence_quote": mat.get("evidence_quote"),
                                      "db_idx": [], "conditions": mat.get("conditions"),
                                      "confidence": mat.get("confidence"),
                                      "notes_zh": mat.get("notes_zh")})
                continue
            stats["synthesized"] += 1
            row["synth"] += 1
            name = mat.get("material_name_in_paper")
            cond = dict(mat.get("conditions") or {})
            lig = [{"name": m.get("name"), "amount": m.get("amount") or "NA",
                    "molar_ratio": m.get("molar_ratio") or "NA", "smiles": m.get("smiles")}
                   for m in mat.get("monomers") or []]
            cond["ligands"] = lig
            named = sorted(set(index.get(("cof", squash(name)), [])))
            same = [i for i in named if monomers_agree(data[i].get("ligands") or [],
                                                       mat.get("monomers"))]
            reused = [i for i in named if i not in same]
            hits = set(same)
            how = "name"
            alias = []
            if not hits:
                key, vals = monomer_key(mat.get("monomers")) or (None, None)
                if key == "name":
                    key = "lig"
                # Monomer identity alone does not prove this record came from this
                # paper - the DB may hold the same building blocks under a name from
                # another work (I-COF-B) or a different recipe entirely (TzBA, 60 C
                # with Sc(OTf)3). Keep those for manual review and let the paper's
                # own material become its own record.
                alias = sorted(index.get((key, vals), [])) if vals else []
                how = "monomers"
            # A paper often calls the same material both "WS2@COF" and "WS2@COFs".
            # That is not a name hit, and it is not a different material either, so
            # any row this paper already owns whose name is the same stem goes to
            # manual review instead of being silently duplicated.
            near = []
            if not hits:
                own = doi_rows.get(doi, [])
                stem = squash(name).rstrip("s")
                for i in own:
                    o = squash(data[i].get("cof_name"))
                    if o and o.rstrip("s") and (o.rstrip("s") == stem
                                                or stem.startswith(o.rstrip("s"))
                                                or o.rstrip("s").startswith(stem)):
                        near.append(i)
                # "WS2@COF" and "WS2@COFs" is one material written two ways, so it is
                # a hit. A name carrying a real suffix (-Br, -NH2, large-scale) is a
                # different step and stays its own record, only flagged for review.
                def plural_twin(i):
                    a, b = squash(name), squash(data[i].get("cof_name"))
                    return a != b and a.rstrip("s") == b.rstrip("s") \
                        and abs(len(a) - len(b)) == 1

                plural = [i for i in near if plural_twin(i)]
                if plural:
                    hits = set(plural)
                    how = "name"
                    near = [i for i in near if i not in plural]
            entry = {"material_name_in_paper": name, "status": "SYNTHESIZED",
                     "evidence_section": mat.get("evidence_section"),
                     "evidence_quote": mat.get("evidence_quote"),
                     "db_idx": sorted(hits), "conditions": cond,
                     "confidence": mat.get("confidence"),
                     "notes_zh": mat.get("notes_zh")}
            if near:
                stats["same_paper_near_name"] += 1
                entry["same_paper_candidates"] = [
                    {"idx": i, "cof_name": data[i].get("cof_name")} for i in near]
            if alias:
                stats["alias_review"] += 1
                entry["alias_candidates"] = [
                    {"idx": i, "cof_name": data[i].get("cof_name"),
                     "paper_doi": data[i].get("paper_doi"),
                     "ligands": [l.get("name") for l in (data[i].get("ligands") or [])]}
                    for i in alias]
            if hits:
                stats["by_" + how] += 1
                entry["match_how"] = how
                entry["matched_names"] = [data[i].get("cof_name") for i in sorted(hits)]
            else:
                stats["new"] += 1
                row["new"] += 1
                why = "库里没有这个材料（名字与单体组合都没有），本论文实验段给出制备"
                if alias:
                    why = ("库里没有这个名字的条目；有 %d 条单体相同但名称/出处不同"
                           "（idx %s），不敢替别人的条目认领 DOI，"
                           "本论文的材料按论文自己的名字单独立条，待人工判断是否合并" % (
                               len(alias), ",".join(str(i) for i in alias)))
                if reused:
                    why = ("库里有一条同名但单体完全不同的条目（idx %s：%s），"
                           "本论文的材料另立新条" % (
                               ",".join(str(i) for i in reused),
                               "、".join(str(data[i].get("cof_name")) + "[" +
                                          "/".join(str(l.get("name")) for l in
                                                   (data[i].get("ligands") or [])[:3]) + "]"
                                          for i in reused)))
                    stats["name_reused"] += 1
                entry["new_records"] = [{"cof_name": name, "why": why,
                                        "ligands": lig,
                                        "conditions": mat.get("conditions")}]
            out_materials.append(entry)
            for i in sorted(hits):
                row["hit"] += 1
                slice_rows[i] = {"idx": i, "cof_name": data[i].get("cof_name")}
        judge = {"doi": doi, "safe": safe,
                 "paper_title_zh": tr.get("paper_title_zh"),
                 # the extraction agent does not re-check the print, so a DOI this
                 # script corrected has to arrive already carrying its proof
                 "doi_verified_via": tr.get("doi_verified_via") or
                                     ("doi_fixes.json" if doi_fix_note else None),
                 "doi_note_zh": tr.get("doi_note_zh") or doi_fix_note,
                 "review_paper": tr.get("review_paper", False),
                 "notes_zh": tr.get("missed_zh"),
                 "materials": out_materials}
        d = os.path.join(TR_OUT, safe)
        os.makedirs(d, exist_ok=True)
        json.dump(judge, open(os.path.join(d, "judge_output.json"), "w",
                              encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump({"doi": doi, "db_records": [slice_rows[k] for k in sorted(slice_rows)]},
                  open(os.path.join(SL_OUT, safe + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        stats["papers"] += 1
        report.append(row)

    json.dump({"stats": stats, "per_paper": report},
              open(os.path.join(WORK, args.report), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, indent=1, ensure_ascii=False))
    print("traces ->", TR_OUT)


if __name__ == "__main__":
    main()
