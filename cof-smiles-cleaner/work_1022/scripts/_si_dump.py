# -*- coding: utf-8 -*-
"""Dump normalized sources for one safe into scratch/ for anchor hunting."""
import json, os, re, sys
WORK = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")

def norm(s):
    return re.sub(r"\s+", " ", s or " ").strip()

safe = sys.argv[1]
b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
os.makedirs(os.path.join(WORK, "scratch"), exist_ok=True)
paths = {
    "paper_excerpt": norm(b.get("paper_excerpt")),
    "si_excerpt": norm(b.get("si_excerpt")),
}
for key, p in (("si_text", os.path.join(WORK, "si_text", safe + ".txt")),
               ("main_text", os.path.join(WORK, "text", safe + ".txt"))):
    paths[key] = norm(open(p, encoding="utf-8", errors="ignore").read()) if os.path.exists(p) else ""
for key, txt in paths.items():
    out = os.path.join(WORK, "scratch", "%s__%s.txt" % (safe, key))
    open(out, "w", encoding="utf-8").write(txt)
    print("%-14s %6d chars -> %s" % (key, len(txt), out))
