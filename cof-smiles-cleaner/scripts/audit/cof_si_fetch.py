# -*- coding: utf-8 -*-
"""Fetch Supporting-Information files for subscribed papers THROUGH PolyU EZproxy,
reusing the login/session machinery in cof_library_fetch.py, then extract text
into 工作_si_main/text_si/{slug}__SI__mu.txt so the COF audit can re-adjudicate
HOLD candidates whose synthesis conditions live only in the SI.

Usage:
  set POLYU_ID / POLYU_PW  (only if the persistent profile is not already signed in)
  python 工作_si_main/cof_si_fetch.py --dois 数据文件/_hold_si_todo.json --out 数据文件/_si_raw

Design notes:
  * SI is served as a single PDF *or* a .zip bundle; handle both.
  * Wiley SI links: /doi/suppl/<doi>/suppl_file/<...>.pdf|.zip
    ACS   : pubs.acs.org/doi/suppl/<doi>/{file}
    Springer: link.springer.com/static-bin/pdf/... or /content/mediaobjects/.../online-bcc/...
  * We discover links by collecting anchors on the article page whose href matches
    SI patterns, then fetch them via ctx.request.get routed through ezproxy so the
    entitled cookie is carried.
  * Never echoes credentials.
"""
import os, re, sys, json, glob, zipfile, argparse, time
from urllib.parse import quote, unquote, urljoin
from playwright.sync_api import sync_playwright
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cof_library_fetch as L  # reuse PROF, PRIMO, login, ez, NONPRIMO

SI_LINK = re.compile(r"(doi/suppl|suppl_file|/doi/supplemental|downloadSupplement|supporting[-_ ]?information|/static-bin/pdf|mediaobjects|online-bcc|/attachments/|file=[^&]*\.(pdf|zip)|\.zip$|SI[a-z]?\.pdf)", re.I)
SI_FILE = re.compile(r"(downloadSupplement|doi/suppl|suppl_file|/attachments/|mediaobjects|\.pdf|\.zip|file=[^&]*\.(pdf|zip))", re.I)
ARTICLE = re.compile(r"(doi\.org|/doi/(?:full|abs|epdf)|/article/|link\.springer\.com/article)", re.I)

def slug(d): return d.replace("/", "_").replace(":", "")

