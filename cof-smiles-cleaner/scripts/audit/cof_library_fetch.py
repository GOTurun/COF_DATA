# -*- coding: utf-8 -*-
"""Download paywalled-but-subscribed papers by going THROUGH PolyU OneSearch
(Primo): search the DOI, take the record's own full-text publisher link (the
library's authenticated deep link, incl. the PII for Elsevier), open it in the
entitled session, then fetch the PDF. This is different from guessing proxy
hosts — we use the link the library itself provides."""
import os, re, json, sys, time, argparse
from urllib.parse import quote, unquote
from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
PROF = "数据文件/_wdl_profile_20261124b"
IDP = "idp.polyu.edu.hk"
PRIMO = "https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU&scope=ALL&tab=Everything&query=any,contains,"
EZ = "https://ezproxy.lb.polyu.edu.hk/login?url="
PDFHINT = re.compile(r"(articlepdf|/pdf(?:$|/|\?|\.)|pdfft|doi/suppl|\.pdf)", re.I)
NONPRIMO = lambda h: h.startswith("http") and "exlibrisgroup" not in h and "lb.polyu" not in h.split("/")[2] if "//" in h else False


def login(pg):
    pg.goto(PRIMO + quote('"covalent organic framework"'), timeout=45000, wait_until="commit")
    pg.wait_for_timeout(2500)
    if IDP in pg.url:
        pg.wait_for_selector("#username", timeout=15000)
        pg.fill("#username", os.environ["POLYU_ID"]); pg.fill("#password", os.environ["POLYU_PW"])
        pg.click("button:has-text('Login'), input[type=submit]"); pg.wait_for_timeout(12000)


def record_links(pg, doi):
    """open Primo search for the DOI, click into first result, harvest full-text publisher links."""
    pg.goto(PRIMO + quote('"%s"' % doi), timeout=45000, wait_until="commit")
    for _ in range(12):
        time.sleep(1.5)
        if re.search(r"Results|Didn.t find", pg.evaluate("()=>document.body.innerText") or "", re.I):
            break
    # click into the first record to expose the full-text/GetIt links
    link = pg.query_selector("prm-search-service .list-item a.u-link, .list-item prm-pn-fe-tab a.u-link, a.u-link")
    if link:
        try: link.click(timeout=8000); pg.wait_for_timeout(3500)
        except Exception: pass
    hrefs = pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href)")
    pub_links = [unquote(h) for h in hrefs if h.startswith("http") and "exlibrisgroup" not in h and "polyu" not in h]
    return pub_links


def construct_pdf_urls(url, doi):
    """From an article page URL, build the likely PDF endpoint per publisher."""
    u = (url or "") + " " + (doi or "")
    out = []
    m = re.search(r"sciencedirect\.com(/science/article/pii/)([A-Z0-9\-v]+)", url or "")
    if m:
        out.append("https:" if url.startswith("//") else "")
        out.append(re.sub(r"^", "", url.split("?")[0]) + "/pdf")   # .../pii/<PII>/pdf
        out.append(url.split("?")[0] + "/pdfft?isDTMRedir=true&download=true")
    if "pubs.rsc.org" in u or "doi.org/10.1039" in u or doi.startswith("10.1039"):
        base = url.split("/en/content/")[0] if "/en/content/" in (url or "") else None
        out.append((base or "https://pubs.rsc.org") + "/en/content/articlepdf/" + doi)
    if "link.springer" in u or doi.startswith("10.1007"):
        out.append((url.split("/article/")[0] if "/article/" in (url or "") else "https://link.springer.com") + "/content/pdf/" + doi + ".pdf")
    return [x for x in out if x]


def ez(u):
    """route a publisher URL through the logged-in PolyU EZproxy so the request
    carries the institutional entitled session (the whole point)."""
    return EZ + quote(u, safe="")

FULLTEXT = re.compile(r"(libkey\.io/.+full-text-file|browzine\.com/.+article|/full-text-file|articlepdf|/pdf(?:$|/|\?|\.)|pdfft|doi/suppl|\.pdf)", re.I)


