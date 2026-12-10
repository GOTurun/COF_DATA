# -*- coding: utf-8 -*-
"""Briefs for the SI-main papers the database has no records for.

Same contract as the 1022_1 batches - the agent reports only what the paper
itself made, and matching against the database stays deterministic - with one
addition: every brief carries the monomer structures the SI-main package read
off that paper's figures. Those act as a whitelist. An agent's SMILES that is
not in that set is a misidentification or a different block, so it must be
reported rather than written.

No SI is available for this batch yet (the publisher paywalls are the blocker),
so `has_si` is false unless a harvested file exists.
"""
import json
import os
import re
import sys
import cli_help  # noqa: E402  (--help answers, never jobs)

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
SIM = os.path.join(BASE, "工作_si_main")
CORPUS = os.path.join(BASE, "_repo", "cof-smiles-cleaner", "papers")
OUT = os.path.join(WORK, "briefs")
INP = os.path.join(WORK, "inputs_join_sim")
os.makedirs(OUT, exist_ok=True)
os.makedirs(INP, exist_ok=True)

# A bare "experimental" also appears in results prose ("experimental PXRD
# patterns") and in the Supporting Information blurb, so the old first-hit
# search anchored the window on the wrong paragraph and skipped the whole
# body before it. Only section-title forms are trusted now, and the body is
# always included so a procedure written up under Results survives.
REAL_HEAD = re.compile(
    r"(?:■\s*)?(?:EXPERIMENTAL\s*SECTION|Experimental\s+Section|Materials\s+and\s+Methods"
    r"|Synthetic\s+Procedures|General\s+(?:Synthetic\s+)?Procedures?)\b", re.I)
MAIN_BUDGET = 36000


def excerpt(text):
    n = len(text)
    spans = [("title/abstract", 0, min(n, 2000)),
             ("body", 2000, min(n, 18000))]
    m = REAL_HEAD.search(text)
    if m:
        spans.append(("experimental", m.start(), min(n, m.start() + 14000)))
    covered = [(a, b) for _, a, b in spans]
    seen = 0
    for mm in re.finditer(r"synthesis of ([A-Za-z0-9][^\n.]{0,60})", text, re.I):
        p = mm.start()
        if p > 0.85 * n or seen >= 6:
            break
        if any(a - 300 <= p <= b for a, b in covered):
            continue
        spans.append(("inline procedure @%d" % p, max(0, p - 200), min(n, p + 1400)))
        covered.append((p - 200, p + 1400))
        seen += 1
    used, out = 0, []
    for label, a, b in spans:
        room = MAIN_BUDGET - used
        if room <= 200:
            break
        chunk = text[a:b][:room].strip()
        if not chunk:
            continue
        used += len(chunk)
        out.append("\n===== %s =====\n%s" % (label, chunk))
    return "".join(out)


def main():
    cli_help.answer_if_help(__doc__)
    loc = json.load(open(os.path.join(SIM, "si_main_locate.json"), encoding="utf-8"))
    dois = json.load(open(os.path.join(SIM, "si_main_dois.json"), encoding="utf-8"))
    idx = {p["article_id"]: p for p in
           json.load(open(os.path.join(SIM, "si_main_index.json"), encoding="utf-8"))["papers"]}
    db = json.load(open(os.path.join(BASE, "数据文件", "cof_data_smiles_dois.json"), encoding="utf-8"))

    only_bad = "--need-manual" in sys.argv
    index = []
    for r in loc:
        if only_bad and r["status"] != "need_manual":
            continue
        if not only_bad and r["status"] not in ("local", "oa_link"):
            continue
        safe = (r["doi"] or "").replace("/", "_")
        tp = os.path.join(SIM, "text", safe + ".txt")
        text = open(tp, encoding="utf-8", errors="ignore").read() if os.path.exists(tp) else ""
        if only_bad:
            text = ""
        d = dois.get(r["article_id"], {})
        m = d.get("match") or {}
        p = idx.get(r["article_id"], {})
        si = ""
        p_local = os.path.join(WORK, "si_text", safe + ".txt")
        if os.path.exists(p_local):
            si = open(p_local, encoding="utf-8", errors="ignore").read()
        brief = {
            "article_id": r["article_id"],
            "doi": r["doi"],
            "safe": safe,
            "title": m.get("crossref_title") or r["title"],
            "title_zh": "",
            "year": m.get("crossref_year") or r["year"],
            "journal": m.get("journal") or "",
            "authors": r.get("author"),
            "has_si": bool(si),
            "si_source": p_local if si else "",
            "si_kind": "harvested" if si else "",
            "si_full_chars": len(si),
            "known_monomers_from_figures": p.get("canonical_smiles") or [],
            "n_body_mols": p.get("n_body_mols"),
            "db_rows_expected": [],   # index says these papers have no matching record
            "paper_excerpt": excerpt(text) if text else "",
            "si_excerpt": si[:12000] if si else "",
        }
        for k, v in list(brief.items()):
            if isinstance(v, str) and "\\u" in v:
                brief[k] = re.sub(r"<[^>]+>", "", v)
        json.dump(brief, open(os.path.join(OUT, safe + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        json.dump({"doi": r["doi"], "db_records": []},
                  open(os.path.join(INP, safe + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        index.append({"article_id": r["article_id"], "safe": safe, "doi": r["doi"],
                      "title": brief["title"], "has_si": brief["has_si"],
                      "chars": len(brief["paper_excerpt"]) + len(brief["si_excerpt"]),
                      "monomers": len(brief["known_monomers_from_figures"])})
    json.dump(index, open(os.path.join(OUT, "_sim_index.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("briefs", len(index), "with_si", sum(1 for i in index if i["has_si"]),
          "median chars", sorted(i["chars"] for i in index)[len(index) // 2] if index else 0)
    for i in index:
        print(" ", i["article_id"], i["chars"], i["monomers"], i["title"][:60])


if __name__ == "__main__":
    main()
