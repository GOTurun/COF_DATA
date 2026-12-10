# -*- coding: utf-8 -*-
"""Locate anchor substrings across sources; print context + which source.
Usage: python _si_probe.py <safe> <window_chars> "<needle1>" "<needle2>" ...
"""
import json, os, re, sys
WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")

def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()

safe = sys.argv[1]
W = int(sys.argv[2])
needles = sys.argv[3:]
b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
src = {"si_excerpt": norm(b.get("si_excerpt")), "paper_excerpt": norm(b.get("paper_excerpt"))}
for key, p in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
               ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
    src[key] = norm(open(p, encoding="utf-8", errors="ignore").read()) if os.path.exists(p) else ""
order = ["si_excerpt", "paper_excerpt", "si_text", "main_text"]
for n in needles:
    print("\n########## NEEDLE: %r" % n)
    for key in order:
        t = src[key]
        i = t.find(n)
        hits = t.count(n)
        print("  [%-13s] count=%d" % (key, hits), end="")
        if i >= 0:
            lo = max(0, i - 30); hi = min(len(t), i + len(n) + W)
            print("  ctx=...%s..." % t[lo:hi])
        else:
            print("  (absent)")
