# -*- coding: utf-8 -*-
"""PolyU OneSearch (Primo) webdriver tool: login once, search, extract DOIs,
optionally fetch the entitled PDF — one session for the whole chain.

Why this exists: the offline corpus scan and the Crossref/OpenAlex/EPMC title
tier answer "which paper we already hold makes this material", and both were
measured exhausted for the no-DOI rows. Primo/OneSearch is a different index
(JULAC central index incl. conferences) reachable only through the browser, so
a webdriver is the only channel. Measured: plain keyword search returned DOI
leads for 14% of no-DOI labels and surfaced on-disk matches the API tiers never
ranked (primo2/p162 waves -> 16 approved DB writes).

Login: Shibboleth IdP at idp.polyu.edu.hk (#username/#password, measured no
captcha/MFA). Credentials come ONLY from POLYU_ID/POLYU_PW env vars — nothing
here stores or echoes a password. The IdP answering "Unable to validate username
or password" STOPS the run (repeated failures lock the account).

Subcommands:
  search  --names a.json|b.txt [--limit N] [--mode plain|advanced]
          [--out leads.json] [--state state.json]
          plain:    query=any,contains,"<name>"
          advanced: query=title,contains,"<name>" & query=any,contains,COF
  fetch   --need need.json   (Wiley/ACS/Springer entitled PDF via ctx.request.get
          on the EZproxy-rewritten host; Elsevier needs PII, RSC has no stable
          path -> those stay manual)
  check   just verify the session is entitled (one test fetch)

Both search and fetch resume from their state/manifest files, so an interrupted
run continues where it stopped. Leads files are the input to noquote_evidence /
noquote_jobs (gate 1/2/reader), never written to the DB directly.
"""
import os, re, sys, json, time, argparse
from urllib.parse import quote, unquote
from playwright.sync_api import sync_playwright

EZ = "https://ezproxy.lb.polyu.edu.hk/login?url="
IDP = "idp.polyu.edu.hk"
BAD = "unable to validate"
READY = "ezproxy.lb.polyu.edu.hk"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
DOIRE = re.compile(r'10\.\d{4,9}/[^\s"\'<>\\]+')
# publisher -> entitled pdf path on the EZproxy-rewritten host (measured)
PDF_BY_PUB = {
    "ACS":      "https://pubs-acs-org.ezproxy.lb.polyu.edu.hk/doi/pdf/{doi}",
    "Wiley":    "https://onlinelibrary-wiley-com.ezproxy.lb.polyu.edu.hk/doi/pdfdirect/{doi}",
    "Springer": "https://link-springer-com.ezproxy.lb.polyu.edu.hk/content/pdf/{doi}.pdf",
}

def log(path, msg):
    open(path, "a", encoding="utf-8").write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))

def pub_of(doi):
    d = doi.lower()
    if d.startswith("10.1021"): return "ACS"
    if d.startswith("10.1002"): return "Wiley"
    if d.startswith("10.1007"): return "Springer"
    return ""

def clean_doi(raw):
    d = re.split(r"[?&#]", raw)[0].rstrip("/.").strip()
    return d if DOIRE.fullmatch(d) else ""

def open_session(p, creds, profile_dir, headful=False):
    """Login once through EZproxy; returns (ctx, pg, ok)."""
    pid, ppw = creds
    ctx = p.chromium.launch_persistent_context(
        profile_dir, channel="chrome", headless=not headful,
        user_agent=UA, accept_downloads=True, downloads_path=profile_dir)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto(EZ + quote("https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU", safe=""),
            timeout=45000, wait_until="commit")
    pg.wait_for_timeout(2500)
    if IDP in pg.url:
        try:
            pg.wait_for_selector("#username", timeout=15000)
            pg.fill("#username", pid); pg.fill("#password", ppw)
            pg.click("button:has-text('Login'), input[type=submit], button[type=submit]")
            pg.wait_for_timeout(10000)
        except Exception as e:
            return ctx, pg, False
    try:
        if BAD in pg.inner_text("body").lower():
            return ctx, pg, False
    except Exception:
        pass
    return ctx, pg, READY in pg.url

