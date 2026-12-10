# -*- coding: utf-8 -*-
"""
sd_user_profile_download.py - ScienceDirect batch download using the
user's REAL Chrome profile copy (requires Chrome fully closed first so
the Cookies SQLite file can be copied).

Why: ScienceDirect's CPE0001 bot check rejects fresh profiles even with
human-like behavior. The user's daily Chrome profile carries accumulated
trust cookies that pass the check.

Flow (per user instruction):
  article page -> real mouse click on View PDF -> new viewer tab ->
  wait for verification + viewer render -> click the viewer's download
  control with a real mouse click -> capture the download.

Usage:
  1. Close ALL Chrome windows completely
  2. python sd_user_profile_download.py [--limit N]
"""
import json
import os
import random
import shutil
import sys
import time

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

import ezproxy_dl as ez
from download_papers import safe_name, OUT_DIR, MANIFEST, load_manifest, save_manifest
from polyu_browser_download import login

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
REAL_UD = os.path.expandvars(
    r'%LOCALAPPDATA%\Google\Chrome\User Data')
COPY_UD = '_chrome_user_copy'


def copy_profile():
    """Copy the real profile (Cookies + Local State). Chrome must be closed."""
    if os.path.exists(COPY_UD):
        shutil.rmtree(COPY_UD, ignore_errors=True)
    os.makedirs(os.path.join(COPY_UD, 'Default'), exist_ok=True)
    shutil.copy2(os.path.join(REAL_UD, 'Local State'),
                 os.path.join(COPY_UD, 'Local State'))
    shutil.copytree(os.path.join(REAL_UD, 'Default', 'Network'),
                    os.path.join(COPY_UD, 'Default', 'Network'))
    print('profile copied (Chrome must stay closed during the run)',
          flush=True)


def human_idle(pg, secs):
    for _ in range(secs):
        try:
            pg.mouse.move(random.randint(200, 1100),
                          random.randint(200, 700),
                          steps=random.randint(3, 8))
            if random.random() < 0.25:
                pg.mouse.wheel(0, random.randint(150, 500))
        except Exception:
            pass
        time.sleep(1)


def try_sd(page, ctx, manifest, doi, pii):
    if not pii:
        return False
    article = ('https://www-sciencedirect-com.ezproxy.lb.polyu.edu.hk'
               f'/science/article/pii/{pii}')
    try:
        r = page.goto(article, timeout=60000, wait_until='domcontentloaded')
        if not r or r.status >= 400:
            print(f'    (article HTTP {r.status if r else "None"})', flush=True)
            return False
        human_idle(page, 8)
        # find the visible View/Download PDF control for THIS pii
        btn = None
        for el in page.query_selector_all('a[href*="/pdfft"]'):
            href = el.get_attribute('href') or ''
            if pii in href and el.is_visible():
                btn = el
                break
        if not btn:
            print('    (no pdfft button)', flush=True)
            return False
        btn.scroll_into_view_if_needed()
        time.sleep(1.2)
        btn.hover()
        human_idle(page, 2)
        with ctx.expect_page(timeout=30000) as new_pg:
            btn.click()                       # real mouse click
        viewer = new_pg.value
        # wait for the security verification to pass and viewer to render
        for _ in range(30):
            time.sleep(2)
            try:
                t = viewer.title()
            except Exception:
                break
            if t and 'verification' not in t.lower():
                break
        human_idle(viewer, 10)                # let the PDF finish loading
        body = (viewer.inner_text('body') or '')[:200]
        if 'problem providing' in body:
            print('    (CPE0001 still blocked)', flush=True)
            return False
        # find the viewer's download control
        dl = None
        for sel in ('button[title*="Download"]', 'button[aria-label*="Download"]',
                    'a:has-text("Download")', 'button:has-text("Download")',
                    'a[download]'):
            for el in viewer.query_selector_all(sel):
                if el.is_visible():
                    dl = el
                    break
            if dl:
                break
        if not dl:
            print('    (viewer has no download control)', flush=True)
            return False
        dl.hover()
        time.sleep(1)
        with viewer.expect_download(timeout=90000) as dlinfo:
            dl.click()
        d = dlinfo.value
        tmp = '_tmp_sd.pdf'
        d.save_as(tmp)
        with open(tmp, 'rb') as f:
            data = f.read()
        if data[:5] != b'%PDF-':
            print('    (download not a pdf)', flush=True)
            return False
        path = os.path.join(OUT_DIR, safe_name(doi) + '.pdf')
        with open(path, 'wb') as f:
            f.write(data)
        manifest[doi] = {'status': 'ok', 'tier': 'ezproxy-sd-userprofile',
                         'file': path, 'bytes': len(data),
                         'url': 'viewer-download'}
        print(f'  OK {doi} ({len(data)//1024} KB)', flush=True)
        try:
            viewer.close()
        except Exception:
            pass
        return True
    except Exception as e:
        print(f'    (sd err: {str(e)[:70]})', flush=True)
        return False


