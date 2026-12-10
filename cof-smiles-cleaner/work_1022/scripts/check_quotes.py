# -*- coding: utf-8 -*-
"""How close are the rejected evidence quotes to the paper text?"""
import json, os, re, sys, difflib

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
sys.stdout.reconfigure(encoding="utf-8")

def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())

log = json.load(open(os.path.join(WORK, "patch_log_dry.json"), encoding="utf-8"))
for safe in sorted(os.listdir(os.path.join(WORK, "traces"))):
    tp = os.path.join(WORK, "traces", safe, "judge_output.json")
    xp = os.path.join(WORK, "text", safe + ".txt")
    if not (os.path.exists(tp) and os.path.exists(xp)):
        continue
    hay = squash(open(xp, encoding="utf-8", errors="ignore").read())
    tr = json.load(open(tp, encoding="utf-8"))
    for m in tr.get("materials") or []:
        q = squash(m.get("evidence_quote"))
        if not q or q in hay:
            continue
        # locate the best matching region
        sm = difflib.SequenceMatcher(None, hay, q)
        best = max(sm.get_matching_blocks(), key=lambda b: b.size)
        print("%-26s %-16s len=%4d best_run=%4d (%.0f%% of quote)"
              % (safe, m.get("material_name_in_paper")[:16], len(q), best.size, 100.0 * best.size / max(len(q), 1)))
        print("    quote :", (m.get("evidence_quote") or "")[:170].replace("\n", " "))
        print("    paper :", hay[best.a:best.a + 170])
