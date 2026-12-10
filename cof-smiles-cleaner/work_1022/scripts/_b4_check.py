# -*- coding: utf-8 -*-
"""Self-check for the 4 B-queue traces written by this agent.

(a) verbatim  : every 24-character chunk of evidence_quote must hit the brief excerpt
                or the local full text (whitespace-insensitive, as audit_quotes does).
(b) position  : a SYNTHESIZED quote must not fall in the brief's title/abstract block
                and, when taken from the local full text, not in the first 12% of the body.
Also mirrors audit_quotes.py exactly, and json.load()s the four files.
"""
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WORK)
sys.stdout.reconfigure(encoding="utf-8")

SAFES = ["10.1002_smll.202003970", "10.1002_adma.73490",
         "10.1039_c2ce26371h", "10.1016_j.apcatb.2023.122691"]

ABSTRACT_PHRASES = re.compile(
    r"(?:herein,? (?:we|the)|in this (?:work|study|paper)|as illustrated in|scheme \d+\.)", re.I)


def squash(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def flat(s):
    return re.sub(r"\s+", " ", s or " ").strip()


def section_of(excerpt, pos):
    cur = "(before first marker)"
    for m in re.finditer(r"=====.*?=====", excerpt):
        if pos >= m.start():
            cur = m.group().strip("= ")
        else:
            break
    return cur


def chunks(q, n=24):
    s = squash(q)
    return [s[i:i + n] for i in range(0, len(s), n)]


fails = []
total = 0
for safe in SAFES:
    tr = json.load(open(os.path.join(WORK, "traces_B", safe, "extract.json"), encoding="utf-8"))
    br = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    excerpt = br.get("paper_excerpt") or ""
    si = br.get("si_excerpt") or ""
    ex_f, si_f = flat(excerpt), flat(si)
    tp = os.path.join(WORK, "text", safe + ".txt")
    tf = flat(open(tp, encoding="utf-8", errors="ignore").read()) if os.path.exists(tp) else ""
    hay = squash(ex_f) + squash(si_f) + squash(tf)
    print("== %s  (%d materials)" % (safe, len(tr["materials"])))
    for mat in tr["materials"]:
        total += 1
        q = flat(mat.get("evidence_quote") or "")
        name = mat.get("material_name_in_paper")
        st = (mat.get("status") or "").upper()
        if not q:
            fails.append((safe, name, "empty evidence_quote"))
            continue
        # (a) verbatim, 24-char chunks
        cs = chunks(q)
        miss = [c for c in cs if c and c not in hay]
        cov = 1 - len(miss) / len(cs)
        whole = (q in ex_f) or (si and q in si_f) or (q in tf)
        # (b) position
        sect, note = None, ""
        pos = ex_f.find(q[:80])
        if pos >= 0:
            sect = section_of(ex_f, pos)
            bad = "abstract" in sect.lower()
            if ABSTRACT_PHRASES.search(q[:120]) and pos < 2600:
                bad = True
                note = "abstract wording near the front of the excerpt"
        else:
            fpos = tf.find(q[:80])
            if fpos >= 0:
                sect = "full text @%d/%d (%.1f%%)" % (fpos, len(tf), 100.0 * fpos / max(len(tf), 1))
                bad = fpos < 1500 or fpos < 0.12 * len(tf)
                note = "front-of-body" if bad else ""
            else:
                p = squash(tf).find(squash(q[:120]))
                pct = 100.0 * p / max(len(squash(tf)), 1)
                sect = "full text squashed @%.1f%%" % pct
                bad = p < 0 or pct < 12
        verdict = "OK"
        if st == "SYNTHESIZED" and (cov < 1.0 or not whole or bad):
            verdict = "FAIL"
            why = []
            if not whole:
                why.append("quote not contiguous in brief/text")
            if cov < 1.0:
                why.append("chunk coverage %.0f%%" % (100 * cov))
            if bad:
                why.append("position bad: " + sect + " " + note)
            fails.append((safe, name, "; ".join(why)))
        elif cov < 1.0:
            verdict = "FAIL"
            fails.append((safe, name, "CITED_ONLY quote not verbatim (%.0f%%)" % (100 * cov)))
        print("   [%-10s] %-42s cov=%3.0f%% contiguous=%-5s sect=%s -> %s"
              % (st, (name or "")[:42], 100 * cov, whole, sect, verdict))

print()
print("materials checked:", total, " failures:", len(fails))
for f in fails:
    print("  FAIL", f)

# NB: audit_quotes.py is deliberately NOT executed here, because it rewrites the shared
# quote_audit.json for the whole traces_B tree; the logic it applies is reproduced above.