def primo_status(pg):
    try:
        return pg.evaluate("""()=>{
          const t=document.body.innerText;
          const m=t.match(/\\b(\\d+)\\s+Results?\\b/i)||t.match(/Didn.t find any results|No results|0 results/i);
          return (m&&(m[0]||m[1]))||'';
        }""")
    except Exception:
        return ""

def primo_extract(pg):
    recs = pg.evaluate("""()=>{
      const out=[];
      for (const r of document.querySelectorAll('prm-search-service .list-item, .list-item, prm-brief')){
        const t=(r.querySelector('prm-title-text .link, prm-title-text, .item-title')||{}).innerText||'';
        const doi=(r.innerHTML.match(/10\\.\\d{4,9}\\/[^"'<>\\s]+/)||[])[0]||'';
        if (t.trim()||doi) out.push({title:t.trim().split('\\n')[0].slice(0,180),doi});
        if (out.length>=10) break;
      }
      return out;
    }""")
    hrefs = pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href)")
    dois = set()
    for h in hrefs:
        try: hu = unquote(h)
        except Exception: hu = h
        for m in DOIRE.finditer(hu):
            d = clean_doi(m.group(0))
            if d: dois.add(d)
    return recs, sorted(dois)

def build_query(mode, name):
    n = quote('"%s"' % name)
    if mode == "advanced":
        # fielded: title must carry the label; COF context anywhere
        return ("https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU"
                "&mode=advanced&tab=Everything&scope=ALL"
                "&query=title,contains,%s&query=any,contains,%s" % (n, quote("covalent organic framework")))
    if mode == "synth":
        # NAME AND synthesis narrowed: for labels whose plain search drowns in
        # mentions, the co-occurrence with "synthesis" points at maker papers.
        return ("https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU"
                "&mode=advanced&tab=Everything&scope=ALL"
                "&query=any,contains,%s&query=any,contains,%s" % (n, quote("synthesis")))
    return ("https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU"
            "&scope=ALL&tab=Everything&query=any,contains,%s" % n)

