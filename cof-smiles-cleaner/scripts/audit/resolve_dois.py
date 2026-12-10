# -*- coding: utf-8 -*-
"""Resolve the 296 papers listed in the SI-main index to DOIs through Crossref.

The supporting information names its papers "2012 - Author et al. - a-hyphenated-
title.pdf" but carries no DOI, and the PDFs themselves are not in the folder - only
their filenames. Crossref is the one hop that turns a title into something our
database can compare against, and it confirms the year and author that the filename
already claims.

Run:  python resolve_dois.py [--limit N]
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(WORK, "si_main_dois.json")
UA = "cof-audit/1.0 (mailto:zh447@connect.hku.hk)"
NL = chr(10)


def get(url):
    r = subprocess.run(["curl", "-sS", "-L", "--max-time", "40", "-A", UA,
                        "-w", NL + "%{http_code}", url], capture_output=True)
    body, _, code = r.stdout.rpartition(NL.encode())
    try:
        return int(code.strip()), body
    except ValueError:
        return 0, body


def norm(s):
    return re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\s+", " ", (s or "").lower())).strip()


def words(s):
    return set(norm(s).split())


# A title-only Crossref hit often lands on a research-landing/news item that
# reuses the paper title but is not the paper.
NEWSY = re.compile(r"synfacts|news and views|weekly toc|newsletter|news on the|exclusives|chemistry world", re.I)


def search(title, year):
    q = urllib.parse.quote(title)
    st, body = get("https://api.crossref.org/works?query.bibliographic=%s"
                    "&rows=8&select=DOI,title,author,issued,container-title&filter=type:journal-article" % q)
    if st != 200:
        return None, "http %d" % st
    items = json.loads(body).get("message", {}).get("items", [])
    best, best_score = None, 0.0
    tw = words(title)
    for it in items:
        ct = (it.get("title") or [""])[0]
        cw = words(ct)
        if not cw:
            continue
        jaccard = len(tw & cw) / len(tw | cw)
        y = ((it.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        if y and year and str(y) not in (str(year), str(int(year) + 1) if year.isdigit() else None):
            jaccard -= 0.45
        if NEWSY.search((it.get("container-title") or [""])[0]):
            continue
        if jaccard > best_score:
            best_score, best = jaccard, {"doi": it["DOI"], "crossref_title": ct,
                                         "crossref_year": y,
                                         "journal": (it.get("container-title") or [""])[0]}
    return (best, best_score) if best_score >= 0.55 else (None, best_score)


def main():
    idx = json.load(open(os.path.join(WORK, "si_main_index.json"), encoding="utf-8"))
    limit = None
    for a in sys.argv[1:]:
        if a.startswith("--limit"):
            limit = int(a.split("=")[-1]) if "=" in a else int(sys.argv[sys.argv.index(a) + 1])
    redo = "--redo-suspect" in sys.argv
    done = {}
    if os.path.exists(OUT):
        done = json.load(open(OUT, encoding="utf-8"))
        if redo:
            bad = [k for k, v in done.items()
                   if not v.get("match")
                   or NEWSY.search(v["match"].get("journal") or "")
                   or (v.get("year") and v["match"].get("crossref_year")
                       and str(v["match"]["crossref_year"]) not in
                       (str(v["year"]), str(int(v["year"]) + 1)))]
            for k in bad:
                done.pop(k)
            print("dropping %d suspect entries for re-resolution" % len(bad))
    todo = [p for p in idx["papers"] if p["article_id"] not in done]
    if limit:
        todo = todo[:limit]
    print("%d to resolve, %d cached" % (len(todo), len(done)))
    for k, p in enumerate(todo, 1):
        title = (p.get("title_slug") or "").replace("  ", " ").strip()
        best, score = search(title, p.get("year")) if title else (None, 0)
        done[p["article_id"]] = {"article_id": p["article_id"], "year": p.get("year"),
                                 "author": p.get("author"), "title_slug": title,
                                 "score": round(score, 3), "match": best,
                                 "paper_file": p.get("paper_file"),
                                 "db_idx": p.get("db_idx"), "match_kind": p.get("match")}
        if k % 20 == 0:
            json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("   %d/%d resolved=%d" % (k, len(todo),
                  sum(1 for v in done.values() if v.get("match"))))
        time.sleep(0.25)
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = sum(1 for v in done.values() if v.get("match"))
    print("resolved %d / %d -> %s" % (ok, len(done), OUT))


if __name__ == "__main__":
    # no argparse here, so `--help` was parsed as "no flags" and the script did
    # its real work - re-scanning, re-cutting, re-writing a queue - instead of
    # answering the question. Print the docstring and stop.
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.rstrip())
        sys.exit(0)
    main()