def capture_pdf(ctx, pg, url, wait=16):
    """Navigate in the real (entitled, JS-running) browser and grab the first
    application/pdf response body, or a download, or a final .pdf URL."""
    box = {}

    def on_resp(resp):
        try:
            ct = (resp.headers.get("content-type") or "").lower()
            if "application/pdf" in ct and not box.get("bytes"):
                b = resp.body()
                if b[:4] == b"%PDF":
                    box["bytes"] = b; box["src"] = resp.url[:120]
        except Exception:
            pass
    def on_dl(d):
        if not box.get("bytes"):
            try:
                p = d.path(); data = open(p, "rb").read()
                if data[:4] == b"%PDF":
                    box["bytes"] = data; box["src"] = "download:" + d.url[:110]
            except Exception: pass
    pg.on("response", on_resp)
    for c in ctx.pages:
        c.on("download", on_dl)
    ctx.on("page", lambda np: np.on("download", on_dl))
    try:
        pg.goto(ez(url) if "ezproxy" not in url else url, timeout=45000, wait_until="domcontentloaded")
    except Exception:
        pass
    t0 = time.time()
    clicked = False
    while time.time() - t0 < wait and not box.get("bytes"):
        # once on the publisher article page, click the real Download-PDF control
        if not clicked and time.time() - t0 > 3:
            for sel in ["a[aria-label*='download pdf' i]", "a:has-text('Download PDF')",
                        "button:has-text('Download PDF')", "a:has-text('View PDF')",
                        "[data-testid*='pdf' i]", "a[href*='pdf']"]:
                try:
                    el = pg.query_selector(sel)
                    if el:
                        el.click(timeout=3000); clicked = True; break
                except Exception:
                    continue
        time.sleep(1)
    # last resort: current URL is a pdf
    if not box.get("bytes") and re.search(r"\.pdf|articlepdf|/pdf", pg.url, re.I):
        try:
            r = ctx.request.get(pg.url, timeout=30000)
            if r.body()[:4] == b"%PDF":
                box["bytes"] = r.body(); box["src"] = "final-url:" + pg.url[:110]
        except Exception:
            pass
    try: pg.remove_listener("response", on_resp)
    except Exception: pass
    return box.get("bytes"), box.get("src", "")


def try_pdf(ctx, pg, pub_links, doi):
    # PolyU's own entitled full-text links (LibKey / BrowZine) — navigate + sniff PDF
    ft = [u for u in pub_links if FULLTEXT.search(u)]
    for u in ft[:4]:
        body, src = capture_pdf(ctx, pg, u)
        if body:
            return ("fulltext", src[:110], body)
        # also try direct request in case it IS a pdf already
        try:
            r = ctx.request.get(u, timeout=40000)
            if r.status == 200 and r.body()[:4] == b"%PDF":
                return ("fulltext-direct", u[:110], r.body())
        except Exception:
            pass
    # fallback: construct publisher pdf paths, navigate via entitled session
    for u in construct_pdf_urls("", doi):
        body, src = capture_pdf(ctx, pg, u)
        if body:
            return ("constructed", src[:110], body)
    return ("no-pdf", (pg.url[:110] if pub_links else "no-publink"), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dois", default="数据文件/_manual97.json")
    ap.add_argument("--out", default="数据文件/_library_pdfs")
    ap.add_argument("--manifest", default="数据文件/_library_fetch.json")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    dois = json.load(open(a.dois, encoding="utf-8"))
    if a.limit: dois = dois[:a.limit]
    man = json.load(open(a.manifest, encoding="utf-8")) if os.path.exists(a.manifest) else {}
    done = {d for d, v in man.items() if v.get("status") == "ok"}
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(PROF, channel="chrome", headless=False,
                  user_agent=UA, accept_downloads=True, downloads_path=a.out)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        try: login(pg)
        except Exception as e: print("login failed", repr(e)[:120])
        ok = 0
        for d in dois:
            if d in done: continue
            rec = {}
            try:
                pl = record_links(pg, d)
                how, url, body = try_pdf(ctx, pg, pl, d)
                if body:
                    fn = os.path.join(a.out, d.replace("/", "_").replace(":", "") + "__main.pdf")
                    open(fn, "wb").write(body)
                    rec = {"status": "ok", "how": how, "url": url, "bytes": len(body)}
                    ok += 1
                else:
                    rec = {"status": "miss", "how": how, "detail": url, "pub_links": pl[:3]}
            except Exception as e:
                rec = {"status": "err", "detail": repr(e)[:120]}
            man[d] = rec
            json.dump(man, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("%-16s %s %s" % (d[:16], rec["status"], (rec.get("how") or rec.get("detail",""))[:60]))
            time.sleep(2)
        ctx.close()
    print("verdict_library_fetch: %d ok / %d tried" % (ok, len(dois)))


if __name__ == "__main__":
    main()
