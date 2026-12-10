# -*- coding: utf-8 -*-
"""Discover COF materials the DB has NOT collected, from the harvested
OpenAlex literature (cof_abstract_harvest.py output).

Discipline (matches the project's rules):
 - a NEW label must come from an explicit SYNTHESIS claim in the title/abstract
   ("synthesis of X", "X was prepared/fabricated"), not a passing mention;
 - labels already in the DB (normalised) are NOT new rows -> they belong to the
   DOI-fill matching path instead;
 - this only PRODUCES CANDIDATES. Nothing here writes the DB. A candidate becomes
   a row only after its paper's FULL TEXT is fetched (via PolyU entitled session)
   and it passes gate 1 (verbatim product sentence), gate 2 (identity) and an
   independent reader -> then a human approves the write.

Outputs:
  --out    new-label candidates json
  --report human-readable markdown summary
"""
import argparse, json, re, collections, glob, os, sys

NORM = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())

# a COF-ish label: ends with COF/COFs, or COF-prefixed (COF-300, 2D-COF-1), or X-COF
LABEL = r"[A-Za-z0-9][A-Za-z0-9\-\(\)·]{2,28}?\s*-?\s*COFs?\b|COF\s*[-–]?\s*\d[A-Za-z0-9\-]*"
PATTERNS = [
    re.compile(r"(?:synthes(?:is|is|ized)|prepar(?:ation|e|ed)|fabricat\w+|construction of|grown)\s+(?:of\s+)?(?:a\s+|the\s+)?(?:novel\s+)?(%s)" % LABEL, re.I),
    re.compile(r"(%s)\s+(?:was|were)\s+(?:synthesized|prepared|fabricated|obtained|developed|designed|first)", re.I),
    re.compile(r"(?:we|herein|here)?\s+(?:report|develop|design|construct|present)\s+(?:a\s+)?(?:novel\s+)?(?:new\s+)?(%s)" % LABEL, re.I),
    re.compile(r"(?:a|the)\s+novel\s+(?:2D|3D|2d|3d)?\s*(%s)" % LABEL, re.I),
]
JUNK = re.compile(r"^(?:the|a|an|of|and|or|novel|two|new|2d|3d)\b", re.I)