def main():
    limit = None
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])

    uid, pin = ez.load_credentials('polyu')
    if not uid or not pin:
        print('no polyu credentials')
        return

    manifest = load_manifest()
    meta = json.load(open('blocked_meta.json', encoding='utf-8'))
    # all Elsevier DOIs still not ok (old blocked + new queue)
    targets = sorted(d for d, i in manifest.items()
                     if i.get('status') != 'ok' and d.startswith('10.1016/'))
    try:
        new_q = json.load(open('papers_to_download.json', encoding='utf-8'))
        for r in new_q:
            d = r['doi']
            if (d.startswith('10.1016/')
                    and manifest.get(d, {}).get('status') != 'ok'
                    and d not in targets):
                targets.append(d)
    except FileNotFoundError:
        pass
    if limit:
        targets = targets[:limit]
    print(f'SD user-profile targets: {len(targets)}', flush=True)
    if not targets:
        return

    # PII for any new Elsevier DOIs not yet enriched
    import urllib.parse
    import urllib.request
    need = [d for d in targets if not meta.get(d, {}).get('pii')]
    if need:
        print(f'PII enrichment: {len(need)}', flush=True)
        for d in need:
            try:
                req = urllib.request.Request(
                    'https://api.crossref.org/works/' + urllib.parse.quote(d),
                    headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=15) as r:
                    m = json.loads(r.read())['message']
                alt = m.get('alternative-id') or []
                e = meta.setdefault(d, {})
                e['pii'] = alt[0] if alt else None
                time.sleep(0.25)
            except Exception:
                meta.setdefault(d, {})['pii'] = None
        json.dump(meta, open('blocked_meta.json', 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)

    copy_profile()

    ok = 0
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            COPY_UD, channel='chrome', headless=False,
            user_agent=UA, accept_downloads=True,
            viewport={'width': 1400, 'height': 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        # session may already be logged in via copied cookies; if not, login
        try:
            page.goto('https://login.ezproxy.lb.polyu.edu.hk/login?url='
                      'https://doi.org/10.1021/ja206846p', timeout=45000)
            page.wait_for_load_state('domcontentloaded', timeout=30000)
            if page.query_selector('#username'):
                login(page, uid, pin)
        except Exception:
            login(page, uid, pin)
        print('session ready', flush=True)

        for i, doi in enumerate(targets):
            print(f'[{i+1}/{len(targets)}] {doi}', flush=True)
            if try_sd(page, ctx, manifest, doi, meta.get(doi, {}).get('pii')):
                ok += 1
            if (i + 1) % 5 == 0 or i == len(targets) - 1:
                save_manifest(manifest)
                print(f'  progress: {ok}/{i+1}', flush=True)
            time.sleep(2)
        save_manifest(manifest)
        print(f'done: {ok}/{len(targets)}', flush=True)
        ctx.close()


if __name__ == '__main__':
    main()
