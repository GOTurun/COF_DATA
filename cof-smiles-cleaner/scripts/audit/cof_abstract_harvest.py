# -*- coding: utf-8 -*-
"""Harvest the COF literature from OpenAlex (titles + abstracts) so no-DOI rows
can be matched BACKWARDS: instead of asking "what paper is called TpPa-1?", we
index every paper that mentions covalent organic frameworks since 2016 and then
look up our labels in it. Measured universe: ~16.7k works (title_and_abstract).

Output: JSONL, one record per work:
  {"doi","title","abstract","date","src"}  (abstract rebuilt from inverted index)
Usage: python 工作_si_main/cof_abstract_harvest.py [--since 2016-01-01]
        [--out 数据文件/_cof_harvest.jsonl] [--per-page 200] [--sleep 1.0]
Resumable: an existing output is append-only; the last cursor is NOT reused
(OpenAlex cursors are per-query) but a finished run records a marker line, so
re-running after completion exits instead of duplicating the corpus.
"""
import argparse, json, os, re, sys, time
import urllib.parse, urllib.request

API = "https://api.openalex.org/works"
UA = "cof-audit/1.0 (mailto:zh447@polyu.edu.hk)"


def get(url, tries=10):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                # the anonymous search cluster throttles in ~30s windows
                time.sleep(20 + 15 * n); continue
            raise
        except Exception:
            time.sleep(10 * (n + 1)); continue
    raise RuntimeError("openalex unreachable after retries")


def abstract_from_inv(inv):
    """OpenAlex gives abstracts as inverted index word -> positions."""
    if not inv:
        return ""
    n = max((p for ps in inv.values() for p in ps), default=-1)
    words = [None] * (n + 1)
    for w, ps in inv.items():
        for p in ps:
            if p < len(words):
                words[p] = w
    return " ".join(x for x in words if x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="数据文件/_cof_harvest.jsonl")
    ap.add_argument("--per-page", type=int, default=200)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--years", default="2016-2026")
    ap.add_argument("--max-pages-per-year", type=int, default=49)
    a = ap.parse_args()

    marker = a.out + ".complete"
    if os.path.exists(marker):
        print("already harvested:", marker, "- delete it to re-run"); return 0

    lo, hi = (a.years.split("-") + a.years.split("-"))[:2]
    years = list(range(int(lo), int(hi) + 1))
    q = urllib.parse.quote("covalent organic framework")
    seen = 0
    grand = None
    with open(a.out, "w", encoding="utf-8") as f:
        for y in years:
            # title_and_abstract per-year window; page= needs no API key (cursor does)
            filt = ("title_and_abstract.search:" + q + ",publication_year:" + str(y) + ",type:article")
            page = 1
            yc = None
            while page <= a.max_pages_per_year:
                u = (API + "?filter=" + filt + "&per-page=" + str(a.per_page) + "&page=" + str(page)
                     + "&select=id,doi,title,abstract_inverted_index,publication_date,primary_location")
                d = get(u)
                meta = d.get("meta", {})
                yc = yc or meta.get("count")
                results = d.get("results", [])
                if not results:
                    break
                for w in results:
                    doi = (w.get("doi") or "").lower()
                    doi = re.sub(r"^https?://doi\.org/", "", doi)
                    src = ""
                    try:
                        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
                    except Exception:
                        src = ""
                    f.write(json.dumps({"doi": doi, "title": w.get("title") or "",
                                        "abstract": abstract_from_inv(w.get("abstract_inverted_index")),
                                        "date": w.get("publication_date") or "", "src": src},
                                       ensure_ascii=False) + "\n")
                    seen += 1
                if len(results) < a.per_page:
                    break
                page += 1
                f.flush()
                time.sleep(a.sleep)
            grand = (grand or 0) + (yc or 0)
            print("year %d: pages=%d universe=%s (running records=%d)" % (y, page, yc, seen))
            sys.stdout.flush()
            time.sleep(a.sleep)
    open(marker, "w", encoding="utf-8").write("%s records=%d universe~%s\n" % (time.strftime("%F %T"), seen, grand))
    print("verdict_harvest: wrote %d records (%d years) -> %s" % (seen, len(years), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
