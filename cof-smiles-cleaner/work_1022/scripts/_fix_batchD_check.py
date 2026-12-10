# -*- coding: utf-8 -*-
"""Batch D 自检：4 篇按新 brief 重提的 extract.json —— 结构 / 引文逐字 / 单体 / 白名单 / 记录。

只读，不修改任何数据。
用法：python _fix_batchD_check.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SAFES = [
    "10.1002_ange.202015130",
    "10.1038_nchem.2444",
    "10.1038_ncomms3736",
    "10.1038_s41467-018-04979-y",
]
STATUS = {"SYNTHESIZED", "CITED_ONLY", "NOT_IN_PAPER"}
TOP_KEYS = ["doi", "safe", "paper_title_zh", "review_paper", "materials", "revision_zh"]
MAT_KEYS = ["material_name_in_paper", "status", "evidence_section", "evidence_quote",
            "monomers", "conditions", "new_records", "share_recipe_with", "si_only",
            "confidence", "notes_zh"]
REC_KEYS = ["name", "ligands", "conditions", "evidence_quote", "confidence", "notes_zh"]
COND_KEYS = ["solvents", "temperature", "time", "catalyst", "method"]


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def main():
    errs = []
    warn = []
    summary = []
    for safe in SAFES:
        brief_p = os.path.join(ROOT, "briefs", safe + ".json")
        ext_p = os.path.join(ROOT, "traces_SIM", safe, "extract.json")

        # 1) JSON 可 load
        try:
            brief = json.load(open(brief_p, encoding="utf-8"))
            ext = json.load(open(ext_p, encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            errs.append("%s: JSON load 失败 %r" % (safe, e))
            continue

        excerpt = norm(brief["paper_excerpt"])
        whitelist = set(brief.get("known_monomers_from_figures") or [])

        for k in TOP_KEYS:
            if k not in ext:
                errs.append("%s: 顶层缺字段 %s" % (safe, k))
        if ext.get("safe") != safe:
            errs.append("%s: safe 字段不匹配 %r" % (safe, ext.get("safe")))
        if ext.get("doi") != brief["doi"]:
            errs.append("%s: doi 不匹配 %r vs %r" % (safe, ext.get("doi"), brief["doi"]))
        if not ext.get("revision_zh"):
            errs.append("%s: revision_zh 为空" % safe)

        n_syn = 0
        for mi, m in enumerate(ext.get("materials", [])):
            tag = "%s[%d]%s" % (safe, mi, m.get("material_name_in_paper"))
            for k in MAT_KEYS:
                if k not in m:
                    errs.append("%s: 缺字段 %s" % (tag, k))
            if m.get("status") not in STATUS:
                errs.append("%s: 非法 status %r" % (tag, m.get("status")))
            if m.get("status") == "SYNTHESIZED":
                n_syn += 1

            # 2) evidence_quote：非空 → 归一化后必须是 paper_excerpt 的子串，长度 120-700
            q = m.get("evidence_quote") or ""
            nq = norm(q)
            if nq:
                if not (120 <= len(nq) <= 700):
                    errs.append("%s: evidence_quote 长度 %d 不在 120-700" % (tag, len(nq)))
                if nq not in excerpt:
                    errs.append("%s: evidence_quote 不是 paper_excerpt 的逐字切片" % tag)

            # SYNTHESIZED 必须有可命中的引文 + 至少 1 个 monomer
            if m.get("status") == "SYNTHESIZED":
                if not nq or nq not in excerpt:
                    errs.append("%s: SYNTHESIZED 但引文为空/不可命中" % tag)
                if not m.get("monomers"):
                    errs.append("%s: SYNTHESIZED 但 monomers 为空" % tag)

            # conditions 结构
            cond = m.get("conditions") or {}
            for k in COND_KEYS:
                if k not in cond:
                    errs.append("%s: conditions 缺字段 %s" % (tag, k))
            if not cond.get("method"):
                warn.append("%s: conditions.method 为空" % tag)

            # monomer：smiles 只能逐字来自白名单；amount 缺失写 'NA'
            for mo in m.get("monomers", []):
                sm = mo.get("smiles")
                if sm is not None and sm not in whitelist:
                    errs.append("%s: monomer %s smiles 不在白名单" % (tag, mo.get("name")))
                if mo.get("amount") is None:
                    errs.append("%s: monomer %s amount 为 null（缺失应写 'NA'）" % (tag, mo.get("name")))

            # 3) new_records：每个材料 <=1 条；ligands >=2 个不同结构，或有 single-ligand 豁免说明
            recs = m.get("new_records", [])
            if len(recs) > 1:
                errs.append("%s: new_records 超过 1 条（%d）" % (tag, len(recs)))
            if recs and m.get("status") != "SYNTHESIZED":
                errs.append("%s: 非 SYNTHESIZED 却建了 new_record" % tag)
            for r in recs:
                rtag = "%s.rec:%s" % (tag, r.get("name"))
                for k in REC_KEYS:
                    if k not in r:
                        errs.append("%s: 缺字段 %s" % (rtag, k))
                ligs = r.get("ligands", [])
                uniq = {norm(x.get("name") or "") for x in ligs}
                if len(uniq) < 2:
                    note = (m.get("notes_zh") or "") + (r.get("notes_zh") or "")
                    if "single-ligand" not in note:
                        errs.append("%s: ligands <2 且未写 single-ligand 豁免说明" % rtag)
                for x in ligs:
                    sm = x.get("smiles")
                    if sm is not None and sm not in whitelist:
                        errs.append("%s: ligand %s smiles 不在白名单" % (rtag, x.get("name")))
                    if x.get("amount") is None:
                        errs.append("%s: ligand %s amount 为 null" % (rtag, x.get("name")))
                rq = norm(r.get("evidence_quote") or "")
                if not (120 <= len(rq) <= 700):
                    errs.append("%s: record evidence_quote 长度 %d 不在 120-700" % (rtag, len(rq)))
                if rq not in excerpt:
                    errs.append("%s: record evidence_quote 不是逐字切片" % rtag)

        summary.append((safe, len(ext.get("materials", [])), n_syn,
                        sum(len(m.get("new_records", [])) for m in ext.get("materials", []))))

    print("=" * 74)
    print("safe                          | 材料数 | SYNTH | new_records")
    print("-" * 74)
    for s, n, ns, nr in summary:
        print("%-29s | %6d | %5d | %d" % (s, n, ns, nr))
    print("=" * 74)
    if warn:
        print("WARN %d 条：" % len(warn))
        for w in warn:
            print("  - " + w)
    if errs:
        print("FAIL：%d 个问题" % len(errs))
        for e in errs:
            print("  - " + e)
        return 1
    print("PASS：4 个 extract.json 全部通过 (json load / evidence_quote 逐字切片+长度 120-700 / "
          "SYNTHESIZED 必有可命中引文与 >=1 monomer / ligands>=2 或豁免 / smiles 白名单)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
