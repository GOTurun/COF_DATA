# -*- coding: utf-8 -*-
"""
polyu_browser_download.py - Playwright-driven EZproxy login + PDF batch
download for DOIs blocked behind publisher paywalls.

Why a real browser: the PolyU Shibboleth IdP flow rejects bare-HTTP POSTs
(JSESSIONID/JS checks); driving chromium lets the SAML auto-submit forms,
JS redirects and consent pages complete exactly as a human click-through
would. After login, the SAME browser context downloads each DOI's landing
page through EZproxy, scrapes rendered DOM for the publisher PDF endpoint
(meta citation_pdf_url or <a> pdf links), and fetches it with
context.request (shares session cookies). Every byte payload is checked
for the %PDF- magic before saving.

Inputs:
  ezproxy_credentials.json   {"polyu": {"uid": ..., "pin": ...}}
  papers/manifest.json       DOIs with status != ok are (re)tried
  doi_map.json               the DOI universe

Outputs:
  papers/<safe-doi>.pdf      validated PDFs
  papers/manifest.json       status updated per DOI (tier=ezproxy-polyu)

Run:
  python polyu_browser_download.py [--limit N] [--headed]
"""
import json
import os
import re
import sys
import time
import urllib.parse

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

import ezproxy_dl as ez  # credentials loader + safe-name helper below
from download_papers import safe_name, is_pdf, OUT_DIR, MANIFEST, load_manifest, save_manifest

EZ_ENTRY = 'https://login.ezproxy.lb.polyu.edu.hk/login?url=https://doi.org/%s'
PROBE_DOI = '10.1021/ja206846p'
PDF_HREF = re.compile(r'pdf', re.I)
PDF_URL_OK = re.compile(
    r'(/doi/(?:e?pdf|pdfdirect|full-xml)/10\.|articlepdf|/content/pdf/10\.|'
    r'/articles/[^"\s]+\.pdf|/pdfft|\.pdf($|\?))', re.I)


def log(msg):
    print('  ' + msg, flush=True)


def login(page, uid, pin, timeout=45000):
    """Full click-through: EZproxy entry -> SAML auto-post -> IdP form ->
    submit -> (consent?) -> publisher page. Returns True if we end up on a
    page that is NOT the IdP login form."""
    page.goto(EZ_ENTRY % PROBE_DOI, timeout=timeout)
    # EZproxy page auto-submits the SAML form via JS; wait for the IdP form
    page.wait_for_selector('#username', timeout=timeout)
    page.fill('#username', uid)
    page.fill('#password', pin)
    # click like a human (not JS .submit()): Shibboleth tracks the event
    page.click('#username')          # focus first, like a real user
    page.press('#password', 'Enter') # enter key inside password field
    try:
        page.wait_for_load_state('networkidle', timeout=timeout)
    except PWTimeout:
        pass
    # possible attribute-release consent page: click the first accept-ish
    for sel in ('input[type=submit][value*="ccept"]',
                'button:has-text("Accept")', 'button:has-text("同意")',
                'input[type=submit]'):
        if page.url.find('idp.polyu.edu.hk') < 0:
            break
        try:
            if page.query_selector('form') and page.query_selector(sel):
                # only click consent when the login form is gone
                if not page.query_selector('#username'):
                    page.click(sel, timeout=3000)
                    page.wait_for_load_state('networkidle', timeout=15000)
                    break
        except Exception:
            break
    still_login = bool(page.query_selector('#username'))
    if still_login:
        # surface any on-page error message for diagnosis
        err = page.evaluate(
            "() => Array.from(document.querySelectorAll("
            "'.form-element-wrapper, .error, .alert, [class*=error]'))"
            ".map(e => e.textContent.trim()).filter(Boolean).slice(0,3)")
        log('still on IdP login form; page notes: %s' % (err or 'none'))
    return not still_login


