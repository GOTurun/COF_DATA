# -*- coding: utf-8 -*-
"""Attribute browser downloads that Chrome saved without a usable filename.

The in-app browser's blob downloads sometimes land as <uuid>.tmp, so the file
cannot be tied to a paper by its name. The SI's own first page carries the
article title (and often the DOI), so this matches the text against jobs.json
and files the PDF under si/<safe>/ before handing it to harvest_si.

Run:  python claim_si.py            # claim every recent tmp/pdf in Downloads
      python claim_si.py --dry
"""
import argparse
import glob
import json
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import WORK  # noqa: E402

DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads")
SI_DIR = os.path.join(WORK, "si")
STOP = set("a an the of and for in on as by with from to via a".split())


def words(s):
    s = s.lower().replace("_", " ")
    s = s.translate(str.maketrans("", "", string.punctuation))
    return {w for w in s.split() if w not in STOP and len(w) > 2}


def head_text(path, n=2):
    """First pages of an SI, whatever the browser saved it as.

    Chrome often drops blob downloads without an extension, so the type is read
    back from the magic bytes and a matching extension is supplied.
    """
    sys.path.insert(0, WORK)
    from harvest_si import extract_any
    with open(path, "rb") as fh:
        magic = fh.read(4)
    ext = ".docx" if magic[:2] == b"PK" else ".pdf"
    probe = os.path.join(tempfile.gettempdir(), "clfz" + ext)
    shutil.copyfile(path, probe)
    try:
        txt = extract_any(probe)
    finally:
        os.remove(probe)
    pages = txt.split("\n")
    return "\n".join(pages[:160])


def overlap(a, b):
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / max(1.0, min(len(wa), len(wb)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--min-size", type=int, default=120000)
    args = ap.parse_args()

    jobs = {j["safe"]: j for j in json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))
            if j.get("safe")}
    queue = json.load(open(os.path.join(WORK, "si_queue.json"), encoding="utf-8"))
    wanted = {q["safe"] for q in queue}
    for p in glob.glob(os.path.join(SI_DIR, "*", "harvest.json")):
        wanted.discard(os.path.basename(os.path.dirname(p)))

    # Chrome discards the name given to a blob download, so the byte count the
    # page reported for each file is kept as a second, independent label.
    smap_path = os.path.join(WORK, "si_size_map.json")
    sizemap = {int(k): v for k, v in (json.load(open(smap_path, encoding="utf-8"))
               if os.path.exists(smap_path) else {}).items()}

    cands = []
    for p in glob.glob(os.path.join(DOWNLOADS, "*.tmp")) + glob.glob(os.path.join(DOWNLOADS, "*.pdf")):
        if os.path.getsize(p) < args.min_size:
            continue
        cands.append(p)
    cands.sort(key=os.path.getmtime)
    print("candidates:", len(cands))

    for p in cands:
        try:
            txt = head_text(p)
        except Exception as e:
            print("  unopenable", os.path.basename(p), str(e)[:60])
            continue
        size = os.path.getsize(p)
        dois = {d for d in re.findall(r"10\.\d{4,}/[\w.:>-]+", txt) if len(d) > 13}
        forced = None
        if size in sizemap:
            forced = sizemap[size].get("safe")
            print("  size map says", os.path.basename(p)[:16], "->", forced)
        scored = []
        for safe, j in jobs.items():
            if safe not in wanted:
                continue
            doi = (j.get("doi") or "").lower()
            exact = doi and doi.replace("/", "_") in {d.replace("/", "_") for d in dois}
            title = (j.get("zipfile") or "").rsplit(".pdf", 1)[0]
            scored.append((2.0 if exact else overlap(title, txt[:1200]), safe, title))
        scored.sort(reverse=True)
        best, safe, title = scored[0] if scored else (0.0, None, None)
        runner = scored[1][0] if len(scored) > 1 else 0.0
        if forced and best < 0.6:
            safe, best, title = forced, 1.5, jobs[forced]["zipfile"]
            print("   no title match; trusting size map for", safe)
        elif forced and forced != safe:
            print("   size map (%s) and title match (%s) disagree - left alone" % (forced, safe))
            continue
        print("%s %.1fMB -> %s %.2f (next %.2f)" % (
            os.path.basename(p)[:16], size / 1e6, safe, best, runner))
        if best < 0.6 or abs(best - runner) < 0.05:
            print("   AMBIGUOUS - left in Downloads")
            continue
        if args.dry:
            continue
        target = os.path.join(SI_DIR, safe)
        os.makedirs(target, exist_ok=True)
        name = os.path.basename(p)
        if name.endswith(".tmp"):
            real = sizemap.get(size, {}).get("file")
            if not real:
                m = re.search(r"([A-Za-z0-9]+_si_\d+|[A-Za-z0-9]+MOESM\d_ESM|[a-z]+\d{6,9}-sup-\d{4}-\w+|[A-Za-z0-9]+_sm_miscellaneous_information)"
                              r"\.(pdf|docx|xlsx|zip)", txt + name)
                real = m.group(0) if m else "SI.pdf"
            name = safe.replace("/", "__") + "__" + re.sub(r"[^A-Za-z0-9._-]", "_", real)
        dest = os.path.join(target, name)
        shutil.move(p, dest)
        subprocess.call([sys.executable, os.path.join(WORK, "harvest_si.py"),
                         "--safe", safe, "--reprocess"])


if __name__ == "__main__":
    main()
