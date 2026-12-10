# -*- coding: utf-8 -*-
"""The papers this pipeline could not obtain, written out for a human to fetch.

Every row says exactly what is missing (article PDF or SI) and where the file
lives on the publisher side, so the hand-download is mechanical. Rows are split
by what blocks us, because the fix differs: paywall vs. the article simply not
being on disk vs. a PDF that turned out to be a one-page table of contents.
"""
import csv
import json
import re
import os
import sys
import cli_help  # noqa: E402  (--help answers, never jobs)

BASE = r"C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF"
SIM = os.path.join(BASE, "工作_si_main")
OUT_MD = os.path.join(BASE, "数据文件", "待人工下载清单.md")
OUT_CSV = os.path.join(BASE, "数据文件", "待人工下载清单.csv")


def landing(doi):
    if not doi:
        return ""
    d = doi.lower()
    if d.startswith("10.1038/"):
        return "https://www.nature.com/articles/" + doi.split("/", 1)[1]
    if d.startswith("10.1002/"):
        return "https://onlinelibrary.wiley.com/doi/" + doi
    if d.startswith("10.1021/"):
        return "https://pubs.acs.org/doi/" + doi
    # RSC's landing URLs need the year and journal code, which the DOI does not
    # give, so the resolver is both correct and shorter.
    return "https://doi.org/" + doi


def clean(s):
    return " ".join(re.sub(r"<[^>]+>", "", str(s or "")).split())


def si_hint(doi, pii=None):
    d = (doi or "").lower()
    if pii:
        return "ScienceDirect 文章页 https://www.sciencedirect.com/science/article/pii/%s 的 Supplementary materials" % pii
    if d.startswith("10.1039/"):
        return "RSC 文章页 → Supplementary information（RSC 的 suppdata 目录需从文章页点进去）"
    if d.startswith("10.1038/"):
        return "文章页右侧 / 文末 Supplementary information"
    if d.startswith("10.1002/"):
        return "Wiley 文章页 → Supporting Information 链接"
    if d.startswith("10.1021/"):
        return "ACS 文章页 → Supporting Information（.pdf）"
    return "文章页 → Supporting Information"


