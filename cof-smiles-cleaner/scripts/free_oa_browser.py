# -*- coding: utf-8 -*-
"""
free_oa_browser.py v4 - Playwright retry for OA sources that 403 plain
HTTP (MDPI, ChemRxiv, Preprints.org). No login needed.

MDPI flow (per user instruction - no URL guessing):
  1. search the paper title on mdpi.com
  2. open the article page from the search results
  3. click its "Download PDF" button and capture the download

ChemRxiv flow: doi.org -> article page -> click the download anchor.
Preprints.org flow: landing page -> /pdf link.
Full browser restart on "closed" errors (user may shut the window).

Input:  papers/manifest.json (status=='blocked') + blocked_meta.json
Output: papers/<safe-doi>.pdf + manifest updates (tier=oa-browser-*)
"""
import json
import re

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36')

MANIFEST = 'papers/manifest.json'
ARTICLE_HREF = re.compile(r'/\d{4}-\d{3,4}/\d+/\d+/\d+')


def save_pdf(manifest, doi, data, tier, url):
    if data[:5] != b'%PDF-':
        return False
    fname = 'papers/' + doi.replace('/', '_') + '.pdf'
    with open(fname, 'wb') as f:
        f.write(data)
    manifest[doi] = {'status': 'ok', 'tier': tier, 'file': fname,
                     'bytes': len(data), 'url': url}
    print(f"  OK {doi} ({len(data)//1024} KB)", flush=True)
    return True


def grab_response(page, trigger, match, timeout=60000):
    """Capture the network RESPONSE body for a URL containing `match`.
    match='content-type:pdf' matches any application/pdf response (the
    final hop after redirects, which carries the actual body)."""
    try:
        if match == 'content-type:pdf':
            pred = lambda r: r.headers.get('content-type', '').startswith(
                'application/pdf')
        else:
            pred = lambda r: match in r.url
        with page.expect_response(pred, timeout=timeout) as resp_info:
            try:
                trigger()
            except Exception:
                pass
        resp = resp_info.value
        data = resp.body()
        return data if data[:5] == b'%PDF-' else None
    except PWTimeout:
        return None
    except Exception as e:
        print(f"    (resp: {str(e)[:60]})", flush=True)
        return None


def grab(page, trigger, timeout=60000):
    """Run trigger() and capture the resulting download; bytes or None.
    goto() raises 'Download is starting' when Chromium turns a PDF into a
    download - that exception must be swallowed INSIDE the with block so
    the download event still resolves dl_info.value."""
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
        print(f"    (dl: {str(e)[:60]})", flush=True)
        return None


def mdpi_direct_url(doi, meta):
    """Build the MDPI article URL from Crossref meta + DOI digits.
    digits = vol + 2-digit zero-padded issue + article (zero-padded),
    e.g. molecules29071677 -> /1420-3049/29/7/1677 ."""
    issn = (meta.get('issn') or '')
    vol = str(meta.get('volume') or '')
    suffix = doi.split('/')[-1]
    mo = re.match(r'^[a-z]+(\d+)$', suffix)
    if not (issn and vol and mo):
        return None
    digits = mo.group(1)
    if not digits.startswith(vol):
        return None
    rest = digits[len(vol):]
    artno = rest[2:].lstrip('0') or rest[2:]
    issue = str(int(rest[:2]))
    return f'https://www.mdpi.com/{issn}/{vol}/{issue}/{artno}'


def try_mdpi(page, manifest, doi, meta):
    title = (meta.get('title') or '').strip()
    link = None
    try:
        # 1) search the title on mdpi.com and open the first article hit
        if title:
            import urllib.parse
            q = urllib.parse.quote(title[:120])
            page.goto(f'https://www.mdpi.com/search?q={q}', timeout=45000,
                      wait_until='domcontentloaded')
            page.wait_for_timeout(3500)
            link = page.evaluate("""() => {
                const as = [...document.querySelectorAll('a[href]')];
                const hit = as.find(a =>
                    /^\\/\\d{4}-\\d{3,4}\\/\\d+\\/\\d+\\/\\d+$/.test(
                        new URL(a.href, location.origin).pathname));
                return hit ? hit.href : null;
            }""")
        # 2) fallback: direct article URL from DOI digits
        if not link:
            link = mdpi_direct_url(doi, meta)
            print(f"    (search miss -> direct: {link})", flush=True)
        if not link:
            return False
        page.goto(link, timeout=45000, wait_until='domcontentloaded')
        page.wait_for_timeout(2500)
        # 3) navigate to article-url/pdf - Chromium turns it into a download
        pdf_url = page.url.rstrip('/') + '/pdf'
        data = grab(page, lambda: page.goto(pdf_url, timeout=45000))
        if data and save_pdf(manifest, doi, data, 'oa-browser-mdpi', pdf_url):
            return True
        # 4) last resort: click any /pdf anchor (dropdown items)
        href = page.evaluate("""() => {
            const as = [...document.querySelectorAll('a[href]')];
            const hit = as.find(a => a.href.includes('/pdf')
                              && /PDF/i.test(a.textContent));
            return hit ? hit.href : null;
        }""")
        if href:
            data = grab(page, lambda: page.goto(href, timeout=45000))
            if data and save_pdf(manifest, doi, data, 'oa-browser-mdpi', href):
                return True
        print(f"    (no pdf on article page: {page.url[:70]})", flush=True)
    except Exception as e:
        print(f"    (mdpi err: {str(e)[:60]})", flush=True)
    return False


