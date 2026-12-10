# -*- coding: utf-8 -*-
# Fetch BODY PDFs for A2-lead candidate DOIs via the PolyU entitled session
# (reuse cof_si_fetch login_si / ez_host), then extract text into text_body so the
# reader/maker gate can confirm and DOI-fill the no-DOI rows. Resumable via manifest.
import os, re, sys, json, glob, argparse, time
sys.path.insert(0, "工作_si_main")
from playwright.sync_api import sync_playwright
import cof_library_fetch as L
import cof_si_fetch as S
import extract_body_text as E
import cofnames as C

def slug(d): return d.replace("/", "_").replace(":", "")
def body_url(doi):
    if doi.startswith("10.1002/"): return "https://onlinelibrary.wiley.com/doi/pdf/10.1002/" + doi.split("10.1002/")[1]
    if doi.startswith("10.1021/"): return "https://pubs.acs.org/doi/pdf/" + doi + "?download=true"
    if doi.startswith("10.1007/"): return "https://link.springer.com/content/pdf/" + doi + ".pdf"
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--need", default="数据文件/_a2_fetchneed.json")
    ap.add_argument("--manifest", default="数据文件/_a2_body.json")
    a = ap.parse_args()
    need = json.load(open(a.need, encoding="utf-8"))
    dois = [e["doi"] for k in need for e in need[k]]
    os.makedirs(r'数据文件/_a2_rawpdf', exist_ok=True)
    man = json.load(open(a.manifest, encoding="utf-8")) if os.path.exists(a.manifest) else {}
    done = {d for d, v in man.items() if v.get("status") in ("ok", "cached")}
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(L.PROF, channel="chrome", headless=False, user_agent=L.UA)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        st, url = S.login_si(pg); print("login:", st)
        for doi in dois:
            if doi in done: continue
            stem = slug(doi)
            existing = glob.glob(r'工作_si_main/text_body/%s__main*' % stem) + glob.glob(r'_repo/cof-smiles-cleaner/paper_text/**/%s__main*' % stem, recursive=True)
            if existing:
                man[doi] = {"status": "cached"}; continue
            bu = body_url(doi)
            if not bu: man[doi] = {"status": "no-url"}; continue
            got = None
            for cand in (S.ez_host(bu), bu):
                try:
                    r = ctx.request.get(cand, timeout=60000)
                    if r.status == 200 and r.body()[:4] == b"%PDF": got = r.body(); break
                except Exception: pass
            if not got:
                man[doi] = {"status": "fail"}; json.dump(man, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print("FAIL", doi[:24]); continue
            pdf = os.path.join(r'数据文件/_a2_rawpdf', stem + "__main.pdf"); open(pdf, "wb").write(got)
            try:
                dst = os.path.join(r'工作_si_main/text_body', C.name_for(doi, C.MAIN, ".txt", tool="mu"))
                n = E.extract(pdf, dst); man[doi] = {"status": "ok", "bytes": len(got), "text": n}
            except Exception as e:
                man[doi] = {"status": "extract-err", "err": repr(e)[:80]}
            json.dump(man, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("ok", doi[:24], man[doi].get("text"))
        ctx.close()
    ok = sum(1 for v in man.values() if v.get("status") in ("ok", "cached"))
    print("verdict_a2_body: %d ok/cached / %d tried" % (ok, len(dois)))

if __name__ == "__main__":
    main()
