# -*- coding: utf-8 -*-
"""Check that each PDF really is the paper its filename claims.

The zip arrived with filenames like '10.1007_s40843-025-3950-x.pdf'; at least one
of them contains a different article (its own header prints 10.1007/s40843-026-4165-1).
Attributing a material to the wrong DOI is exactly what this pipeline is meant to
avoid, so every text file is checked for (a) an in-text DOI that disagrees with the
filename and (b) a title that does not resemble the expected one.

Run: python check_pdf_identity.py      # writes pdf_identity.json, prints offenders
"""
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")

DOI_RE = re.compile(r"10\.\d{4,5}/[A-Za-z0-9._;()/\-]+")
STOP = set("the a an of for and on in with by to from as via its their using".split())


def tokens(s):
    return {w for w in re.findall(r"[a-z]+", str(s).lower()) if w not in STOP and len(w) > 3}


def norm_doi(d):
    d = (d or "").strip("./").lower().rstrip(";,)")
    # Wiley publishes one article in two language editions with sibling DOIs
    return d.replace("/ange.", "/anie.")


PLACEHOLDER = re.compile(r"x0x+0*x+|please|xxxxxxx", re.I)


def main():
    jobs = {j["safe"]: j for j in json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
            if j.get("safe")}
    offenders, checked = [], 0
    for safe, j in sorted(jobs.items()):
        p = os.path.join(WORK, "text", safe + ".txt")
        if not os.path.exists(p):
            continue
        checked += 1
        txt = open(p, encoding="utf-8", errors="ignore").read()
        head = txt[:4000]
        file_doi = norm_doi(j.get("doi"))
        found = [norm_doi(d) for d in DOI_RE.findall(head)]
        found = [d for d in found if d != file_doi and not PLACEHOLDER.search(d)]
        # the paper title lives in the pdf filename, jobs.json has no title field
        want = tokens((j.get("zipfile") or j.get("title") or "").split(".pdf")[0])
        got = tokens(head[:1500])
        overlap = len(want & got) / max(1, len(want))
        row = {"safe": safe, "file_doi": file_doi, "other_doi_in_header": sorted(set(found))[:4],
               "title_overlap": round(overlap, 2), "expected_title": j.get("zipfile")}
        if found and overlap < 0.35:
            row["why_zh"] = "PDF 正文里的 DOI 与文件名不符，标题也对不上：文件名 DOI 不可信，" \
                            "该篇不得写入数据库"
            offenders.append(row)
        elif found:
            row["note"] = "正文出现别的 DOI（可能是引用/同期刊文章），标题吻合，暂判正常"
            offenders.append(row)
    out = {"checked": checked, "flagged": offenders}
    json.dump(out, open(os.path.join(WORK, "pdf_identity.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    hard = [o for o in offenders if "why_zh" in o]
    print("checked:", checked, "| header-DOI mismatch with bad title:", len(hard),
          "| soft notes:", len(offenders) - len(hard))
    for o in hard:
        print(" -", o["safe"], "| header DOIs:", o["other_doi_in_header"],
              "| title overlap", o["title_overlap"])
    for o in offenders:
        if "why_zh" not in o:
            print("   (soft)", o["safe"], o["other_doi_in_header"][:2], o["title_overlap"])


if __name__ == "__main__":
    main()