def login_si(pg):
    """Actively authenticate the Shibboleth IdP by hitting an ezproxy-gated URL
    (Primo's public search does NOT force SSO, so the profile stays anonymous)."""
    seed = L.EZ + quote("https://onlinelibrary.wiley.com/doi/10.1002/adma.201102283")
    for _ in range(2):
        try:
            pg.goto(seed, timeout=45000, wait_until="commit")
        except Exception:
            pass
        pg.wait_for_timeout(4000)
        if L.IDP in pg.url and pg.query_selector("#username"):
            pg.fill("#username", os.environ["POLYU_ID"])
            pg.fill("#password", os.environ["POLYU_PW"])
            try:
                pg.click("#login-button, button:has-text('Login'), input[type=submit]", timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(10000)
            return ("logged-in", pg.url[:90])
        # already past login (cookie live) — url will be a wiley/ezproxy page, not the IdP
        if "wiley" in pg.url or "ezproxy" in pg.url:
            return ("already-authed", pg.url[:90])
    return ("login-unknown", pg.url[:90])


def article_url_for(doi):
    if doi.startswith("10.1002/"):
        return "https://onlinelibrary.wiley.com/doi/" + doi
    if doi.startswith("10.1021/"):
        return "https://pubs.acs.org/doi/" + doi
    if doi.startswith("10.1007/"):
        return "https://link.springer.com/article/" + doi
    if doi.startswith("10.1038/"):
        return "https://www.nature.com/articles/" + doi.split("10.1038/")[1]
    return None

def ez_host(url):
    """Rewrite a publisher URL to PolyU EZproxy host-form (dashed-domain.ezproxy...)
    which serves the resource directly once the profile is authenticated — unlike the
    /login?url= form that drops already-authed users on the menu page."""
    m = re.match(r"https?://([^/]+)(/.*)?$", url)
    if not m:
        return url
    host = m.group(1).replace(".", "-")
    path = m.group(2) or "/"
    return "https://%s.ezproxy.lb.polyu.edu.hk%s" % (host, path)


def fetch_si(ctx, pg, doi):
    art = article_url_for(doi)
    if not art:
        return {"doi": doi, "status": "no-publisher-mapping"}
    nav = ez_host(art)
    try:
        pg.goto(nav, timeout=45000, wait_until="domcontentloaded")
        pg.wait_for_timeout(4000)
    except Exception:
        pass
    if L.IDP in pg.url:
        return {"doi": doi, "status": "not-authenticated", "url_now": pg.url[:110]}
    url_now = pg.url
    si = []
    for _ in range(3):
        try:
            hrefs = pg.eval_on_selector_all("a[href]", "els=>els.map(e=>e.href)")
        except Exception:
            hrefs = []
        hits = [unquote(h) for h in hrefs if SI_LINK.search(h) and SI_FILE.search(h)]
        if hits:
            for hu in hits:
                si.append(hu if hu.startswith("http") else urljoin(url_now, hu))
            break
        # try the explicit Wiley SI path too
        pg.wait_for_timeout(2000)
    if doi.startswith("10.1002/"):
        si.append("https://onlinelibrary.wiley.com/doi/suppl/" + doi)  # discovery page
    seen = set(); si = [x for x in si if not (x in seen or seen.add(x))]
    pub_si = [x for x in si if SI_FILE.search(x)]
    if not pub_si:
        return {"doi": doi, "status": "no-si-link", "article": art, "url_now": url_now[:110]}
    rawdir = os.path.join(RAW, slug(doi)); os.makedirs(rawdir, exist_ok=True)
    saved = []
    for url in pub_si[:8]:
        got = None
        for cand in (ez_host(url), url):
            try:
                r = ctx.request.get(cand, timeout=60000)
                if r.status == 200 and r.body() and (r.body()[:4] == b"%PDF" or cand.lower().endswith(".zip") or len(r.body()) > 2000):
                    got = r.body(); break
            except Exception:
                pass
        if not got:
            continue
        fm = re.search(r"file=([^&]+)", url)
        name = fm.group(1) if fm else (os.path.basename(url.split("?")[0]) or "si.pdf")
        if not re.search(r"\.(pdf|zip|docx)$", name, re.I):
            name += ".pdf" if got[:4] == b"%PDF" else ".bin"
        fn = os.path.join(rawdir, name)
        open(fn, "wb").write(got)
        saved.append((fn, len(got)))
    return {"doi": doi, "status": "fetched" if saved else "download-failed", "article": art, "url_now": url_now[:110], "files": saved}

def unzip_into(rawdir):
    out = []
    for z in glob.glob(os.path.join(rawdir, "*.zip")):
        try:
            d = z + "_x"; os.makedirs(d, exist_ok=True)
            with zipfile.ZipFile(z) as zf: zf.extractall(d)
            out += glob.glob(os.path.join(d, "**", "*.pdf"), recursive=True) + glob.glob(os.path.join(d, "**", "*.docx"), recursive=True)
        except Exception: pass
    return out

RAW = "数据文件/_si_raw"
TEXT_SI = "工作_si_main/text_si"
import cofnames as C
import extract_body_text as E

def do_extract(doi, paths):
    """Turn downloaded SI pdf/docx into text_si/<slug>__SI__mu.txt using the shared
    extractor + naming scheme so it is indistinguishable from a normal SI cache."""
    written = []
    pdfs = [p for p in paths if p.lower().endswith(".pdf")]
    docxs = [p for p in paths if p.lower().endswith(".docx")]
    for idx, pdf in enumerate(pdfs):
        part = None if idx < 1 else str(idx + 1)
        dst = os.path.join(TEXT_SI, C.name_for(doi, C.SI, ".txt", tool="mu", part=part))
        try:
            n = E.extract(pdf, dst)
            if n > 1500: written.append((dst, n))
        except Exception:
            pass
    for idx, dc in enumerate(docxs):
        try:
            from docx import Document
            txt = "\n".join(p.text for p in Document(dc).paragraphs if p.text.strip())
            dst = os.path.join(TEXT_SI, C.name_for(doi, C.SI, ".txt", tool="docx",
                               part=None if idx < 1 else str(idx + 1)))
            os.makedirs(TEXT_SI, exist_ok=True)
            open(dst, "w", encoding="utf-8").write(txt)
            if len(txt) > 1500: written.append((dst, len(txt)))
        except Exception:
            pass
    return written

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dois", default="数据文件/_hold_si_todo.json")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--manifest", default="数据文件/_si_fetch.json")
    a = ap.parse_args()
    d = json.load(open(a.dois, encoding="utf-8"))
    dois = [x.get("doi") if isinstance(x, dict) else x for x in (d.get("rows", d) if isinstance(d, dict) else d)]
    dois = [x for x in dois if x]
    if a.limit: dois = dois[:a.limit]
    os.makedirs(RAW, exist_ok=True)
    man = json.load(open(a.manifest, encoding="utf-8")) if os.path.exists(a.manifest) else {}
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(L.PROF, channel="chrome", headless=False)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        if os.environ.get("POLYU_ID"):
            st, url = login_si(pg)
            print("login:", st, url)
        for i, doi in enumerate(dois, 1):
            if man.get(doi, {}).get("status") in ("fetched",):
                continue
            try:
                res = fetch_si(ctx, pg, doi)
            except Exception as ex:
                res = {"doi": doi, "status": "error", "err": str(ex)[:120]}
            # unzip any bundles and note pdf/docx paths for the extractor
            if res.get("status") == "fetched":
                rawdir = os.path.join(RAW, slug(doi))
                paths = [f for f, _ in res.get("files", [])] + unzip_into(rawdir)
                res["texts"] = do_extract(doi, paths)
            man[doi] = res
            json.dump(man, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("[%d/%d] %s -> %s (files=%d texts=%d)" % (
                i, len(dois), doi, res.get("status"),
                len(res.get("files", []) or []), len(res.get("texts", []) or [])))
        ctx.close()
    ok = sum(1 for v in man.values() if v.get("texts"))
    print("SI texts produced for:", ok, "/", len(dois))
    print("Next: re-run the evidence + independent-reader steps on the now-cached SI "
          "for the HOLD labels in 数据文件/_hold_auto.json")

if __name__ == "__main__":
    main()
