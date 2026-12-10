# -*- coding: utf-8 -*-
"""Re-check flagged (and DOI-less) PDFs against their registered title over the
WHOLE document.

verify_titles.py only looks at the first 2600 characters, which is wrong for a
Supporting Information file whose cover block belongs to another article, and for
an RSC 'Accepted Manuscript' whose first page is boilerplate. This pass searches
every registered-title token in the full text and reports how many are present.

Run:  python recheck_identity.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import WORK  # noqa: E402
from verify_titles import words  # noqa: E402

TEXTS = os.path.join(WORK, "text")


def main():
    cr = json.load(open(os.path.join(WORK, "crossref_titles.json"), encoding="utf-8"))
    flagged = {f["safe"]: f for f in
               json.load(open(os.path.join(WORK, "title_verify.json"), encoding="utf-8"))["flagged"]}
    jobs = json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
    by_safe = {j["safe"]: j for j in jobs if j.get("safe")}

    # 1) the flagged ones, re-scored over the full document
    for safe, f in sorted(flagged.items()):
        doi = (f.get("doi") or "").lower()
        meta = cr.get(doi) or {}
        tp = os.path.join(TEXTS, safe + ".txt")
        if not os.path.exists(tp) or not meta.get("title"):
            print("%-34s no registered title to compare (%s)" % (safe, doi))
            continue
        flat = " " + " ".join(words(open(tp, encoding="utf-8", errors="ignore").read())) + " "
        tw = set(words(meta["title"]))
        hit = sum(1 for w in tw if " " + w + " " in flat)
        print("%-34s full-text title match %2d/%2d = %3d%% | %s" % (
            safe, hit, len(tw), round(100 * hit / len(tw)), meta["title"][:60]))

    # 2) PDFs whose filename never carried a resolvable DOI
    print("\nno DOI in jobs.json:")
    for safe in sorted(by_safe):
        if (by_safe[safe].get("doi") or "").strip():
            continue
        zp = by_safe[safe].get("zipfile") or ""
        tp = os.path.join(TEXTS, safe + ".txt")
        head = ""
        if os.path.exists(tp):
            head = " ".join(open(tp, encoding="utf-8", errors="ignore").read()[:260].split())
        print("  -", safe, "| zip:", zp[:60], "| pdf head:", head[:90])


if __name__ == "__main__":
    main()
