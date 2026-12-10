# -*- coding: utf-8 -*-
"""
ezproxy_direct_pdf.py - v2 PolyU EZproxy downloader with publisher-specific
DIRECT pdf URLs, replacing the landing-page DOM scrape that failed on the
new ScienceDirect / Wiley Cloudflare pages.

Why: polyu_browser_download.py navigates to doi.org and scrapes rendered
DOM for pdf links. ScienceDirect now renders behind heavy JS + entitlement
checks (no citation_pdf_url), and Wiley's pdf endpoint 403s the
APIRequestContext TLS fingerprint. A real page.goto to the direct pdf URL
passes both, and Chromium raises a download we capture.

Per-publisher direct URLs (ezproxy-rewritten host form):
  Wiley  10.1002/10.1111  /doi/pdfdirect/{doi}?download=true
  Elsev. 10.1016          /science/article/pii/{PII}/pdfft?isDTMRedir=true&download=true
                           (PII from Crossref alternative-id)
  T&F    10.1080          /doi/epdf/{doi}?download=true
  Spring 10.1007          /content/pdf/{doi}.pdf
  Nature 10.1038          /articles/{suffix}.pdf
  AIP    10.1063          /doi/pdf/{doi}?download=true
  RSC    10.1039          landing + citation_pdf_url (no direct pattern)
  others                   landing + scrape + click fallback

Input:  ezproxy_credentials.json {"polyu": {uid, pin}}
        papers/manifest.json, blocked_meta.json (Crossref enrichment)
Output: papers/<safe-doi>.pdf + manifest (tier=ezproxy-direct)

Run:  python ezproxy_direct_pdf.py [--limit N] [--headed]
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

import ezproxy_dl as ez
from download_papers import safe_name, OUT_DIR, MANIFEST, load_manifest, save_manifest
from polyu_browser_download import login, find_pdf_urls, EZ_ENTRY

EZ = '.ezproxy.lb.polyu.edu.hk'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')


def ezurl(host, path):
    return f"https://{host.replace('.', '-')}{EZ}{path}"


def enrich_pii(meta, blocked_dois):
    """Fetch Elsevier PII (Crossref alternative-id) for 10.1016 DOIs."""
    need = [d for d in blocked_dois
            if d.startswith('10.1016/') and not meta.get(d, {}).get('pii')]
    if not need:
        return meta
    print(f'PII enrichment for {len(need)} Elsevier DOIs ...', flush=True)
    for i, doi in enumerate(need):
        try:
            req = urllib.request.Request(
                'https://api.crossref.org/works/' + urllib.parse.quote(doi),
                headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=15) as r:
                m = json.loads(r.read())['message']
            alt = m.get('alternative-id') or []
            e = meta.setdefault(doi, {})
            e['pii'] = alt[0] if alt else None
            e.setdefault('journal', (m.get('container-title') or [''])[0])
            if (i + 1) % 15 == 0:
                json.dump(meta, open('blocked_meta.json', 'w',
                                     encoding='utf-8'), ensure_ascii=False, indent=1)
                print(f'  pii {i+1}/{len(need)}', flush=True)
            time.sleep(0.25)
        except Exception as e:
            meta.setdefault(doi, {})['pii'] = None
    json.dump(meta, open('blocked_meta.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return meta


def direct_urls(doi, meta):
    """Publisher-specific candidate direct-pdf URLs (ezproxy form).
    NOTE: Elsevier is intentionally absent - ScienceDirect requires the
    md5-signed pdfft href from the article page (see try_sd)."""
    urls = []
    if doi.startswith(('10.1002/', '10.1111/')):
        urls.append(ezurl('onlinelibrary.wiley.com',
                          f'/doi/pdfdirect/{doi}?download=true'))
        urls.append(ezurl('onlinelibrary.wiley.com', f'/doi/epdf/{doi}'))
    elif doi.startswith('10.1080/'):
        urls.append(ezurl('www.tandfonline.com',
                          f'/doi/epdf/{doi}?download=true'))
        urls.append(ezurl('www.tandfonline.com', f'/doi/pdf/{doi}'))
    elif doi.startswith('10.1007/'):
        urls.append(ezurl('link.springer.com', f'/content/pdf/{doi}.pdf'))
    elif doi.startswith('10.1038/'):
        urls.append(ezurl('www.nature.com', f'/articles/{doi.split("/", 1)[1]}.pdf'))
    elif doi.startswith('10.1063/'):
        urls.append(ezurl('pubs.aip.org', f'/doi/pdf/{doi}?download=true'))
    return urls


def try_sd(page, manifest, doi, pii):
    """ScienceDirect: open the article page, take the md5-signed pdfft
    href for THIS pii (unsigned /pdfft?isDTMRedir URLs get 403), and
    download it."""
    if not pii:
        return False
    article = ezurl('www.sciencedirect.com', f'/science/article/pii/{pii}')
    try:
        r = page.goto(article, timeout=60000, wait_until='domcontentloaded')
        if not r or r.status >= 400:
            print(f'    (sd: article page HTTP {r.status if r else "None"})',
                  flush=True)
            return False
        page.wait_for_timeout(3000)
        href = page.evaluate("""(pii) => {
            const as = [...document.querySelectorAll('a[href*="/pdfft"]')];
            const mine = as.filter(a => a.href.includes(pii));
            const main = mine.find(a => a.href.includes('-main.pdf'))
                      || mine[0];
            return main ? main.href : null;
        }""", pii)
        if not href:
            print(f'    (sd: no pdfft href on page)', flush=True)
            return False
        data = grab(page, lambda: page.goto(href, timeout=60000))
        if data:
            save_pdf(manifest, doi, data, 'ezproxy-sd-signed', href)
            return True
        # inline-rendered pdf fallback
        data = grab_response(page, lambda: page.goto(href, timeout=60000),
                             'content-type:pdf')
        if data:
            save_pdf(manifest, doi, data, 'ezproxy-sd-signed', href)
            return True
    except Exception as e:
        print(f'    (sd err: {str(e)[:60]})', flush=True)
    return False


def grab_response(page, trigger, match, timeout=60000):
    """Capture the network RESPONSE body of an application/pdf response
    (handles inline-rendered PDFs where no download event fires)."""
    try:
        pred = (lambda r: r.headers.get('content-type', '').startswith(
            'application/pdf')) if match == 'content-type:pdf' \
            else (lambda r: match in r.url)
        with page.expect_response(pred, timeout=timeout) as resp_info:
            try:
                trigger()
            except Exception:
                pass
        data = resp_info.value.body()
        return data if data[:5] == b'%PDF-' else None
    except PWTimeout:
        return None
    except Exception as e:
        print(f'    (resp: {str(e)[:60]})', flush=True)
        return None


def grab(page, trigger, timeout=45000):
    """Trigger a navigation/click and capture the download; None on fail.
    goto() raises 'Download is starting' when Chromium turns a PDF into a
    download - swallow it INSIDE the with block so dl_info.value resolves."""
    try:
        with page.expect_download(timeout=timeout) as dl_info:
            try:
                trigger()
            except Exception:
                pass                    # 'Download is starting' is fine
        d = dl_info.value
        d.save_as('_tmp_dl.pdf')
        with open('_tmp_dl.pdf', 'rb') as f:
            data = f.read()
        return data if data[:5] == b'%PDF-' else None
    except PWTimeout:
        return None
    except Exception as e:
        print(f'    (dl: {str(e)[:60]})', flush=True)
        return None


def save_pdf(manifest, doi, data, tier, url):
    path = os.path.join(OUT_DIR, safe_name(doi) + '.pdf')
    with open(path, 'wb') as f:
        f.write(data)
    manifest[doi] = {'status': 'ok', 'tier': tier, 'file': path,
                     'bytes': len(data), 'url': url}
    print(f'  OK {doi} ({len(data)//1024} KB)', flush=True)


def try_one(context, page, doi, manifest, meta):
    # 0) Elsevier: md5-signed pdfft link from the article page
    if doi.startswith('10.1016/'):
        if try_sd(page, manifest, doi, meta.get(doi, {}).get('pii')):
            return True
    # 1) direct publisher URLs via real navigation
    for u in direct_urls(doi, meta):
        data = grab(page, lambda u=u: page.goto(u, timeout=40000))
        if data:
            save_pdf(manifest, doi, data, 'ezproxy-direct', u)
            return True
        data = grab_response(page, lambda u=u: page.goto(u, timeout=40000),
                             'content-type:pdf')
        if data:
            save_pdf(manifest, doi, data, 'ezproxy-direct', u)
            return True
    # 2) landing page: ezproxy-wrapped doi.org, then scrape / click PDF
    try:
        page.goto(EZ_ENTRY % doi, timeout=45000, wait_until='domcontentloaded')
        try:
            page.wait_for_load_state('networkidle', timeout=12000)
        except PWTimeout:
            pass
        # click an explicit Download-PDF-ish control first (SD/T&F/Wiley)
        for sel in ('a:has-text("Download PDF")',
                    'button:has-text("Download PDF")',
                    'a:has-text("PDF")', 'a[href*="pdfft"]',
                    'a[href*="pdfdirect"]', 'a[href*="/pdf"]'):
            el = page.query_selector(sel)
            if el:
                data = grab(page, lambda el=el: el.click(), timeout=30000)
                if data:
                    save_pdf(manifest, doi, data, 'ezproxy-click', sel)
                    return True
        # scraped hrefs through the real browser (not APIRequestContext)
        for u in find_pdf_urls(page)[:4]:
            data = grab(page, lambda u=u: page.goto(u, timeout=40000))
            if data:
                save_pdf(manifest, doi, data, 'ezproxy-scrape', u)
                return True
    except Exception as e:
        print(f'    (landing err: {str(e)[:60]})', flush=True)
    manifest[doi] = {'status': 'blocked', 'tier': 'ezproxy-direct',
                     'why': 'direct+click+scrape all failed'}
    return False


def main():
    limit = None
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    headed = '--headed' in sys.argv

    uid, pin = ez.load_credentials('polyu')
    if not uid or not pin:
        print('no polyu credentials')
        return

    manifest = load_manifest()
    meta = json.load(open('blocked_meta.json', encoding='utf-8'))
    todo = sorted(d for d, i in manifest.items()
                  if i.get('status') != 'ok' and d in meta)
    if limit:
        todo = todo[:limit]
    print(f'ezproxy-direct targets: {len(todo)}', flush=True)
    if not todo:
        return
    meta = enrich_pii(meta, todo)

    os.makedirs(OUT_DIR, exist_ok=True)
    ok = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=not headed,
            args=['--disable-blink-features=AutomationControlled'])
        context = browser.new_context(user_agent=UA, accept_downloads=True)
        page = context.new_page()
        if not login(page, uid, pin):
            print('login FAILED')
            browser.close()
            return
        print('login OK |', page.url[:90], flush=True)

        for i, doi in enumerate(todo):
            print(f'[{i+1}/{len(todo)}] {doi}', flush=True)
            try:
                if try_one(context, page, doi, manifest, meta):
                    ok += 1
            except Exception as e:
                print(f'    (err: {str(e)[:70]})', flush=True)
                try:                       # recover a closed window
                    _ = page.url
                except Exception:
                    context = browser.new_context(user_agent=UA,
                                                  accept_downloads=True)
                    page = context.new_page()
                    login(page, uid, pin)
            if (i + 1) % 10 == 0 or i == len(todo) - 1:
                save_manifest(manifest)
                print(f'  progress: {ok}/{i+1}', flush=True)
            time.sleep(1.5)
        save_manifest(manifest)
        print(f'done: {ok}/{len(todo)} downloaded', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
