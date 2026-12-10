# -*- coding: utf-8 -*-
"""Audit every SYNTHESIZED verdict in traces_B against the brief's own sections.

Only used on traces_B so far; --traces traces_SI covers the SI round.

A quote lifted from the title/abstract block is not synthesis evidence, however
verbatim it is. This flags exactly that, so an extraction agent that accepted an
abstract sentence ('Herein, we present the synthesis of ...') is caught before
anything reaches the database.

Run:  python audit_quotes.py            # prints offenders, writes quote_audit.json
"""
import argparse
import json
import os
import re
import sys

WORK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WORK)
from apply_traces import squash  # noqa: E402
sys.stdout.reconfigure(encoding="utf-8")

ABSTRACT_PHRASES = re.compile(
    r"(?:herein,? (?:we|the)|in this (?:work|study|paper)|as illustrated in|"
    r"scheme \d+\.)", re.I)


def locate(needle, hay):
    """Where the quote sits, ignoring the whitespace/soft-hyphen noise that PDF
    extraction leaves behind. Returns (-1, 0) when the quote is not in `hay`."""
    hs, ns = squash(hay), squash(needle)
    p = hs.find(ns[:60])
    if p < 0 or not hs:
        return -1, 0
    return int(p / len(hs) * 100), p


def section_of(excerpt, pos):
    """Which ===== block ===== a character offset falls in."""
    marks = [(m.start(), m.group()) for m in re.finditer(r"=====.*?=====", excerpt)]
    cur = "(before first marker)"
    for start, label in marks:
        if pos >= start:
            cur = label.strip("= ")
        else:
            break
    return cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--traces", default="traces_B")
    ap.add_argument("--out", default="quote_audit.json")
    args = ap.parse_args()
    tr_b = os.path.join(WORK, args.traces)
    offenders, checked = [], 0
    for safe in sorted(os.listdir(tr_b)):
        f = os.path.join(tr_b, safe, "extract.json")
        bf = os.path.join(WORK, "briefs", safe + ".json")
        if not os.path.exists(f):
            continue
        tr = json.load(open(f, encoding="utf-8"))
        excerpt = ""
        if os.path.exists(bf):
            # A quote may legitimately come from either window; the abstract is
            # only ever in the article body, so the block label still decides.
            b = json.load(open(bf, encoding="utf-8"))
            excerpt = ((b.get("paper_excerpt") or "") + "\n"
                       + (b.get("si_excerpt") or ""))
        for mat in tr.get("materials") or []:
            if (mat.get("status") or "").upper() != "SYNTHESIZED":
                continue
            checked += 1
            q = re.sub(r"\s+", " ", mat.get("evidence_quote") or "").strip()
            if not q:
                offenders.append({"safe": safe, "material": mat.get("material_name_in_paper"),
                                 "why": "no evidence_quote"})
                continue
            flat = re.sub(r"\s+", " ", excerpt)
            pos = flat.find(q[:80])
            if pos >= 0:
                sect = section_of(flat, pos)
                bad = "abstract" in sect.lower()
            else:
                # agents may quote the full text when the brief truncated the
                # paragraph - fall back to it, but the front of the document
                # (title/abstract) is still not evidence
                full = os.path.join(WORK, "text", safe + ".txt")
                tf = re.sub(r"\s+", " ", open(full, encoding="utf-8").read()) if os.path.exists(full) else ""
                fpos = tf.find(q[:80])
                if fpos < 0:
                    # PDF text differs by soft hyphens and broken ligatures, so an
                    # exact substring can miss a quote that really is in the paper
                    pct, p = locate(q[:120], tf)
                    fpos = p
                    sect = "(full text ~%d%%, squashed match)" % pct if pct >= 0 else "(not found anywhere)"
                    bad = pct < 0 or pct < 12
                else:
                    sect = "(full text @%d / %d)" % (fpos, len(tf))
                    bad = fpos < 1500 or (len(tf) and fpos < 0.12 * len(tf))
                if bad:
                    # This round's quotes mostly live in the SI, whose procedures
                    # start near the top of the file - the article's front-matter
                    # rule would reject them for the wrong reason.
                    sip = os.path.join(WORK, "si_text", safe + ".txt")
                    sf = re.sub(r"\s+", " ", open(sip, encoding="utf-8").read()) if os.path.exists(sip) else ""
                    spos = sf.find(q[:80])
                    if spos >= 0:
                        sect, bad = "(si_text @%d / %d)" % (spos, len(sf)), False
                    else:
                        pct, p = locate(q[:120], sf)
                        if pct >= 0:
                            sect, bad = "(si_text ~%d%%, squashed match)" % pct, False
            if pos >= 0 and ABSTRACT_PHRASES.search(q[:120]) and pos < 2600:
                bad = True
            if bad:
                offenders.append({"safe": safe, "doi": tr.get("doi"),
                                  "material": mat.get("material_name_in_paper"),
                                  "section": sect, "pos": pos,
                                  "quote": q[:160],
                                  "why_zh": "证据句不在实验段（或在 brief 节选里找不到），"
                                            "按规则应降为 CITED_ONLY"})
    out = {"checked_synthesized": checked, "offenders": offenders}
    json.dump(out, open(os.path.join(WORK, args.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("SYNTHESIZED checked:", checked, " offenders:", len(offenders))
    for o in offenders:
        print(" -", o["safe"], "|", o["material"], "|", o.get("section"), "|", o.get("why_zh") or o.get("why"))
        print("     ", o.get("quote", "")[:120].replace("\n", " "))


if __name__ == "__main__":
    main()
