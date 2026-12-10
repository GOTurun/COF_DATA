# -*- coding: utf-8 -*-
"""Verify every PDF in the batch really is the article its filename DOI claims.

check_pdf_identity.py only compares the DOI printed in the PDF header with the
filename. A header without a DOI, or a copy-paste template, passes silently.
This script asks Crossref what the filename DOI actually is, then checks how much
of that registered title appears in the first page of the PDF we hold. Low
containment means the file and the filename DOI are different articles.

Run:  python verify_titles.py          (writes title_verify.json)
"""
import json
import os
import re
import subprocess
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import WORK, squash  # noqa: E402

JOBS = os.path.join(WORK, "jobs.json")
TEXTS = os.path.join(WORK, "text")
CACHE = os.path.join(WORK, "crossref_titles.json")
STOP = set("""a an the of and or for in on with to from by via as is are novel
new study under high low using based first its their this that""".split())


def words(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = s.encode("ascii", "ignore").decode()
    return [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-']+", s.lower())
            if len(w) > 2 and w not in STOP]


def fetch(doi):
    url = "https://api.crossref.org/works/" + doi
    out = subprocess.run(["curl", "-s", "--max-time", "25", "--retry", "2",
                          "-H", "User-Agent: cof-audit/1.0 (mailto:zh447@connect.hku.hk)",
                          url], capture_output=True, text=True, encoding="utf-8")
    try:
        m = json.loads(out.stdout)["message"]
        return {"title": (m.get("title") or [""])[0],
                "journal": (m.get("container-title") or [""])[0],
                "year": ((m.get("published", {}).get("date-parts") or [[None]])[0][0]),
                "status": "ok"}
    except Exception:
        return {"title": "", "status": "miss"}


def main():
    jobs = json.load(open(JOBS, encoding="utf-8"))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    flagged, checked, no_pdf = [], 0, 0
    for j in sorted(jobs, key=lambda x: x.get("safe") or ""):
        safe, doi = j.get("safe"), (j.get("doi") or "").lower()
        if not safe or not doi:
            continue
        tp = os.path.join(TEXTS, safe + ".txt")
        if not os.path.exists(tp):
            no_pdf += 1
            continue
        if doi in cache:
            meta = cache[doi]
        else:
            meta = fetch(doi)
            cache[doi] = meta
            time.sleep(0.25)
        head = squash(open(tp, encoding="utf-8", errors="ignore").read()[:2600])
        tw = set(words(meta.get("title")))
        hit = sum(1 for w in tw if w in head) if tw else 0
        frac = round(hit / len(tw), 2) if tw else None
        checked += 1
        row = {"safe": safe, "doi": doi, "crossref_title": meta.get("title", "")[:160],
               "journal": meta.get("journal", "")[:60], "title_in_pdf_head": frac,
               "lookup": meta.get("status")}
        if meta.get("status") != "ok":
            row["why_zh"] = "Crossref 查不到这个 DOI（未注册或写错），文件名 DOI 不可信"
        elif frac is not None and frac < 0.6:
            row["why_zh"] = ("注册标题只有 %d%% 出现在 PDF 首页，这个 PDF 不是文件名 DOI 对应的文章"
                             % int(round(100 * frac)))
        else:
            continue
        flagged.append(row)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out = {"checked": checked, "no_pdf_text": no_pdf, "flagged": flagged}
    json.dump(out, open(os.path.join(WORK, "title_verify.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("checked:", checked, " no pdf text:", no_pdf, " flagged:", len(flagged))
    for f in flagged:
        print(" -", f["safe"], "|", f.get("why_zh"), "|", f["crossref_title"][:70])


if __name__ == "__main__":
    main()
