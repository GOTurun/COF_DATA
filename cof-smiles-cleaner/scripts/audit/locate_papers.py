# -*- coding: utf-8 -*-
"""Locate each queued paper before trying the network: the disk already holds
hundreds of PDFs from earlier rounds, and re-downloading one of those is wasted
effort (and often blocked anyway).

Resolution order, cheapest and most reliable first:
  1. a local file named after the DOI,
  2. a local file whose name shares most of the title's words,
  3. Unpaywall (publisher-deposited open access),
  4. OpenAlex (other open locations, e.g. repository copies),
  5. Europe PMC (PMC open-access subset).

Nothing here is a synthesis claim; this only answers "can we read the paper".
"""
import json
import os
import re
import subprocess
import sys
from difflib import SequenceMatcher
import cli_help  # noqa: E402  (--help answers, never jobs)

sys.stdout.reconfigure(encoding="utf-8")

COF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODO = os.path.join(COF, "数据文件", "si_main_papers_todo.json")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "si_main_locate.json")
UA = "cof-audit/1.0 (mailto:zh447@connect.hku.hk)"
EMAIL = "zh447@connect.hku.hk"

PDF_DIRS = ["论文文件/papers", "论文文件", "papers", "工作_1022_1/pdf", "归档_分工B_1022/pdf",
            "归档_分工B_1022_1/pdf"]


def curl(url, timeout=40):
    try:
        r = subprocess.run(["curl", "-sL", "--max-time", str(timeout), "-A", UA, url],
                           capture_output=True)
        return r.stdout
    except Exception:
        return b""


def norm(s):
    return re.sub(r"[^a-z0-9 ]+", " ", str(s or "").lower()).split()


def local_index():
    files = []
    for d in PDF_DIRS:
        p = os.path.join(COF, d)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if f.lower().endswith((".pdf", ".txt")):
                files.append((os.path.join(p, f), f))
    return files


def main():
    cli_help.answer_if_help(__doc__)
    todo = json.load(open(TODO, encoding="utf-8"))["papers"]
    files = local_index()
    out = []
    for p in todo:
        doi = (p.get("doi") or "").lower()
        title = p.get("title") or ""
        rec = {"article_id": p["article_id"], "year": p["year"], "author": p["author"],
               "title": title, "doi": doi or None, "journal": p.get("journal"),
               "local": None, "oa": [], "status": None}
        if doi:
            stem = doi.replace("/", "_")
            for path, f in files:
                if f.lower().startswith(stem) and f.lower().endswith(".pdf"):
                    rec["local"] = {"path": os.path.relpath(path, COF), "how": "doi-named"}
                    break
        if not rec["local"] and title:
            tw = set(norm(title))
            best = (0.0, None)
            for path, f in files:
                fw = set(norm(os.path.splitext(f)[0]))
                if not fw or not tw:
                    continue
                jac = len(tw & fw) / len(tw | fw)
                if jac > best[0]:
                    best = (jac, (path, f))
            if best[0] >= 0.72:
                rec["local"] = {"path": os.path.relpath(best[1][0], COF),
                                "how": "title-similar %.2f" % best[0]}
        if not rec["local"] and doi:
            j = curl("https://api.unpaywall.org/v2/%s?email=%s" % (doi, EMAIL))
            try:
                u = json.loads(j)
            except Exception:
                u = {}
            if u.get("best_oa_location"):
                b = u["best_oa_location"]
                rec["oa"].append({"src": "unpaywall", "pdf": b.get("url_for_pdf"),
                                  "landing": b.get("url"), "host": b.get("host_type"),
                                  "version": b.get("version")})
            elif u.get("oa_locations"):
                for b in u["oa_locations"][:3]:
                    if b.get("url_for_pdf"):
                        rec["oa"].append({"src": "unpaywall", "pdf": b.get("url_for_pdf"),
                                          "landing": b.get("url"), "host": b.get("host_type"),
                                          "version": b.get("version")})
            j = curl("https://api.openalex.org/works/doi:%s" % doi)
            try:
                o = json.loads(j)
            except Exception:
                o = {}
            for loc in (o.get("locations") or [])[:6]:
                if loc.get("pdf_url"):
                    rec["oa"].append({"src": "openalex", "pdf": loc["pdf_url"],
                                      "landing": loc.get("landing_page_url"),
                                      "host": (loc.get("source") or {}).get("display_name"),
                                      "version": loc.get("version")})
            rec["openalex"] = {"is_oa": o.get("open_access", {}).get("is_oa"),
                               "oa_status": o.get("open_access", {}).get("oa_status"),
                               "cited_by": o.get("cited_by_count"),
                               "type": o.get("type")}
        if rec["local"]:
            rec["status"] = "local"
        elif rec["oa"]:
            rec["status"] = "oa_link"
        else:
            rec["status"] = "need_manual"
        out.append(rec)
        print(rec["article_id"], rec["status"], "|", (rec["local"] or {}).get("how", ""),
              "|", (rec["oa"][0]["src"] if rec["oa"] else ""), "|", title[:50])
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print("\n", Counter(r["status"] for r in out), "->", OUT)


if __name__ == "__main__":
    main()
