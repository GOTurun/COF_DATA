# -*- coding: utf-8 -*-
"""Match harvested COF literature (cof_abstract_harvest.py output) BACKWARDS
against rows that still have no DOI.

Why backwards: per-label API queries (Crossref/OpenAlex/EPMC) and per-label
Primo searches were measured exhausted; the label wall is that the maker paper
exists but uses a slightly different spelling than the curator label, or names
the material only in the abstract. Indexing all 2016+ COF literature once and
looking our labels up in it turns 1,400 network queries into one local pass,
and the unglued normalisation catches TpPa-1 vs TpPa1 vs T p P a - 1 .

The result is a LEAD list, never a write: hits go through noquote_evidence
(verbatim + product), the packer, gates 1/2 and an independent reader before a
human approves any write. Condition agreement from the abstract is reported as
corroboration only (an abstract that lacks the row's numbers does not refute).
"""
import argparse, json, re, sys, collections

NORM = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
LABEL_IN_TEXT = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9\-\(\)\+]{2,}?\s*(?:-\s*)?(?:COFs?\b|frameworks?\b)", re.I)
NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(°\s*C|deg ?C|C\b|hours?\b|days?\b|h\b|d\b|mg\b|mmol\b|mL\b|ml\b|μ?mol|MPa|kV|rpm|equiv|eq\b)", re.I)


def windows_norm(text):
    """All joins of adjacent title tokens, glued and hyphenated."""
    toks = re.findall(r"[A-Za-z0-9\+\-\(\)\.]+", text or "")
    out = set()
    for i in range(len(toks)):
        glue = ""
        for j in range(i, min(i + 6, len(toks))):
            glue = (glue + toks[j]) if j > i else toks[j]
            n = NORM(glue)
            if len(n) >= 4:
                out.add(n)
    return out


def abstract_labels(text):
    return {NORM(m) for m in (x.strip(' .()-') for x in LABEL_IN_TEXT.findall(text or ""))
            if len(NORM(m)) >= 4}


def conds_from_text(text):
    return set(NOM_UNIT(m) for m in NUM.findall(text or ""))


def NOM_UNIT(pair):
    val, unit = pair
    unit = unit.strip().lower().replace("°", "").replace(" ", "")
    return "%s%s" % (val.rstrip("0").rstrip(".") if "." in val else val, unit[:1])


def row_targets(row):
    """Stored numeric+unit fingerprints we can look for in an abstract."""
    sc = row.get("synthesis_conditions") or {}
    out = set()
    t = sc.get("temperature") or {}
    if t.get("value"):
        v = str(t["value"]); out |= {v.rstrip("0").rstrip(".") + "c", v + "°c"}
    tm = sc.get("time") or {}
    if tm.get("value"):
        v = str(tm["value"]); u = (tm.get("unit") or "h")[:1]
        out |= {v + u, v.rstrip("0").rstrip(".") + u}
    for s in (sc.get("solvents") or []):
        nm = (s.get("name") or "").lower()
        for key in ("mesitylene", "dioxane", "mesitylene/dioxane", "o-dichlorobenzene",
                    "chloroform", "butanol", "anisole", "acetonitrile", "dmf", "thf"):
            if key in nm:
                out.add(key.replace("/", ""))
    return {x for x in out if x}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harvest", default="数据文件/_cof_harvest.jsonl")
    ap.add_argument("--db", default="数据文件/cof_data_smiles_dois.json")
    ap.add_argument("--out", default="数据文件/_harvest_match_leads.json")
    ap.add_argument("--report", default="数据文件/_harvest_match_report.md")
    a = ap.parse_args()

    rows = json.load(open(a.db, encoding="utf-8"))
    labels = collections.defaultdict(list)      # norm(label) -> [idx]
    for i, r in enumerate(rows):
        if r.get("paper_doi"):
            continue
        nm = (r.get("cof_name") or "").split(" (")[0].strip()
        if len(nm) < 5 or nm.lower() in ("cof", "con", "cofs"):
            continue
        n = NORM(nm)
        if len(n) >= 5:
            labels[n].append(i)
    print("labels indexed:", len(labels), "for", sum(len(v) for v in labels.values()), "rows")

    recs = []
    with open(a.harvest, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                recs.append(json.loads(line))
    print("harvest records:", len(recs))

    hits = collections.defaultdict(dict)         # idx -> doi -> record info
    for rec in recs:
        title = rec.get("title") or ""
        abst = rec.get("abstract") or ""
        tn = windows_norm(title)
        an = abstract_labels(abst)
        # 1) exact label appears in title windows -> strongest
        for n in tn & set(labels):
            for i in labels[n]:
                hits[i][rec["doi"]] = {"doi": rec["doi"], "title": title[:160], "where": "title",
                                       "date": rec.get("date"), "label": rows[i].get("cof_name")}
        # 2) label-shaped token from abstract equals a label
        for n in an & set(labels):
            for i in labels[n]:
                cur = hits[i].get(rec["doi"])
                if not cur:
                    hits[i][rec["doi"]] = {"doi": rec["doi"], "title": title[:160], "where": "abstract",
                                           "date": rec.get("date"), "label": rows[i].get("cof_name")}

    # condition corroboration from abstract
    out_rows = []
    for i, dmap in sorted(hits.items()):
        want = row_targets(rows[i])
        best = None
        for d, info in dmap.items():
            rec_abs = next((r["abstract"] for r in recs if r["doi"] == d), "")
            have = {x.lower() for x in conds_from_text(rec_abs)}
            blob = (rec_abs or "").lower()
            matched = sum(1 for w in want if w in blob or any(m.startswith(w) for m in have))
            share = round(matched / len(want), 2) if want else None
            info["cond_share"] = share
            score = (2 if info["where"] == "title" else 0) + (matched or 0)
            if best is None or score > best[0]:
                best = (score, info)
        if best:
            out_rows.append({"idx": i, "cof_name": rows[i].get("cof_name"), **best[1],
                             "n_candidate_dois": len(dmap)})

    json.dump({"rows": out_rows}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = ["# 反向匹配：2016+ COF 文献标题/摘要 vs 无 DOI 行", ""]
    L.append("harvest 记录 %d；命中行 %d（标题级 %d，摘要级 %d）" % (
        len(recs), len(out_rows),
        sum(1 for x in out_rows if x["where"] == "title"),
        sum(1 for x in out_rows if x["where"] == "abstract")))
    L.append("")
    L.append("行号 | 材料名 | 命中 DOI | 位置 | 存值一致率 | 候选数 | 标题")
    L.append("|---|---|---|---|---|---|---|")
    for x in sorted(out_rows, key=lambda z: (-(z["where"] == "title"), -(z["cond_share"] or 0)))[:200]:
        L.append("| %d | %s | %s | %s | %s | %d | %s |" % (
            x["idx"], (x["cof_name"] or "")[:24], x["doi"], x["where"],
            x.get("cond_share"), x["n_candidate_dois"], x["title"][:70]))
    open(a.report, "w", encoding="utf-8").write("\n".join(L))
    print("verdict_harvest_match: rows with leads:", len(out_rows),
          "| title-level:", sum(1 for x in out_rows if x["where"] == "title"))
    print("wrote", a.out, "and", a.report)


if __name__ == "__main__":
    sys.exit(main())
