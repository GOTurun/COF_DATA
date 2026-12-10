# -*- coding: utf-8 -*-
"""
download_papers.py - batch-download papers for resolved DOIs.

Tiers, tried in order per DOI:
  1. Unpaywall        (api.unpaywall.org, free, email param: locates gold
                       AND green OA copies - repository preprints etc.)
  2. OA direct link   (pdf_url recorded in doi_map from OpenAlex)
  3. Publisher PDF    (https://doi.org/<doi> redirect; works when this
                       machine's IP has institutional access - on campus
                       or VPN. No login page => we save the PDF)
  4. HKU EZproxy      (SSO login with uid/pin from hku_credentials.json;
                       routes doi.org through login.eproxy.lib.hku.hk and
                       scrapes the publisher landing page for the PDF link)
  5. HKU library      (https://lib.hku.hk search URL per DOI written to
                       hku_links.txt for manual/agent-assisted retrieval)

Everything lands in papers/ with a manifest.json recording status per DOI:
  papers/<safe-doi>.pdf, papers/manifest.json, hku_links.txt

Anti-junk guards: %PDF- magic byte check (HTML login pages rejected),
30 MB ceiling, 30 s timeout, polite pacing.

Usage:
  python download_papers.py [--map doi_map.json] [--limit N] [--retry-failed]
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

MAILTO = 'bacchusyuuichirou@gmail.com'
UA = {'User-Agent': 'cof-paper-downloader/1.0 (mailto:%s)' % MAILTO}
# publisher sites bot-block non-browser UAs (Wiley 403) even with a
# valid campus IP - use a browser UA for the doi-redirect tier
UA_BROWSER = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                            'AppleWebKit/537.36 (KHTML, like Gecko) '
                            'Chrome/131.0.0.0 Safari/537.36',
              'Accept': 'text/html,application/xhtml+xml,application/pdf,*/*'}
OUT_DIR = 'papers'
MANIFEST = os.path.join(OUT_DIR, 'manifest.json')
HKU_LINKS = 'hku_links.txt'
TIMEOUT = 30
MAX_MB = 30          # real papers; OA repository junk can be huge
SLEEP = 1.0

# CC-licensed pdf on crossref license URLs is usually in this pattern
LICENSE_PDF_HINTS = ('creativecommons',)


def safe_name(doi):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', doi)


def load_manifest():
    try:
        return json.load(open(MANIFEST, encoding='utf-8'))
    except Exception:
        return {}


def save_manifest(m):
    json.dump(m, open(MANIFEST, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


def http_get(url, binary=True, timeout=TIMEOUT, max_bytes=None,
             browser_ua=False):
    req = urllib.request.Request(
        url, headers=UA_BROWSER if browser_ua else UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if max_bytes:
            cl = r.headers.get('Content-Length')
            if cl and int(cl) > max_bytes:
                return None, 'too big (%s bytes)' % cl
        data = r.read(max_bytes + 1 if max_bytes else None)
        if max_bytes and len(data) > max_bytes:
            return None, 'too big'
        return (data if binary else data.decode('utf-8', 'replace')), None


def is_pdf(data):
    return data[:5] == b'%PDF-'


def unpaywall_urls(doi):
    """Legitimate OA copy locator: gold + green OA, repository preprints."""
    try:
        text, err = http_get('https://api.unpaywall.org/v2/%s?email=%s'
                             % (doi, MAILTO), binary=False, timeout=20)
    except Exception:
        return []
    if not text:
        return []
    try:
        j = json.loads(text)
    except json.JSONDecodeError:
        return []
    urls = []
    for loc in ([j.get('best_oa_location')] + (j.get('oa_locations') or [])):
        if not loc:
            continue
        u = loc.get('url_for_pdf')
        if u and u not in urls:
            urls.append(u)
    return urls


def try_download(doi, urls, manifest):
    """urls: list of (tier, url). Saves first real PDF; returns tier or
    None. Every tier outcome is recorded in the manifest."""
    outcome = None
    for tier, url in urls:
        try:
            data, err = http_get(url, max_bytes=MAX_MB * 1024 * 1024,
                                 browser_ua=(tier == 'doi-redirect'))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                outcome = {'status': 'blocked', 'tier': tier,
                           'why': 'HTTP %s' % e.code}
                continue                  # paywall / gone -> next tier
            outcome = {'status': 'error', 'tier': tier, 'why': 'HTTP %s' % e.code}
            continue
        except Exception as e:
            outcome = {'status': 'error', 'tier': tier,
                       'why': str(e)[:80]}
            continue
        if data and is_pdf(data):
            path = os.path.join(OUT_DIR, safe_name(doi) + '.pdf')
            with open(path, 'wb') as f:
                f.write(data)
            manifest[doi] = {'status': 'ok', 'tier': tier, 'file': path,
                             'bytes': len(data), 'url': url}
            return tier
        outcome = {'status': 'blocked', 'tier': tier,
                   'why': err or 'not a PDF (login/paywall?)'}
    if outcome and doi not in manifest:
        manifest[doi] = outcome
    return None


def ezproxy_sessions():
    """Log in to every institution with configured credentials.
    Returns a list of EzproxySession (possibly empty)."""
    try:
        import ezproxy_dl as ez
    except ImportError:
        return []
    out = []
    for inst in ez.available_institutions():
        uid, pin = ez.load_credentials(inst)
        sess = ez.EzproxySession(inst)
        try:
            ok, msg = sess.login(uid, pin)
        except Exception as e:
            ok, msg = False, str(e)[:80]
        print('  ezproxy[%s] login: %s - %s' % (inst, ok, msg))
        if ok:
            out.append(sess)
    return out


def main():
    limit = None
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    map_path = 'doi_map.json'
    if '--map' in sys.argv:
        map_path = sys.argv[sys.argv.index('--map') + 1]
    retry = '--retry-failed' in sys.argv

    m = json.load(open(map_path, encoding='utf-8'))
    dois = []
    for name in sorted(m):
        v = m[name]
        if v.get('doi'):
            dois.append(v['doi'])
    dois = sorted(set(dois))

    os.makedirs(OUT_DIR, exist_ok=True)
    manifest = load_manifest()
    if not retry:
        dois = [d for d in dois if d not in manifest
                or manifest[d].get('status') != 'ok']
    if limit:
        dois = dois[:limit]

    print('unique DOIs: %d to try (manifest has %d done)'
          % (len(dois), len(manifest)))
    ez_sessions = None   # lazy: only log in when the first DOI needs it
    ez_checked = False
    n_hku = 0
    hku = open(HKU_LINKS, 'w', encoding='utf-8')
    for i, doi in enumerate(dois):
        urls = []
        # tier 1: Unpaywall OA copies (gold + green)
        for u in unpaywall_urls(doi):
            urls.append(('unpaywall-oa', u))
        # tier 2: OA direct links recorded in doi_map (from OpenAlex)
        pdf_urls = set()
        for name, v in m.items():
            if v.get('doi') == doi and v.get('pdf_url'):
                pdf_urls.add(v['pdf_url'])
        for u in sorted(pdf_urls):
            urls.append(('oa-direct', u))
        # tier 3: doi.org redirect (institutional IP check)
        urls.append(('doi-redirect', 'https://doi.org/%s' % doi))

        res = try_download(doi, urls, manifest)
        if res is None:
            # tier 4: institutional EZproxy (ezproxy_credentials.json)
            if not ez_checked:
                ez_sessions = ezproxy_sessions()
                ez_checked = True
            for sess in ez_sessions or []:
                try:
                    pdf, how = sess.fetch_pdf(doi)
                except Exception as e:
                    pdf, how = None, str(e)[:80]
                if pdf and is_pdf(pdf):
                    path = os.path.join(OUT_DIR, safe_name(doi) + '.pdf')
                    with open(path, 'wb') as f:
                        f.write(pdf)
                    manifest[doi] = {'status': 'ok',
                                     'tier': 'ezproxy-%s' % sess.inst,
                                     'file': path, 'bytes': len(pdf),
                                     'url': 'via ' + how}
                    res = 'ezproxy'
                    break
                manifest.setdefault(doi, {'status': 'blocked',
                                          'tier': 'ezproxy-%s' % sess.inst,
                                          'why': how})
        if res is None:
            # tier 5: library search link, kept for manual/agent step
            n_hku += 1
            hku.write('%s\thttps://lib.hku.hk/search?query=%s\n'
                      % (doi, urllib.parse.quote(doi)))
        if (i + 1) % 25 == 0 or i == len(dois) - 1:
            save_manifest(manifest)
            print('  %d/%d  (hku-fallback: %d)' % (i + 1, len(dois), n_hku))
        hku.flush()
        time.sleep(SLEEP)
    hku.close()
    save_manifest(manifest)
    stats = {}
    for d, rec in manifest.items():
        stats[rec.get('status', '?')] = stats.get(rec.get('status', '?'), 0) + 1
    print('done: %s (+ %d DOIs only reachable via HKU library links)'
          % (stats, n_hku))
    print('manifest -> %s ; HKU manual links -> %s' % (MANIFEST, HKU_LINKS))


if __name__ == '__main__':
    main()