def do_search(a):
    if not os.environ.get("POLYU_ID") or not os.environ.get("POLYU_PW"):
        print("verdict_onesearch: no POLYU_ID/POLYU_PW env"); return 2
    # names: json {"rows":[{idx,cof_name}]} / {"names":[...]} / one per line txt
    if a.names.endswith(".json"):
        d = json.load(open(a.names, encoding="utf-8"))
        if "rows" in d:
            pairs = [(int(r["idx"]), (r.get("cof_name") or "").split(" (")[0].strip()) for r in d["rows"]]
        else:
            pairs = [(0, n) for n in d.get("names", [])]
    else:
        pairs = [(0, l.strip()) for l in open(a.names, encoding="utf-8") if l.strip()]
    def skip(nm): return len(nm) < 5 or nm.lower() in ("cof", "con", "cofs")
    targets, seen = [], set()
    for i, nm in pairs:
        if not nm or skip(nm) or nm in seen: continue
        seen.add(nm); targets.append((i, nm))
    if a.limit: targets = targets[:a.limit]
    logf = a.out + ".log"
    log(logf, "search %d names mode=%s" % (len(targets), a.mode))
    leads = json.load(open(a.out, encoding="utf-8")) if os.path.exists(a.out) else {}
    done = set(json.load(open(a.state, encoding="utf-8"))) if os.path.exists(a.state) else set()
    with_hits = 0
    with sync_playwright() as p:
        ctx, pg, ok = open_session(p, (os.environ["POLYU_ID"], os.environ["POLYU_PW"]),
                                   a.profile, headful=a.headful)
        if not ok:
            print("verdict_onesearch_login: failed (finish MFA in the window or fix creds; run stopped to avoid lockout)")
            ctx.close(); return 4
        for k, (i, nm) in enumerate(targets, 1):
            if nm in done: continue
            try:
                pg.goto(build_query(a.mode, nm), timeout=45000, wait_until="commit")
                st = ""
                for _ in range(10):
                    time.sleep(1.5); st = primo_status(pg)
                    if st: break
                recs, dois = primo_extract(pg)
                leads[nm] = {"idx": i, "status": st, "titles": recs, "dois": dois[:10]}
                done.add(nm)
                if dois: with_hits += 1
                if k % 15 == 0 or k == len(targets):
                    json.dump(leads, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                    json.dump(sorted(done), open(a.state, "w", encoding="utf-8"), ensure_ascii=False)
                log(logf, "%d/%d %r %r dois=%d" % (k, len(targets), nm[:26], st[:14], len(dois)))
            except Exception as e:
                log(logf, "ERR %s %r" % (nm[:20], repr(e)[:80]))
        json.dump(leads, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(sorted(done), open(a.state, "w", encoding="utf-8"), ensure_ascii=False)
        ctx.close()
    log(logf, "DONE with-hits=%d/%d" % (with_hits, len(targets)))
    print("verdict_onesearch_search: %d/%d names returned DOI leads" % (with_hits, len(targets)))
    return 0

def do_fetch(a):
    if not os.environ.get("POLYU_ID") or not os.environ.get("POLYU_PW"):
        print("verdict_onesearch_fetch: no creds env"); return 2
    need = json.load(open(a.need, encoding="utf-8"))
    jobs = [(pub, e["doi"]) for pub in ("Wiley", "ACS", "Springer") for e in need.get(pub, [])]
    manifest = json.load(open(a.manifest, encoding="utf-8")) if os.path.exists(a.manifest) else {}
    done = {d for d, v in manifest.items() if v.get("status") == "ok"}
    ok_n = 0
    with sync_playwright() as p:
        ctx, pg, ok = open_session(p, (os.environ["POLYU_ID"], os.environ["POLYU_PW"]),
                                   a.profile, headful=a.headful)
        if not ok:
            print("verdict_onesearch_fetch_login: failed"); ctx.close(); return 4
        for pub, doi in jobs:
            if doi in done: continue
            fname = doi.replace("/", "_").replace(":", "") + "__main.pdf"
            fpath = os.path.join(a.downloads, fname)
            st, det = "fail", ""
            tpl = PDF_BY_PUB.get(pub)
            if tpl:
                try:
                    r = ctx.request.get(tpl.format(doi=doi), timeout=45000)
                    if r.status == 200 and r.body()[:5] == b"%PDF-":
                        open(fpath, "wb").write(r.body()); st = "ok"; det = "%d bytes" % os.path.getsize(fpath)
                    else:
                        det = "%d/%s" % (r.status, r.headers.get("content-type"))
                except Exception as e:
                    det = repr(e)[:80]
            else:
                det = "publisher has no entitled path (manual)"
            manifest[doi] = {"status": st, "pub": pub, "file": (fname if st == "ok" else None), "detail": det}
            json.dump(manifest, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            if st == "ok": ok_n += 1; done.add(doi)
            log(a.manifest + ".log", "%s %s %s" % (st.upper(), doi, det))
        ctx.close()
    print("verdict_onesearch_fetch: %d ok / %d jobs" % (ok_n, len(jobs)))
    return 0

def do_harvest(a):
    """Harvest the LATEST COF literature straight from PolyU OneSearch (Primo),
    not OpenAlex: advanced query COF AND synthesis, sortby=date so the newest
    (2026 + recent) come first, then page by offset collecting title+DOI cards."""
    if not os.environ.get("POLYU_ID") or not os.environ.get("POLYU_PW"):
        print("verdict_onesearch_harvest: no creds env"); return 2
    q = ('&query=any,contains,' + quote('"covalent organic framework"')
         + '&query=any,contains,' + quote(a.with_word))
    base = ("https://julac-hkpu.primo.exlibrisgroup.com/discovery/search?vid=852JULAC_HKPU:HKPU"
            "&scope=ALL&tab=Everything&mode=advanced&sortby=date&bulk=" + str(a.per_page) + q)
    logf = a.out + ".log"
    recs = []
    if os.path.exists(a.out):
        for line in open(a.out, encoding="utf-8"):
            if line.strip():
                recs.append(json.loads(line))
    log(logf, "harvest newest COF literature sortby=date, %d pages x %d" % (a.pages, a.per_page))
    with sync_playwright() as p:
        ctx, pg, ok = open_session(p, (os.environ["POLYU_ID"], os.environ["POLYU_PW"]),
                                   a.profile, headful=a.headful)
        if not ok:
            print("verdict_onesearch_harvest_login: failed"); ctx.close(); return 4
        got = 0
        with open(a.out, "a", encoding="utf-8") as f:
            for off in range(0, a.pages * a.per_page, a.per_page):
                try:
                    pg.goto(base + "&offset=%d&limit=%d" % (off, a.per_page),
                            timeout=45000, wait_until="commit")
                    st = ""
                    for _ in range(10):
                        time.sleep(1.5); st = primo_status(pg)
                        if st: break
                    cards = pg.evaluate("""()=>[...document.querySelectorAll('prm-search-service .list-item, .list-item, prm-brief')].map(el=>{
                        const t=(el.querySelector('prm-title-text .link, prm-title-text, .item-title')||{}).innerText||'';
                        const txt=(el.innerText||'').replace(/\\s+/g,' ').slice(0,600);
                        // per-card anchors ONLY (not global), and prefer hrefs that ARE the paper link
                        const hrefs=[...el.querySelectorAll('a[href*="doi.org"],a[href*="/discovery/record/"]')].map(a=>a.href);
                        return {title:t.trim().split('\\n')[0].slice(0,200), txt, hrefs};
                    })""")
                    newn = 0
                    for c in cards:
                        doi = ""
                        for h in c["hrefs"]:
                            hu = h.replace("%2F", "/")
                            m = re.search(r'10\.\d{4,9}/[^\s"\'<>\\]+', hu)
                            if m:
                                doi = clean_doi(m.group(0)); break
                        if not doi and c["title"]:
                            # fall back to DOI printed in the card's own visible text
                            m = re.search(r'10\.\d{4,9}/[^\s"\'<>\\]+', c["txt"])
                            if m:
                                doi = clean_doi(m.group(0))
                        if not c["title"] and not doi:
                            continue
                        f.write(json.dumps({"doi": doi, "title": c["title"], "snippet": c["txt"]},
                                           ensure_ascii=False) + "\n")
                        got += 1; newn += 1
                    f.flush()
                    log(logf, "offset %d status=%r cards=%d new=%d total=%d" % (off, st[:12], len(cards), newn, got))
                    if not cards: break
                except Exception as e:
                    log(logf, "ERR offset %d %r" % (off, repr(e)[:80]))
                time.sleep(a.sleep)
        ctx.close()
    print("verdict_onesearch_harvest: wrote %d records -> %s" % (got, a.out))
    return 0

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("--names", required=True)
    s.add_argument("--out", default="数据文件/_onesearch_leads.json")
    s.add_argument("--state", default="数据文件/_onesearch_state.json")
    s.add_argument("--mode", choices=["plain", "advanced", "synth"], default="plain")
    s.add_argument("--limit", type=int, default=0)
    s.add_argument("--profile", default="数据文件/_onesearch_profile")
    s.add_argument("--headful", action="store_true")
    h = sub.add_parser("harvest")
    h.add_argument("--out", default="数据文件/_primo_harvest.jsonl")
    h.add_argument("--pages", type=int, default=30)
    h.add_argument("--per-page", type=int, default=20)
    h.add_argument("--with-word", default="synthesis")
    h.add_argument("--sleep", type=float, default=2.0)
    h.add_argument("--profile", default="数据文件/_onesearch_profile")
    h.add_argument("--headful", action="store_true")
    f = sub.add_parser("fetch")
    f.add_argument("--need", required=True)
    f.add_argument("--downloads", default="数据文件/_onesearch_pdfs")
    f.add_argument("--manifest", default="数据文件/_onesearch_fetch_manifest.json")
    f.add_argument("--profile", default="数据文件/_onesearch_profile")
    f.add_argument("--headful", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--profile", default="数据文件/_onesearch_profile")
    c.add_argument("--headful", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.downloads if hasattr(a, "downloads") else ".", exist_ok=True)
    if a.cmd == "search": return do_search(a)
    if a.cmd == "harvest": return do_harvest(a)
    if a.cmd == "fetch": return do_fetch(a)
    if a.cmd == "check":
        with sync_playwright() as p:
            ctx, pg, ok = open_session(p, (os.environ.get("POLYU_ID", ""), os.environ.get("POLYU_PW", "")),
                                       a.profile, headful=a.headful)
            print("verdict_onesearch_check: entitled=%s url=%s" % (ok, pg.url[:90]))
            ctx.close(); return 0 if ok else 3

if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback
        print("FATAL\n" + traceback.format_exc()); sys.exit(1)
