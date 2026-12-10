# -*- coding: utf-8 -*-
"""
ezproxy_dl.py - institutional EZproxy sessions for paywalled publisher PDFs.

Supports multiple HK institutions; each is a profile describing the SAML
round-trip from the EZproxy entry page down to the IdP credential form.
Credentials live in ezproxy_credentials.json (gitignored, NEVER committed):

  {"polyu": {"uid": "21000123d", "pin": "..."},
   "hku":   {"uid": "...",       "pin": "..."}}

Env-var fallback: EZPROXY_<INST>_UID / EZPROXY_<INST>_PIN.

PolyU flow (probed 2026-09-06, Shibboleth IdP, no visible 2FA):
  1. GET  login.ezproxy.lb.polyu.edu.hk/login?url=<target>
        -> auto-submit form: SAMLRequest + RelayState
  2. POST to idp.polyu.edu.hk/idp/profile/SAML2/POST/SSO
        -> login form action=...?execution=e1s1 fields j_username/j_password
  3. POST credentials -> SAMLResponse auto-form -> EZproxy session cookies

HKU flow (probed 2026-09-06, hkulauth, no visible 2FA):
  1. GET  login.eproxy.lib.hku.hk/login?url=<target>
        -> auto-submit form: SAMLRequest + RelayState
  2. POST to lib.hku.hk/hkulauth/sso/ezproxyha/post
        -> authenticate form: userid/password + hidden scope/conversation
  3. POST the form back to itself -> EZproxy session cookies

PDF discovery on proxied landing pages: hrefs matching publisher PDF
endpoints (Wiley /doi/epdf, ACS /doi/pdf, RSC articlepdf, Springer
/content/pdf/, Nature /articles/*.pdf, Elsevier .../pdfft...), urljoin
against the page URL, fetch with the same session; the caller still
validates the %PDF- magic bytes.
"""
import http.cookiejar
import json
import os
import re
import time
import urllib.parse
import urllib.request

CRED_FILE = 'ezproxy_credentials.json'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) '
                    'Chrome/131.0.0.0 Safari/537.36',
      'Accept': 'text/html,application/xhtml+xml,application/pdf,*/*'}

PROFILES = {
    'polyu': {
        'entry': 'https://login.ezproxy.lb.polyu.edu.hk',
        'sso_action': 'https://idp.polyu.edu.hk/idp/profile/SAML2/POST/SSO',
        'kind': 'shibboleth',
    },
    'hku': {
        'entry': 'https://login.eproxy.lib.hku.hk',
        'sso_action': 'https://lib.hku.hk/hkulauth/sso/ezproxyha/post',
        'kind': 'hkulauth',
    },
}

PDF_LINK_PATTERNS = (
    re.compile(r'/doi/(?:e?pdf|full-xml)/10\.', re.I),
    re.compile(r'articlepdf', re.I),
    re.compile(r'/content/pdf/10\.', re.I),
    re.compile(r'/articles/[^"]+\.pdf', re.I),
    re.compile(r'/pdfft\?', re.I),
    re.compile(r'\.pdf(?:$|\?)', re.I),
)


def _attr(html, name):
    m = re.search(r"name=['\"]" + re.escape(name) +
                  r"['\"]\s+value=['\"]([^'\"]*)['\"]", html)
    return m.group(1) if m else None


def load_credentials(inst):
    try:
        j = json.load(open(CRED_FILE, encoding='utf-8'))
        c = j.get(inst) or {}
        if c.get('uid') and c.get('pin'):
            return c['uid'], c['pin']
    except Exception:
        pass
    # legacy single-institution file from the HKU-only version
    try:
        j = json.load(open('hku_credentials.json', encoding='utf-8'))
        if inst == 'hku' and j.get('uid') and j.get('pin'):
            return j['uid'], j['pin']
    except Exception:
        pass
    return (os.environ.get('EZPROXY_%s_UID' % inst.upper()),
            os.environ.get('EZPROXY_%s_PIN' % inst.upper()))