def find_pdf_urls(page):
    """Rendered-DOM scrape: citation_pdf_url meta + pdf-looking anchors."""
    urls = []
    try:
        meta = page.get_attribute('meta[name="citation_pdf_url"]', 'content')
        if meta:
            urls.append(urllib.parse.urljoin(page.url, meta))
    except Exception:
        pass
    try:
        hrefs = page.eval_on_selector_all(
            'a[href]', "els => els.map(e => e.getAttribute('href'))")
        for h in hrefs or []:
            if h and PDF_URL_OK.search(h):
                full = urllib.parse.urljoin(page.url, h)
                if full not in urls:
                    urls.append(full)
    except Exception:
        pass
    return urls


def download_one(context, page, doi, manifest, pace=2.0):
    """One DOI through EZproxy; returns 'ok' or None (manifest updated)."""
    try:
        page.goto(EZ_ENTRY % doi, timeout=45000)
        page.wait_for_load_state('domcontentloaded', timeout=45000)
        try:
            page.wait_for_load_state('networkidle', timeout=15000)
        except PWTimeout:
            pass
    except Exception as e:
        manifest.setdefault(doi, {'status': 'error', 'tier': 'ezproxy-polyu',
                                  'why': 'goto: %s' % str(e)[:80]})
        return None
    # direct-PDF redirect case
    try:
        head = context.request.get(page.url).body()[:5]
    except Exception:
        head = b''
    if head == b'%PDF-':
        pdf = context.request.get(page.url).body()
        path = os.path.join(OUT_DIR, safe_name(doi) + '.pdf')
        with open(path, 'wb') as f:
            f.write(pdf)
        manifest[doi] = {'status': 'ok', 'tier': 'ezproxy-polyu',
                         'file': path, 'bytes': len(pdf),
                         'url': 'direct-redirect'}
        return 'ok'
    links = find_pdf_urls(page)
    for u in links[:6]:
        try:
            resp = context.request.get(u, timeout=45000)
            body = resp.body()
        except Exception:
            continue
        if body[:5] == b'%PDF-':
            path = os.path.join(OUT_DIR, safe_name(doi) + '.pdf')
            with open(path, 'wb') as f:
                f.write(body)
            manifest[doi] = {'status': 'ok', 'tier': 'ezproxy-polyu',
                             'file': path, 'bytes': len(body), 'url': u}
            return 'ok'
        time.sleep(pace)
    why = ('no pdf link on %s (%d tried)'
           % (urllib.parse.urlparse(page.url).netloc, len(links)))
    manifest.setdefault(doi, {'status': 'blocked', 'tier': 'ezproxy-polyu',
                              'why': why})
    return None


def main():
    limit = None
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    headed = '--headed' in sys.argv

    uid, pin = ez.load_credentials('polyu')
    if not uid or not pin:
        print('no polyu credentials in ezproxy_credentials.json')
        return

    m = json.load(open('doi_map.json', encoding='utf-8'))
    dois = sorted(set(v['doi'] for v in m.values() if v.get('doi')))
    manifest = load_manifest()
    todo = [d for d in dois if manifest.get(d, {}).get('status') != 'ok']
    if limit:
        todo = todo[:limit]
    print('DOIs to try via PolyU EZproxy: %d (of %d total)'
          % (len(todo), len(dois)))
    if not todo:
        return
    os.makedirs(OUT_DIR, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                       'AppleWebKit/537.36 (KHTML, like Gecko) '
                       'Chrome/131.0.0.0 Safari/537.36',
            accept_downloads=True)
        page = context.new_page()
        ok = login(page, uid, pin)
        print('login:', 'OK' if ok else 'FAILED', '| url:', page.url[:100])
        if not ok:
            page.screenshot(path='polyu_login_debug.png')
            print('screenshot -> polyu_login_debug.png')
            browser.close()
            return
        done = 0
        for i, doi in enumerate(todo):
            r = download_one(context, page, doi, manifest)
            done += (r == 'ok')
            if (i + 1) % 10 == 0 or i == len(todo) - 1:
                save_manifest(manifest)
                print('  %d/%d tried, %d downloaded'
                      % (i + 1, len(todo), done))
            time.sleep(2)
        save_manifest(manifest)
        print('done: %d/%d papers downloaded via PolyU EZproxy'
              % (done, len(todo)))
        browser.close()


if __name__ == '__main__':
    main()
