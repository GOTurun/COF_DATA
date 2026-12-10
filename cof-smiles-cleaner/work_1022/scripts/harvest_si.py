# -*- coding: utf-8 -*-
"""Move SI files downloaded by the browser into the batch, extract their text.

The publisher pages for ACS / Wiley / RSC / MDPI refuse plain curl (403 bot
protection), so the Supporting Information is fetched through the user's own
browser session; Chrome drops the files in the Downloads folder. This script
claims whatever appeared since the last harvest, files it under si/<safe>/,
runs PyMuPDF over it and writes si_text/<safe>.txt for the extractor to read.

Run:  python harvest_si.py --safe 10.1021_jacs.0c04594 --dry
      python harvest_si.py --safe 10.1021_jacs.0c04594
"""
import argparse
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import WORK  # noqa: E402

DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads")
SI_DIR = os.path.join(WORK, "si")
SI_TEXT = os.path.join(WORK, "si_text")
MARK = os.path.join(WORK, ".si_harvest_marker")
PROBE = re.compile(r"(synthesis|general procedure|typical procedure|experimental)", re.I)


def extract_text(path):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open(path)
    try:
        return "\n".join(p.get_text() for p in doc)
    finally:
        doc.close()


DOCX_PARTS = ("word/document.xml", "word/footnotes.xml", "word/endnotes.xml")
W_T = re.compile(r"<w:t[^>]*>(.*?)</w:t>|</w:p>", re.S)
ENT = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'"}


def extract_docx(path):
    """Supporting Information often arrives as .docx, which PyMuPDF cannot open.

    Only the text runs matter here, so the XML is unwrapped by hand instead of
    pulling in a Word library.
    """
    import zipfile
    out = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        parts = [p for p in DOCX_PARTS if p in names]
        parts += sorted(n for n in names
                        if re.match(r"word/(header|footer)\d*\.xml$", n) and n not in parts)
        for part in parts:
            xml = z.read(part).decode("utf-8", "replace")
            buf = []
            for m in W_T.finditer(xml):
                if m.group(0) == "</w:p>":
                    buf.append("\n")
                else:
                    s = m.group(1)
                    for k, v in ENT.items():
                        s = s.replace(k, v)
                    buf.append(re.sub(r"<[^>]+>", "", s))
            chunk = "".join(buf).strip()
            if chunk:
                out.append("----- %s -----\n%s" % (part, chunk))
    return "\n".join(out)


def extract_any(path):
    low = path.lower()
    if low.endswith((".docx", ".doc")):
        return extract_docx(path)
    return extract_text(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--safe", required=True, help="batch folder name, e.g. 10.1021_jacs.0c04594")
    ap.add_argument("--older-than", type=float, default=0,
                    help="ignore files modified more than N seconds ago (default 0 = since last harvest)")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--reprocess", action="store_true",
                    help="re-extract the files already filed under si/<safe>/ instead of scanning Downloads")
    args = ap.parse_args()

    since = os.path.getmtime(MARK) if os.path.exists(MARK) else time.time() - max(args.older_than, 900)
    os.makedirs(SI_DIR, exist_ok=True)
    os.makedirs(SI_TEXT, exist_ok=True)
    target = os.path.join(SI_DIR, args.safe)
    os.makedirs(target, exist_ok=True)

    cands = []
    src = target if args.reprocess else DOWNLOADS
    for name in os.listdir(src):
        p = os.path.join(src, name)
        if args.reprocess and not name.lower().endswith((".pdf", ".docx", ".doc")):
            continue
        if not os.path.isfile(p) or name.endswith((".crdownload", ".tmp", ".partial")):
            continue
        if not args.reprocess and os.path.getmtime(p) < since:
            continue
        if not name.lower().endswith((".pdf", ".docx", ".doc", ".xlsx", ".zip", ".rar")):
            continue
        cands.append((os.path.getmtime(p), p))
    cands.sort()
    if args.reprocess:
        tp0 = os.path.join(SI_TEXT, args.safe + ".txt")
        if os.path.exists(tp0):
            os.remove(tp0)

    got = []
    for _, p in cands:
        name = os.path.basename(p)
        dest = os.path.join(target, name)
        print("claim", name, round(os.path.getsize(p) / 1024), "KB ->", args.safe)
        if args.dry:
            continue
        if os.path.abspath(p) != os.path.abspath(dest):
            shutil.move(p, dest)
        txt = ""
        if name.lower().endswith((".pdf", ".docx", ".doc")):
            try:
                txt = extract_any(dest)
            except Exception as e:
                print("  extraction failed:", e)
        if txt:
            with open(os.path.join(SI_TEXT, args.safe + ".txt"), "a", encoding="utf-8") as fh:
                fh.write("\n===== %s =====\n" % name + txt)
            got.append({"file": name, "chars": len(txt),
                        "has_procedure_words": bool(PROBE.search(txt))})
    if not args.dry:
        json.dump({"safe": args.safe, "at": time.strftime("%F %T"), "files": got},
                  open(os.path.join(target, "harvest.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        open(MARK, "w").close()
    print("harvested:", len(got), got if got else "")
    tp = os.path.join(SI_TEXT, args.safe + ".txt")
    if os.path.exists(tp):
        n = os.path.getsize(tp)
        print("si_text/%s.txt now %d chars | procedure hits: %d" % (
            args.safe, n, len(PROBE.findall(open(tp, encoding="utf-8").read()))))


if __name__ == "__main__":
    main()
