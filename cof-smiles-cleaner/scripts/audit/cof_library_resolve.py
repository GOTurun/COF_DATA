# -*- coding: utf-8 -*-
"""Resolve, for each manual DOI, the ACTUAL entitled full-text URL that PolyU
Primo -> LibKey lands on (e.g. the ScienceDirect pdfft with the PII, or the RSC
articlepdf). Output is a one-click download list for a human browser: the library
entitlement and PII resolution — the hard part — is done by the tool; the human
only clears the publisher's bot check by clicking.
"""
import os, re, json, time, argparse
from urllib.parse import quote, unquote
from playwright.sync_api import sync_playwright

PRIMO = "https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU&scope=ALL&tab=Everything&query=any,contains,"
IDP = "idp.polyu.edu.hk"
FULLTEXT = re.compile(r"(full-text-file|articlepdf|/pdfft|/pdf\b|\.pdf|browzine.*article)", re.I)
PDFISH = re.compile(r"(sciencedirect\.com/.+/(pdfft|pdf)|pubs\.rsc\.org/.+articlepdf|doi/suppl|/.+\.pdf|link\.springer\.com/.+content/pdf)", re.I)
NOTPDF = re.compile(r"polyu\.edu\.hk|/policies/|\.edu/.+\.pdf$|login|support", re.I)


def login(pg):
    pg.goto(PRIMO + quote('"covalent organic framework"'), timeout=45000, wait_until="commit")
    pg.wait_for_timeout(2000)
    if IDP in pg.url:
        pg.wait_for_selector("#username", timeout=15000)
        pg.fill("#username", os.environ["POLYU_ID"]); pg.fill("#password", os.environ["POLYU_PW"])
        pg.click("button:has-text('Login'), input[type=submit]"); pg.wait_for_timeout(10000)


def resolve(ctx, pg, doi):
    pg.goto(PRIMO + quote('"%s"' % doi), timeout=45000, wait_until="commit")
    pg.wait_for_timeout(4000)
    # click into first record to reveal Get It / full-text
    for sel in ["a.u-link", ".item-title a", "prm-brief a"]:
        el = pg.query_selector(sel)
        if el:
            try: el.click(timeout=5000); pg.wait_for_timeout(3500); break
            except Exception: pass
    hrefs = pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href)")
    ft = [h for h in hrefs if FULLTEXT.search(h) and "exlibrisgroup" not in h]
    # follow the LibKey full-text-file link once to land on the real PDF URL
    final = ""
    for u in ft[:2]:
        try:
            pg.goto(u, timeout=45000, wait_until="domcontentloaded"); pg.wait_for_timeout(4000)
            cur = pg.url
            if PDFISH.search(cur) and not NOTPDF.search(cur):
                final = cur; break
            # sometimes the pdf is an iframe/href on the landing page
            h2 = pg.evaluate("()=>[...document.querySelectorAll('a[href],iframe[src]')].map(a=>a.href||a.src).filter(x=>x && /pdf|pdfft|articlepdf/i.test(x))")
            h2 = [x for x in h2 if not NOTPDF.search(x)]
            if h2:
                final = h2[0]; break
        except Exception:
            continue
    return {"doi": doi, "fulltext_links": ft[:3], "entitled_pdf_url": final or (ft[0] if ft else "")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dois", default="数据文件/_manual97.json")
    ap.add_argument("--out", default="数据文件/_entitled_pdf_urls.json")
    ap.add_argument("--report", default="数据文件/一键下载_理大授权_20261128.txt")
    a = ap.parse_args()
    dois = json.load(open(a.dois, encoding="utf-8"))
    res = []
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context("数据文件/_wdl_profile_20261124b",
                  channel="chrome", headless=False)
        pg = ctx.new_page()
        login(pg)
        for d in dois:
            try:
                r = resolve(ctx, pg, d)
            except Exception as e:
                r = {"doi": d, "err": repr(e)[:100]}
            res.append(r)
            print("%-22s -> %s" % (d[:22], (r.get("entitled_pdf_url") or r.get("fulltext_links",[""])[0] if r.get("fulltext_links") else "")[:78]))
            time.sleep(1.5)
        ctx.close()
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    L = ["# 理大授权一键下载清单（PII 已由图书馆解析，你逐个点开即可）— 2026-11-28",
         "# 说明：Elsevier/RSC 对自动化有验证码；这些 URL 带理大授权，你在自己的浏览器点开=直接下（真人无验证码）。",
         "# 若点开要先过 'Just a moment'/captcha，过一次即可下载。下完丢 Downloads 告诉我路径，我认名入库。\n"]
    for r in res:
        u = r.get("entitled_pdf_url") or (r.get("fulltext_links") or [""])[0]
        L.append("%s\t%s" % (r["doi"], u))
    open(a.report, "w", encoding="utf-8").write("\n".join(L))
    got = sum(1 for r in res if r.get("entitled_pdf_url"))
    print("verdict_resolve: %d/%d got an entitled PDF/PII URL" % (got, len(dois)))


if __name__ == "__main__":
    main()