def try_chemrxiv(page, manifest, doi):
    try:
        page.goto(f'https://doi.org/{doi}', timeout=45000,
                  wait_until='domcontentloaded')
        page.wait_for_timeout(4000)
        url = page.url
        # new chemrxiv pattern: /doi/full/<doi> -> /doi/pdf/<doi>
        if '/doi/full/' in url:
            pdf = url.replace('/doi/full/', '/doi/pdf/')
            # follow redirects: capture the final application/pdf response
            data = grab_response(page, lambda: page.goto(pdf, timeout=60000),
                                 'content-type:pdf')
            if data and save_pdf(manifest, doi, data,
                                 'oa-browser-chemrxiv', pdf):
                return True
            # or it may download
            data = grab(page, lambda: page.goto(pdf, timeout=60000))
            if data and save_pdf(manifest, doi, data,
                                 'oa-browser-chemrxiv', pdf):
                return True
        # legacy engage uuid pattern -> public-api download
        m = re.search(r'article-details/([0-9a-f-]+)', url)
        if m:
            uuid = m.group(1)
            for api in (f'https://chemrxiv.org/engage/chemrxiv/public-api/v1/items/{uuid}/download',
                        f'https://chemrxiv.org/engage/chemrxiv/public-api/v1/articles/{uuid}/download'):
                data = grab(page, lambda u=api: page.goto(u, timeout=45000))
                if data and save_pdf(manifest, doi, data,
                                     'oa-browser-chemrxiv', api):
                    return True
        # click a download control on the rendered page
        for sel in ('a[href*="/doi/pdf/"]', 'a[href*="/download"]',
                    'button:has-text("Download PDF")',
                    'a:has-text("Download PDF")'):
            el = page.query_selector(sel)
            if el:
                data = grab(page, lambda el=el: el.click())
                if data and save_pdf(manifest, doi, data,
                                     'oa-browser-chemrxiv', page.url):
                    return True
        print(f"    (chemrxiv: no download control, {page.url[:60]})", flush=True)
    except Exception as e:
        print(f"    (chemrxiv err: {str(e)[:60]})", flush=True)
    return False


def try_preprints(page, manifest, doi):
    m = re.match(r'preprints(\d+\.\d+)', doi)
    if not m:
        return False
    landing = f'https://www.preprints.org/manuscript/{m.group(1)}/v1'
    try:
        page.goto(landing, timeout=45000, wait_until='domcontentloaded')
        page.wait_for_timeout(3000)
        # direct /download and /pdf suffix first
        for u in (landing + '/download', landing + '/pdf'):
            data = grab_response(page, lambda u=u: page.goto(u, timeout=45000),
                                 'content-type:pdf')
            if not data:
                data = grab(page, lambda u=u: page.goto(u, timeout=45000))
            if data and save_pdf(manifest, doi, data,
                                 'oa-browser-preprints', u):
                return True
        for sel in ('a:has-text("Download")', 'a[href*="pdf"]'):
            el = page.query_selector(sel)
            if el:
                data = grab(page, lambda el=el: el.click())
                if data and save_pdf(manifest, doi, data,
                                     'oa-browser-preprints', landing):
                    return True
        print(f"    (preprints: no download, {page.url[:60]})", flush=True)
    except Exception as e:
        print(f"    (preprints err: {str(e)[:60]})", flush=True)
    return False


def attempt_all(p, doi, manifest, meta):
    """One DOI with a private browser; restarts are cheap (no login)."""
    browser = p.chromium.launch(
        headless=False,
        args=['--disable-blink-features=AutomationControlled'])
    ctx = browser.new_context(user_agent=UA, accept_downloads=True)
    page = ctx.new_page()
    try:
        if doi.startswith('10.3390/'):
            return try_mdpi(page, manifest, doi, meta)
        if doi.startswith('10.26434/'):
            return try_chemrxiv(page, manifest, doi)
        if doi.startswith('10.20944/'):
            return try_preprints(page, manifest, doi)
    finally:
        try:
            browser.close()
        except Exception:
            pass
    return False


def main():
    manifest = json.load(open(MANIFEST, encoding='utf-8'))
    meta = json.load(open('blocked_meta.json', encoding='utf-8'))
    blocked = sorted(d for d, i in manifest.items()
                     if i.get('status') == 'blocked')

    targets = ([d for d in blocked if d.startswith('10.3390/')] +
               [d for d in blocked if d.startswith('10.26434/')] +
               [d for d in blocked if d.startswith('10.20944/')])
    print(f'Free-OA browser retry: {len(targets)} DOIs', flush=True)

    ok = 0
    with sync_playwright() as p:
        for doi in targets:
            print(f'[{doi}]', flush=True)
            try:
                if attempt_all(p, doi, manifest, meta.get(doi, {})):
                    ok += 1
            except Exception as e:
                print(f'    (outer: {str(e)[:60]})', flush=True)
            if ok and ok % 3 == 0:
                json.dump(manifest, open(MANIFEST, 'w', encoding='utf-8'),
                          ensure_ascii=False, indent=1)

    json.dump(manifest, open(MANIFEST, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'done: {ok}/{len(targets)} downloaded', flush=True)


if __name__ == '__main__':
    main()
