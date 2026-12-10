# -*- coding: utf-8 -*-
# Build evidence packets for the 96 specific-name new-row candidates: for each
# (label, doi) grab the best verbatim synthesis sentence + the experimental
# context (monomers/solvent/temp/time) from cached body/SI, so an independent
# reader can decide PASS/HOLD/FAIL.
import json, re, glob, os

CANDS = "数据文件/_specific_newnames_clean.json"
OUT = "数据文件/_newrow_evidence96.json"
VERB = re.compile(r"synthesi[sz]|prepar|fabricat|condens|polymeri[sz]|assembl|was grown|obtained", re.I)
MONO = re.compile(r"\b([A-Z][A-Za-z0-9]{1,12}\-?\d*)\b")
COND = re.compile(r"(\d+(?:\.\d+)?)\s*(?:°\s*C|deg ?C|~)\b|(\d+(?:\.\d+)?)\s*(h|hours?|days?|d|min)\b|(\d+(?:\.\d+)?)\s*(mL|mmol|mg)\b", re.I)


def slug(d): return d.replace("/", "_").replace(":", "")

def fulltext(doi):
    s = slug(doi); out = []
    for base, part in (("工作_si_main/text_body", "body"), ("工作_si_main/text_si", "si"),
                       ("_repo/cof-smiles-cleaner/paper_text", "si")):
        for f in glob.glob(os.path.join(base, "%s__*" % s)):
            try:
                out.append((part if "__SI" in os.path.basename(f) else "body",
                            re.sub(r"\s+", " ", open(f, encoding="utf-8", errors="replace").read())))
            except Exception:
                pass
    return out


def evidence(label, doi):
    parts = fulltext(doi)
    if not parts:
        return None
    best = None
    for part, txt in parts:
        for s in re.split(r"(?<=[.。])\s+", txt):
            s = s.strip()
            if label in s and VERB.search(s) and 60 <= len(s) <= 700:
                # prefer a "Synthesis of" heading sentence
                if not best or (s.lower().startswith("synthesis") and not best["quote"].lower().startswith("synthesis")):
                    best = {"quote": s, "src": part, "len": len(s)}
        if best and best["quote"].lower().startswith("synthesis"):
            break
    if not best:
        return None
    # nearby conditions from the same section
    for part, txt in parts:
        i = txt.find(best["quote"][:40])
        if i >= 0:
            window = txt[max(0, i - 60):i + len(best["quote"]) + 300]
            best["context"] = window[:600]
            best["numbers"] = sorted(set(m.group(0).strip() for m in COND.finditer(window)))[:14]
            break
    best["label"] = label; best["doi"] = doi
    return best


def main():
    cands = json.load(open(CANDS, encoding="utf-8"))["rows"]
    rows = []
    for c in cands:
        ev = evidence(c["label"], c["doi"])
        if ev:
            rows.append(ev)
    json.dump({"count": len(rows), "rows": rows}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("verdict_evidence96: %d/%d candidates have a verbatim synthesis sentence + context" % (len(rows), len(cands)))
    for r in rows[:20]:
        print("  %-16s %s [%s] %s" % (r["label"][:14], r["doi"][:22], r["src"], r["quote"][:60]))


if __name__ == "__main__":
    main()