class EzproxySession:
    def __init__(self, inst):
        if inst not in PROFILES:
            raise ValueError('unknown institution %r' % inst)
        self.inst = inst
        self.prof = PROFILES[inst]
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies))
        self.logged_in = False

    def _get(self, url, timeout=30, max_bytes=32 * 1024 * 1024):
        req = urllib.request.Request(url, headers=UA)
        with self.opener.open(req, timeout=timeout) as r:
            return r.read(max_bytes), r.url

    def _get_text(self, url):
        data, final = self._get(url)
        return data.decode('utf-8', 'replace'), final

    def _post(self, url, fields, timeout=30):
        data = urllib.parse.urlencode(fields).encode()
        req = urllib.request.Request(url, data=data, headers=UA)
        with self.opener.open(req, timeout=timeout) as r:
            return r.read().decode('utf-8', 'replace'), r.url

    def login(self, uid, pin):
        probe = 'https://doi.org/10.1021/ja206846p'
        html, _ = self._get_text('%s/login?url=%s' % (self.prof['entry'], probe))
        saml, relay = _attr(html, 'SAMLRequest'), _attr(html, 'RelayState')
        if not saml:
            return False, 'no SAMLRequest on EZproxy entry page'
        page, sso_url = self._post(self.prof['sso_action'], {
            'SAMLRequest': saml, 'RelayState': relay or '', 'back': '1'})
        if self.prof['kind'] == 'shibboleth':
            m = re.search(r"<form[^>]*action=['\"]([^'\"]+)['\"]", page)
            if not m or 'j_username' not in page:
                return False, 'shibboleth login form not found'
            action = urllib.parse.urljoin(sso_url, m.group(1))
            resp, _ = self._post(action, {
                'j_username': uid, 'j_password': pin})
            if re.search(r'(incorrect|invalid|forgotten your password|'
                         r'Failed Login)', resp, re.I):
                return False, 'uid/pin rejected by shibboleth IdP'
            # success path returns a SAMLResponse auto-submit form
            samlr = _attr(resp, 'SAMLResponse')
            relay2 = _attr(resp, 'RelayState')
            if samlr:
                m2 = re.search(r"<form[^>]*action=['\"]([^'\"]+)['\"]", resp)
                if m2:
                    final_url = urllib.parse.urljoin(
                        self.prof['entry'] + '/', m2.group(1))
                    self._post(final_url, {
                        'SAMLResponse': samlr,
                        'RelayState': relay2 or ''})
        else:  # hkulauth
            scope, conv = _attr(page, 'scope'), _attr(page, 'conversation')
            if scope is None or conv is None:
                if re.search(r'logout', page, re.I):
                    self.logged_in = True
                    return True, 'session already active'
                return False, 'hkulauth form fields not found'
            resp, auth_url = self._post(sso_url, {
                'scope': scope, 'conversation': conv,
                'userid': uid, 'password': pin, 'submit': 'Submit'})
            if re.search(r'(incorrect|invalid|try again|failed)', resp, re.I):
                return False, 'uid/pin rejected by hkulauth'
        self.logged_in = True
        return True, 'login ok'

    def fetch_pdf(self, doi, max_bytes=32 * 1024 * 1024, pace=2.0):
        """Route doi.org through the proxy; scrape landing page for PDF link.
        Returns (pdf_bytes, how) or (None, reason)."""
        if not self.logged_in:
            return None, 'not logged in'
        entry = '%s/login?url=https://doi.org/%s' % (self.prof['entry'], doi)
        try:
            data, landing = self._get(entry)
        except Exception as e:
            return None, 'proxy entry failed: %s' % str(e)[:60]
        if data[:5] == b'%PDF-':
            return data, 'proxy-direct-pdf'
        html = data.decode('utf-8', 'replace')
        links = []
        for m in re.finditer(r"(?:href|src)\s*=\s*['\"]([^'\"]+)['\"]", html):
            u = m.group(1)
            if any(p.search(u) for p in PDF_LINK_PATTERNS):
                full = urllib.parse.urljoin(landing, u)
                if full not in links:
                    links.append(full)
        for u in links[:6]:
            try:
                data2, _ = self._get(u, max_bytes=max_bytes)
            except Exception:
                continue
            if data2[:5] == b'%PDF-':
                return data2, 'proxy-pdf-link'
            time.sleep(pace)
        return None, 'no pdf link on landing page (%d tried)' % len(links)


def available_institutions():
    return [i for i in PROFILES if all(load_credentials(i))]


def main():
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    insts = available_institutions()
    if not insts:
        print('no credentials: put them in %s, e.g.' % CRED_FILE)
        print('  {"polyu": {"uid": "...", "pin": "..."}}')
        return
    for inst in insts:
        uid, pin = load_credentials(inst)
        sess = EzproxySession(inst)
        ok, msg = sess.login(uid, pin)
        print('[%s] login: %s - %s' % (inst, ok, msg))
        if not ok:
            continue
        pdf, how = sess.fetch_pdf('10.1021/ja206846p')
        print('[%s] probe download: %s' % (
            inst, 'OK %d bytes (%s)' % (len(pdf), how)
            if pdf else 'FAIL (%s)' % how))


if __name__ == '__main__':
    main()
