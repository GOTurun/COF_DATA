# -*- coding: utf-8 -*-
"""Build extraction briefs for the 116 queue-B papers of the 1022_1 batch.

Queue B = the DOI is not on any database record and none of the materials the
paper makes are in the database under that name. The agent therefore only has
to report what the paper itself synthesised; matching against the database is
done afterwards by join_b.py (deterministic, on names + monomer sets), not by
the agent.
"""
import json
import os
import re
import sys

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
WORK = os.path.join(BASE, "工作_1022_1")
CORPUS = os.path.join(BASE, "_repo", "cof-smiles-cleaner", "papers")
OUT = os.path.join(WORK, "briefs")
os.makedirs(OUT, exist_ok=True)

HEAD = ("experimental section", "experimental", "general procedure", "typical procedure",
        "typical synthesis", "materials and methods", "supporting information",
        "solvothermal synthesis", "synthesis of")
SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")

MAIN_BUDGET = 20000
SI_BUDGET = 16000


def si_windows(text, budget=None):
    """An SI is one long list of procedures, so the first N characters are useless:
    pack the windows that actually contain a 'General procedure / Synthesis of X'
    block instead, plus the SI cover for context."""
    budget = budget or SI_BUDGET
    low = text.lower()
    parts = [("SI cover", text[:1200])]
    seen = []
    for m in re.finditer(r"general procedure[^\n]{0,90}|typical procedure[^\n]{0,90}|"
                         r"typical synthesis[^\n]{0,90}|synthesis of [a-z0-9][^\n.]{0,60}", low):
        p = m.start()
        if any(abs(p - s) < 700 for s in seen):
            continue
        seen.append(p)
        parts.append(("SI procedure @%d" % p, text[max(0, p - 120):p + 2400]))
        if len(seen) >= 12:
            break
    used, out = 0, []
    for label, chunk in parts:
        room = budget - used
        if room <= 200:
            break
        chunk = chunk[:room]
        used += len(chunk)
        out.append("\n===== %s =====\n%s" % (label, chunk.strip()))
    return "".join(out)


def norm_title(s):
    s = str(s or "").translate(SUB).translate(SUP)
    return re.sub(r"\s+", " ", s.lower()).strip()


def excerpt(text):
    low = text.lower()
    parts = []
    head = text[:2000]
    parts.append(("title/abstract", head))
    # the experimental section of ACS/RSC/Wiley papers sits near the end
    starts = [m.start() for m in re.finditer("|".join(re.escape(h) for h in HEAD), low)
              if m.start() > 0.45 * len(text)]
    if starts:
        i = starts[0]
        parts.append(("experimental", text[i:i + 13000]))
    # a "Synthesis of <material>" paragraph inside Results and Discussion
    seen = []
    for m in re.finditer(r"synthesis of ([A-Za-z0-9][^\n.]{0,60})", text, re.I):
        p = m.start()
        if p in seen or p > 0.8 * len(text):
            continue
        seen.append(p)
        parts.append(("inline procedure @%d" % p, text[max(0, p - 200):p + 1400]))
        if len(seen) >= 8:
            break
    used = 0
    out = []
    for label, chunk in parts:
        room = MAIN_BUDGET - used
        if room <= 200:
            break
        chunk = chunk[:room]
        used += len(chunk)
        out.append("\n===== %s =====\n%s" % (label, chunk.strip()))
    return "".join(out)


def looks_like_the_article(cand, main):
    """_repo/.../papers/<safe>.txt is a per-DOI sidecar and is often the article
    body rather than the SI. Sample sentences from the candidate and see whether
    they are the main text's own sentences."""
    if not main or not cand:
        return False
    flat = re.sub(r"\s+", " ", main)
    wins = re.findall(r"[^.]{60,160}\.", cand)
    if not wins:
        return False
    step = max(1, len(wins) // 20)
    sample = wins[::step][:20]
    hit = sum(1 for w in sample if re.sub(r"\s+", " ", w).strip()[:70] in flat)
    return hit / len(sample) > 0.5


def main():
    queues = json.load(open(os.path.join(WORK, "queues.json"), encoding="utf-8"))
    jobs = {j["safe"]: j for j in json.load(open(os.path.join(WORK, "jobs.json"), encoding="utf-8"))}
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    index = []
    for item in queues["B"]:
        safe = item["safe"]
        if only and safe not in only:
            continue
        tp = os.path.join(WORK, "text", safe + ".txt")
        if not os.path.exists(tp):
            index.append({"safe": safe, "skip": "no main text"})
            continue
        text = open(tp, encoding="utf-8", errors="ignore").read()
        # SI harvested from the publisher through the browser sits in si_text/ and
        # is the real supplementary document. The corpus sidecar is only used when
        # there is no harvested SI and it is not just a copy of the article body.
        si, si_src, si_kind = "", "", ""
        p_local = os.path.join(WORK, "si_text", safe + ".txt")
        p_corp = os.path.join(CORPUS, safe + ".txt")
        if os.path.exists(p_local):
            si, si_src, si_kind = open(p_local, encoding="utf-8", errors="ignore").read(), p_local, "harvested"
        elif os.path.exists(p_corp):
            cand = open(p_corp, encoding="utf-8", errors="ignore").read()
            if looks_like_the_article(cand, text):
                si_kind = "sidecar is the article body, not SI"
            else:
                si, si_src, si_kind = cand, p_corp, "corpus sidecar"
        j = jobs.get(safe, {})
        title = (j.get("zipfile") or item.get("title") or "").rsplit(".pdf", 1)[0]
        brief = {
            "doi": item.get("doi") or j.get("doi"),
            "safe": safe,
            "title": title.replace("_", " ")[:200],
            "has_si": bool(si),
            "si_source": si_src,
            "si_kind": si_kind,
            "si_full_chars": len(si),
            "paper_excerpt": excerpt(text),
            "si_excerpt": si_windows(si) if si else "",
        }
        json.dump(brief, open(os.path.join(OUT, safe + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        index.append({"safe": safe, "doi": brief["doi"], "title": brief["title"],
                      "has_si": brief["has_si"], "chars": len(brief["paper_excerpt"]) +
                      len(brief["si_excerpt"])})
    json.dump(index, open(os.path.join(OUT, "_index.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("briefs", len(index), "with_si", sum(1 for i in index if i.get("has_si")),
          "skipped", sum(1 for i in index if i.get("skip")))
    print("chars: median", sorted(i.get("chars", 0) for i in index)[len(index) // 2],
          "total", sum(i.get("chars", 0) for i in index))


if __name__ == "__main__":
    main()