def db_labels():
    return True  # placeholder


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harvest", default="数据文件/_cof_harvest.jsonl")
    ap.add_argument("--db", default="数据文件/cof_data_smiles_dois.json")
    ap.add_argument("--out", default="数据文件/_new_labels.json")
    ap.add_argument("--report", default="数据文件/_new_labels_report.md")
    ap.add_argument("--on-disk-doi-set", default="")  # optional file listing already-cached DOIs
    a = ap.parse_args()

    rows = json.load(open(a.db, encoding="utf-8"))
    have = set()
    for r in rows:
        nm = (r.get("cof_name") or "").split(" (")[0].strip()
        if nm:
            have.add(NORM(nm))
    # also treat DOI-present rows' names
    print("DB labels (normalised):", len(have))

    disk_dois = set()
    for f in glob.glob("工作_si_main/text_body/*__main__mu.txt"):
        m = re.match(r"(.+)__main__mu\.txt", os.path.basename(f))
        if m:
            disk_dois.add(m.group(1).replace("_", "/").replace("/SI", ":").replace(".mu", ""))
    disk_slugs = {os.path.basename(f).replace("__main__mu.txt", "") for f in glob.glob("工作_si_main/text_body/*__main__mu.txt")}
    disk_slugs |= {os.path.basename(f).replace("__main__mu.txt", "")
                   for f in glob.glob("_repo/cof-smiles-cleaner/paper_text/**/*__main__mu.txt", recursive=True)}

    def slug(d): return d.replace("/", "_").replace(":", "")
    def pub(d):
        x = d.lower()
        return "ACS" if x.startswith("10.1021") else "Wiley" if x.startswith("10.1002") else "Springer" if x.startswith("10.1007") else "other"

    # parse harvest, gather new labels -> best paper (abstract with the claim)
    lab = collections.defaultdict(dict)   # norm -> doi -> info
    for line in open(a.harvest, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        doi = rec.get("doi") or ""
        hay = (rec.get("title") or "") + " || " + (rec.get("abstract") or "")
        for pat in PATTERNS:
            for m in pat.finditer(hay):
                name = (m.group(1) or "").strip(" -().·")
                if len(name) < 5 or JUNK.match(name):
                    continue
                # a curated COF name is a single code token (TpPa-1, FAC-COF, COF-300),
                # not an adjective+noun ("chiral COFs", "Crystalline COF", "five COF")
                if re.search(r"\s", name.strip()):
                    continue
                if not re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9\.\(\)]{1,24}-?COFs?|COF[-–]?\d[A-Za-z0-9\-]*)", name.strip(), re.I):
                    continue
                n = NORM(name)
                if len(n) < 5 or n in have:      # already collected -> not a new row
                    continue
                if not re.search(r"cofs?$|cof\d+$", name.lower()):
                    continue
                lab[n][doi] = {"label": name, "doi": doi, "title": (rec.get("title") or "")[:160],
                               "date": rec.get("date")}

    new_rows = []
    for n, dmap in lab.items():
        # prefer a paper we can already fetch (on disk) else an entitled-publisher DOI
        best = None
        for doi, info in dmap.items():
            ondisk = slug(doi) in disk_slugs
            p = pub(doi)
            rank = (0 if ondisk else (1 if p in ("ACS", "Wiley", "Springer") else 2))
            if best is None or rank < best[0]:
                best = (rank, info, ondisk, p)
        rank, info, ondisk, p = best
        new_rows.append({"label": info["label"], "norm": n, "doi": info["doi"],
                         "title": info["title"], "date": info["date"],
                         "on_disk": ondisk, "pub": p, "candidates": len(dmap)})
    new_rows.sort(key=lambda x: (not x["on_disk"], x["pub"] not in ("ACS", "Wiley", "Springer"), x["label"]))
    json.dump({"count": len(new_rows),
               "fetchable_now": sum(1 for x in new_rows if x["on_disk"]),
               "entitled_fetchable": sum(1 for x in new_rows if x["pub"] in ("ACS", "Wiley", "Springer") and not x["on_disk"]),
               "rows": new_rows},
              open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = ["# 数据库未收集的新 COF（来自 harvest 的显式合成宣称）", "",
         "仅候选：新标签需抓全文过 gate1(逐字产物句)+gate2+独立读者后才写入。已在库的标签不在此列(走 DOI 填充)。", "",
         "- 新标签数：%d" % len(new_rows),
         "- 其中正文已在盘（可直接 gate1）：%d" % sum(1 for x in new_rows if x["on_disk"]),
         "- 其中 ACS/Wiley/Springer 可 PolyU 代理抓：%d" % sum(1 for x in new_rows if x["pub"] in ("ACS","Wiley","Springer") and not x["on_disk"]),
         "- 其余需人工下载：%d" % sum(1 for x in new_rows if not x["on_disk"] and x["pub"] not in ("ACS","Wiley","Springer")),
         "", "材料名 | DOI | 在盘 | 出版商 | 标题", "|---|---|---|---|---|"]
    for x in new_rows[:300]:
        L.append("| %s | %s | %s | %s | %s |" % (x["label"], x["doi"], x["on_disk"], x["pub"], x["title"][:60]))
    open(a.report, "w", encoding="utf-8").write("\n".join(L))
    print("verdict_new_labels: %d new; on-disk %d; entitled-fetchable %d" % (
        len(new_rows), sum(1 for x in new_rows if x["on_disk"]),
        sum(1 for x in new_rows if x["pub"] in ("ACS","Wiley","Springer") and not x["on_disk"])))
    print("wrote", a.out, "and", a.report)


if __name__ == "__main__":
    sys.exit(main())
