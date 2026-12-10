# -*- coding: utf-8 -*-
"""Resolve a DOI for the PDFs whose filename carried none, by asking Crossref for
the title printed on the first page and keeping only a candidate whose registered
title is actually contained in that PDF.

Writes nodoi_resolved.json. Nothing is written to the database from here - a
resolved DOI still has to go through the normal synthesis-evidence pipeline.

Run:  python resolve_nodoi.py
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import WORK  # noqa: E402
from verify_titles import words  # noqa: E402

TEXTS = os.path.join(WORK, "text")
UA = "cof-audit/1.0 (mailto:zh447@connect.hku.hk)"


def search(title):
    q = urllib.parse.quote(title)
    url = ("https://api.crossref.org/works?query.bibliographic=" + q +
           "&rows=5&select=DOI,title,container-title,published")
    r = subprocess.run(["curl", "-s", "--max-time", "30", "--retry", "2",
                        "-H", "User-Agent: " + UA, url],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    try:
        return json.loads(r.stdout)["message"]["items"]
    except Exception:
        return []


def pdf_title(safe):
    """First non-boilerplate line run of the PDF text: that is the title."""
    tp = os.path.join(TEXTS, safe + ".txt")
    if not os.path.exists(tp):
        return ""
    lines = [re.sub(r"\s+", " ", l).strip() for l in open(tp, encoding="utf-8").read().split("\n")[:30]]
    skip = re.compile(r"^(supporting information|s\d+|\d+|doi:|this is an accepted|article type:|"
                      r"please add|received|accepted|published|online on)", re.I)
    keep = []
    for l in lines:
        if not l or skip.match(l) or len(l) < 12:
            continue
        if re.search(r"\d{4}", l) and len(l) > 120:
            continue
        keep.append(l)
        if sum(len(x) for x in keep) > 230:
            break
    return " ".join(keep)[:240]


def main():
    jobs = json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
    out = []
    for j in sorted(jobs, key=lambda x: x.get("safe") or ""):
        safe = j.get("safe")
        if not safe or (j.get("doi") or "").strip():
            continue
        t = pdf_title(safe)
        flat = " " + " ".join(words(open(os.path.join(TEXTS, safe + ".txt"),
                                         encoding="utf-8", errors="ignore").read())) + " "
        cands = []
        for it in search(t or (j.get("zipfile") or "")):
            ct = (it.get("title") or [""])[0]
            tw = set(words(ct))
            if not tw:
                continue
            hit = sum(1 for w in tw if " " + w + " " in flat)
            frac = hit / len(tw)
            cands.append({"doi": it.get("DOI"), "title": ct[:150],
                          "journal": (it.get("container-title") or [""])[0][:50],
                          "year": ((it.get("published", {}).get("date-parts") or [[None]])[0][0]),
                          "in_pdf": round(frac, 2)})
        cands.sort(key=lambda c: -c["in_pdf"])
        best = cands[0] if cands and cands[0]["in_pdf"] >= 0.75 else None
        out.append({"safe": safe, "zipfile": (j.get("zipfile") or "")[:120],
                    "pdf_title": t[:150], "resolved": best,
                    "candidates": cands[:3]})
        print("%-12s %s | %s" % (safe, (best or {}).get("doi") or "UNRESOLVED",
                                 ((best or {}).get("title") or t)[:78]))
        time.sleep(0.3)
    json.dump(out, open(os.path.join(WORK, "nodoi_resolved.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    ok = sum(1 for o in out if o["resolved"])
    print("resolved:", ok, "/", len(out))


if __name__ == "__main__":
    main()
