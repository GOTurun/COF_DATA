# -*- coding: utf-8 -*-
"""Batch A self-check: 7 COF papers.

校验项
 1) extract.json 能 load；
 2) 每个 evidence_quote（含 new_records 内的）归一化空白后是 brief.paper_excerpt 的子串，且长度 120-700；
 3) 每条 new_records 的 ligands >= 2，或在 notes_zh 里写明豁免（single-ligand / 配体对）；
 4) monomers / ligands 的 smiles 必须逐字出现在 known_monomers_from_figures 白名单里，否则必须是 null；
 5) status 三选一；每个 material 的 new_records <= 1。
用法：python _fix_batchA_check.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SAFES = [
    "10.1021_acssuschemeng.8b05373",
    "10.1021_acsami.0c06022",
    "10.1021_acsami.5b12370",
    "10.1021_jacs.9b03463",
    "10.1021_jacs.9b10007",
    "10.1021_jacs.1c06238",
    "10.1021_jacs.6b02700",
]

# 覆盖前读取到的旧状态（仅用于"改了几条"的汇总；旧文件已被本轮覆写）
OLD_STATUS = {
    "10.1021_acssuschemeng.8b05373": ["CITED_ONLY"] * 4,
    "10.1021_acsami.0c06022": ["SYNTHESIZED", "SYNTHESIZED", "CITED_ONLY"],
    "10.1021_acsami.5b12370": ["CITED_ONLY"],
    "10.1021_jacs.9b03463": ["CITED_ONLY"] * 5,
    "10.1021_jacs.9b10007": ["CITED_ONLY", "CITED_ONLY", "CITED_ONLY", "CITED_ONLY", "SYNTHESIZED"],
    "10.1021_jacs.1c06238": ["CITED_ONLY"] * 8,
    "10.1021_jacs.6b02700": ["SYNTHESIZED"],
}

ALLOWED = {"SYNTHESIZED", "CITED_ONLY", "NOT_IN_PAPER"}
REQ_TOP = ["doi", "safe", "paper_title_zh", "review_paper", "materials", "revision_zh"]
REQ_MAT = ["material_name_in_paper", "status", "evidence_section", "evidence_quote", "monomers",
           "conditions", "new_records", "share_recipe_with", "si_only", "confidence", "notes_zh"]


def norm(s):
    return " ".join(s.split())


def main():
    errors, warnings = [], []
    rows = []
    for safe in SAFES:
        bpath = os.path.join(ROOT, "briefs", safe + ".json")
        epath = os.path.join(ROOT, "traces_SIM", safe, "extract.json")
        try:
            brief = json.load(open(bpath, encoding="utf-8"))
            ex = json.load(open(epath, encoding="utf-8"))
        except Exception as e:  # noqa
            errors.append("%s: load failed %s" % (safe, e))
            continue
        t_norm = norm(brief["paper_excerpt"])
        wl = brief.get("known_monomers_from_figures") or []
        wl_norm = set(norm(x) for x in wl)

        for k in REQ_TOP:
            if k not in ex:
                errors.append("%s: missing top key %s" % (safe, k))
        if ex.get("safe") != safe:
            errors.append("%s: safe mismatch %r" % (safe, ex.get("safe")))
        if ex.get("doi", "").replace("/", "_") != safe:
            warnings.append("%s: doi %r" % (safe, ex.get("doi")))

        syn = 0
        changed = 0
        si_mat = []
        news = []
        for idx, m in enumerate(ex.get("materials", [])):
            tag = "%s[%d] %s" % (safe, idx, m.get("material_name_in_paper"))
            for k in REQ_MAT:
                if k not in m:
                    errors.append("%s: missing key %s" % (tag, k))
            if m.get("status") not in ALLOWED:
                errors.append("%s: bad status %r" % (tag, m.get("status")))
            if m.get("status") == "SYNTHESIZED":
                syn += 1
            if m.get("si_only"):
                si_mat.append(m.get("material_name_in_paper"))

            # quote
            q = m.get("evidence_quote")
            if q is None:
                warnings.append("%s: evidence_quote is null (no verbatim text in window)" % tag)
            else:
                nq = norm(q)
                if nq not in t_norm:
                    errors.append("%s: quote is NOT a verbatim slice of paper_excerpt" % tag)
                if not (120 <= len(nq) <= 700):
                    errors.append("%s: quote length %d out of 120-700" % (tag, len(nq)))
            # smiles white-list
            for mono in m.get("monomers", []) or []:
                sm = mono.get("smiles")
                if sm is not None and norm(sm) not in wl_norm:
                    errors.append("%s: smiles of %r not in known_monomers_from_figures" % (tag, mono.get("name")))
            # new_records
            nrs = m.get("new_records") or []
            if len(nrs) > 1:
                errors.append("%s: %d new_records (>1)" % (tag, len(nrs)))
            for nr in nrs:
                nm = nr.get("name") or nr.get("cof_name")
                lig = nr.get("ligands") or []
                note = (nr.get("notes_zh") or "") + (nr.get("why") or "") + (m.get("notes_zh") or "")
                if len(lig) < 2 and ("豁免" not in note):
                    errors.append("%s: new_record %r has %d ligand(s) and no exemption note" % (tag, nm, len(lig)))
                for lg in lig:
                    sm = lg.get("smiles")
                    if sm is not None and norm(sm) not in wl_norm:
                        errors.append("%s: new_record ligand smiles of %r not in whitelist" % (tag, lg.get("name")))
                nq = nr.get("evidence_quote")
                if nq is None or norm(nq) not in t_norm:
                    errors.append("%s: new_record %r quote not verbatim" % (tag, nm))
                news.append((nm, "|".join(l.get("name") or "" for l in lig)))

        old = OLD_STATUS[safe]
        for i, m in enumerate(ex.get("materials", [])):
            if i < len(old) and m.get("status") != old[i]:
                changed += 1
        if len(old) != len(ex.get("materials", [])):
            warnings.append("%s: material count old %d / new %d" % (safe, len(old), len(ex.get("materials", []))))
        rows.append((safe, len(ex.get("materials", [])), syn, changed, si_mat, news))

    print("=" * 100)
    print("%-32s %5s %5s %5s  %s" % ("safe", "材料", "SYN", "改动", "仍需 SI 的小节/材料"))
    for safe, n, syn, ch, si, news in rows:
        print("%-32s %5d %5d %5d  %s" % (safe, n, syn, ch, ", ".join(si) if si else "-"))
    print("=" * 100)
    print("new_records:")
    for safe, n, syn, ch, si, news in rows:
        for nm, lig in news:
            print("  %-32s %-24s ligands=%s" % (safe, nm, lig or "-"))
    print("=" * 100)
    print("ERRORS: %d" % len(errors))
    for e in errors:
        print("  [E]", e)
    print("WARNINGS: %d" % len(warnings))
    for w in warnings:
        print("  [W]", w)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