def main():
    cli_help.answer_if_help(__doc__)
    loc = {r["article_id"]: r for r in
           json.load(open(os.path.join(SIM, "si_main_locate.json"), encoding="utf-8"))}
    meta = json.load(open(os.path.join(SIM, "_need_meta.json"), encoding="utf-8"))
    rows = []

    # 1) the 11 papers with no copy anywhere + the one that turned out to be a
    #    one-page table of contents
    for aid, m in sorted(meta.items()):
        r = loc.get(aid, {})
        doi = r.get("doi")
        if aid == "057" and not doi:
            doi = "10.1021/jacs.5b03553"
            m.setdefault("journal", "Journal of the American Chemical Society")
        title = clean(m.get("title") or r.get("title"))
        rows.append({
            "类别": "正文 PDF（出版社付费墙）",
            "编号": aid,
            "年份": m.get("year") or r.get("year") or "",
            "第一作者": (m.get("authors") or [r.get("author") or ""])[0],
            "标题": title,
            "期刊": m.get("journal") or "",
            "DOI": doi or "",
            "文章页": landing(doi),
            "需要": "正文 PDF",
            "备注": "curl 直连 403/仅返回 HTML；Unpaywall、OpenAlex、Europe PMC 均无 OA 副本",
        })
    rows.append({
        "类别": "正文 PDF（本地文件是 1 页目录）",
        "编号": "228", "年份": "2020", "第一作者": "Yang",
        "标题": "Docking Site Modulation of Isostructural Covalent Organic Frameworks for CO2 Capture",
        "期刊": "Chemistry - A European Journal", "DOI": "10.1002/chem.202000552",
        "文章页": landing("10.1002/chem.202000552"),
        "需要": "正文 PDF（本地仅 1 页目录）",
        "备注": "现有 PDF 只有 1 页 TOC（683 字符），必须整篇；若能一并给 SI 更好",
    })

    # 2) the three Elsevier SIs left over from the previous round
    for doi, pii, title, jr in (
        ("10.1016/j.nantod.2021.101101", "S1748013221000268",
         "Edge confined covalent organic framework with efficient biocompatibility and photothermic conversion",
         "Nano Today 2021"),
        ("10.1016/j.cej.2024.148907", "S1385894724003929",
         "Biomimetic construction of smart nanochannels in covalent organic framework membranes for efficient ion separation",
         "Chemical Engineering Journal 2024"),
        ("10.1016/j.cej.2024.150913", "S1385894724024008",
         "A novel ionic-liquid-mediated covalent organic framework as a strong electrophile for high-performance iodine capture",
         "Chemical Engineering Journal 2024"),
    ):
        rows.append({
            "类别": "SI（Elsevier，上一轮遗留）",
            "编号": "",
            "年份": jr.split()[-1],
            "第一作者": "",
            "标题": title, "期刊": jr.rsplit(" ", 1)[0],
            "DOI": doi,
            "文章页": "https://www.sciencedirect.com/science/article/pii/" + pii,
            "需要": "Supporting Information",
            "备注": "SI 页面 404 / 需机构登录；PolyU SAML 链路已到 idp.polyu.edu.hk 登录表单，待本人输入凭证",
        })

    # 3) papers whose own text only gives part of the recipe: what is still
    #    missing lives in the SI, which the paywall keeps out of reach.
    traces = os.path.join(BASE, "工作_1022_1", "traces_SIM")
    briefs = os.path.join(BASE, "工作_1022_1", "briefs")
    for d in sorted(os.listdir(traces)) if os.path.isdir(traces) else []:
        ep = os.path.join(traces, d, "extract.json")
        bp = os.path.join(briefs, d + ".json")
        if not (os.path.exists(ep) and os.path.exists(bp)):
            continue
        tr = json.load(open(ep, encoding="utf-8"))
        br = json.load(open(bp, encoding="utf-8"))
        need = [m.get("material_name_in_paper") for m in tr.get("materials") or []
                if m.get("si_only")]
        if not need:
            continue
        doi = tr.get("doi") or br.get("doi")
        rows.append({
            "类别": "SI（正文缺配方）",
            "编号": "",
            "年份": br.get("year") or "",
            "第一作者": (br.get("authors") or [""])[0] if isinstance(br.get("authors"), list)
                        else (br.get("authors") or ""),
            "标题": clean(br.get("title")),
            "期刊": br.get("journal") or "",
            "DOI": doi,
            "文章页": landing(doi),
            "需要": "Supporting Information",
            "备注": "正文只有结果陈述，缺 %d 个材料的投料/溶剂/温度：%s"
                    % (len(need), "、".join(n for n in need if n)[:120]),
        })

    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    lines = ["# 待人工下载清单", "",
             "共 %d 项。下载后放到 `工作_si_main/pdf/`，**文件名用 DOI 把 / 换成 _**"
             "（如 `10.1039_c2cc33929c.pdf`），我会自动接上后续审计。" % len(rows), "",
             "| # | 需要什么 | 编号 | 年 | 标题 | 期刊 | DOI | 文章页 |",
             "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s | %s | [%s](https://doi.org/%s) | [打开](%s) |"
                     % (i, r["需要"], r["编号"], r["年份"], r["标题"][:80].replace("|", "/"),
                        r["期刊"], r["DOI"], r["DOI"], r["文章页"]))
    lines += ["", "## SI 位置速查", ""]
    for r in rows:
        if "SI" in r["需要"] or "SI" in r["备注"]:
            lines.append("- **%s** — %s" % (r["DOI"] or r["标题"][:40],
                                            si_hint(r["DOI"], None)))
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("rows:", len(rows), "->", OUT_MD, "|", OUT_CSV)


if __name__ == "__main__":
    main()
