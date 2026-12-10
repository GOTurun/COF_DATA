"""Per-publisher Supporting-Information fetchers.

Only channels that need no login are implemented here. Every function
returns a list of {'file', 'bytes'} dicts and writes into `outdir`.
Blocked publishers are described by `blocked_route()` so a browser session
can pick them up later.
"""
import io
import json
import os
import re
import sys
import time
import zipfile
from urllib.parse import quote

from curl_cffi import requests as cr

# the naming scheme lives with the pipeline, not in this skill, so a download
# lands with its kind in the file name: <doi>__SI.pdf / <doi>__SI-2.pdf
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(_ROOT, '工作_si_main'))
import cofnames as C  # noqa: E402

IMPERSONATE = 'chrome'
TIMEOUT = 90
MIN_BYTES = 10000
MAILTO = 'research@example.org'

SESSION = cr.Session(impersonate=IMPERSONATE)


def _get(url, **kw):
    kw.setdefault('timeout', TIMEOUT)
    return SESSION.get(url, **kw)


def is_document(content):
    if len(content) < MIN_BYTES:
        return False
    head = content[:4]
    return head == b'%PDF' or head[:2] == b'PK' or head == b'\xd0\xcf\x11\xe0'


def _save(outdir, stem, part, ext, content):
    name = C.si_filename(stem, part, ext)
    with open(os.path.join(outdir, name), 'wb') as f:
        f.write(content)
    return {'file': name, 'bytes': len(content)}


def _save_zip_docs(outdir, stem, content, log):
    saved = []
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            ext = info.filename.lower().rsplit('.', 1)[-1]
            if ext not in ('pdf', 'docx', 'doc'):
                continue
            data = z.read(info)
            if len(data) < 2000:
                continue
            saved.append(_save(outdir, stem, len(saved) + 1, ext, data))
    if not saved:
        log('zip contained no pdf/docx/doc')
    return saved


# ---------------------------------------------------------------- Elsevier

def crossref_pii(doi):
    r = _get('https://api.crossref.org/works/' + doi,
             headers={'User-Agent': f'cof-audit/1.0 (mailto:{MAILTO})'}, timeout=30)
    if r.status_code != 200:
        return None
    for alt in r.json()['message'].get('alternative-id', []):
        if alt.startswith('S'):
            return alt
    return None


def fetch_elsevier(doi, outdir, stem, log):
    pii = crossref_pii(doi)
    if not pii:
        log('no PII in Crossref')
        return []
    for n in range(1, 7):
        for ext in ('pdf', 'docx', 'zip', 'doc', 'xlsx', 'pptx'):
            url = f'https://ars.els-cdn.com/content/image/1-s2.0-{pii}-mmc{n}.{ext}'
            try:
                r = _get(url, timeout=180)
            except Exception:
                continue
            if r.status_code != 200 or not is_document(r.content):
                continue
            if ext == 'zip':
                saved = _save_zip_docs(outdir, stem, r.content, log)
                if saved:
                    return saved
                continue
            return [_save(outdir, stem, n, ext, r.content)]
    log(f'no mmc file under PII {pii}')
    return []


# ------------------------------------------------------------- Europe PMC

def epmc_record(doi):
    r = _get('https://www.ebi.ac.uk/europepmc/webservices/rest/search',
             params={'query': f'DOI:"{doi}"', 'format': 'json', 'resultType': 'core'},
             timeout=40)
    if r.status_code != 200:
        return None
    hits = r.json().get('resultList', {}).get('result', [])
    return hits[0] if hits else None


def fetch_epmc(doi, outdir, stem, log):
    rec = epmc_record(doi)
    if not rec:
        log('not indexed in Europe PMC')
        return []
    pmcid = rec.get('pmcid')
    if not pmcid:
        log('no PMCID')
        return []
    if rec.get('hasSuppl') != 'Y':
        log(f'{pmcid} has no supplementary')
        return []
    r = _get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/supplementaryFiles',
             timeout=120)
    if r.status_code != 200 or r.content[:2] != b'PK':
        log(f'{pmcid} supplementaryFiles returned no zip')
        return []
    return _save_zip_docs(outdir, stem, r.content, log)


# --------------------------------------------------- Nature / Springer ESM

PAGE = {
    '10.1038': 'https://www.nature.com/articles/{}',
    '10.1007': 'https://link.springer.com/article/{}',
}
ESM = re.compile(r'https://(?:media\.springernature\.com/original/springer-static/esm|'
                 r'static-content\.springer\.com/esm)/[^"\'\s<>]+')


def fetch_springer(doi, outdir, stem, log):
    prefix = doi.split('/')[0]
    page = PAGE.get(prefix)
    if not page:
        log('not a Nature/Springer DOI')
        return []
    url = page.format(doi.split('/', 1)[1])
    r = None
    for attempt in range(3):
        try:
            r = _get(url, timeout=45)
        except Exception:
            r = None
        if r is not None and r.status_code == 200:
            break
        time.sleep(4)
    if r is None or r.status_code != 200:
        log(f'landing page HTTP {getattr(r, "status_code", "n/a")}')
        return []
    links = []
    for m in ESM.finditer(r.text):
        u = m.group(0).replace('&amp;', '&')
        if u not in links:
            links.append(u)
    if not links:
        log('no ESM link on landing page')
        return []
    saved = []
    for u in links[:3]:
        try:
            rr = _get(u, timeout=180)
        except Exception:
            continue
        if rr.status_code == 200 and is_document(rr.content):
            ext = u.rsplit('.', 1)[-1].lower()
            saved.append(_save(outdir, stem, len(saved) + 1, ext, rr.content))
    if not saved:
        log('ESM links did not return a document')
    return saved


# -------------------------------------------------------------------- MDPI

MDPI_JOURNAL = {'nano': 'nanomaterials', 'polym': 'polymers'}
MDPI_DOI = re.compile(r'([a-z]+)(\d{2})(\d{2})(\d{4})$')


def fetch_mdpi(doi, outdir, stem, log):
    m = MDPI_DOI.match(doi.split('/', 1)[1])
    if not m:
        log('DOI does not match MDPI pattern')
        return []
    journal, volume, _issue, article = m.groups()
    journal = MDPI_JOURNAL.get(journal, journal)
    folder = f'{journal}-{volume}-{int(article):05d}'
    base = (f'https://mdpi-res.com/d_attachment/{journal}/{folder}'
            f'/article_deploy/{folder}')
    for n in (1, 2):
        for ext in ('zip', 'pdf', 'docx'):
            try:
                r = _get(f'{base}-s{n:03d}.{ext}', timeout=120)
            except Exception:
                continue
            if r.status_code != 200 or not is_document(r.content):
                continue
            if ext == 'zip':
                saved = _save_zip_docs(outdir, stem, r.content, log)
                if saved:
                    return saved
                continue
            return [_save(outdir, stem, n, ext, r.content)]
    log(f'no s00x file under {folder}')
    return []


# ------------------------------------------------------------ routing table

OPEN_ROUTES = {
    '10.1016': ['elsevier', 'epmc'],
    '10.1038': ['springer', 'epmc'],
    '10.1007': ['springer', 'epmc'],
    '10.3390': ['mdpi', 'epmc'],
}

FETCHERS = {
    'elsevier': fetch_elsevier,
    'epmc': fetch_epmc,
    'springer': fetch_springer,
    'mdpi': fetch_mdpi,
}

BLOCKED_PREFIXES = {'10.1021': 'ACS', '10.1002': 'Wiley', '10.1039': 'RSC',
                    '10.1126': 'Science', '10.26434': 'ChemRxiv'}
EZPROXY = 'https://ezproxy.lb.polyu.edu.hk/login?url={}'


def routes_for(doi):
    prefix = doi.split('/')[0]
    return OPEN_ROUTES.get(prefix, ['epmc'])


def blocked_route(doi):
    """Return (publisher, suggested URLs) for DOIs only a browser can serve."""
    prefix = doi.split('/')[0]
    publisher = BLOCKED_PREFIXES.get(prefix, 'other')
    suffix = doi.split('/', 1)[1]
    if publisher == 'ACS':
        urls = [f'https://pubs.acs.org/doi/suppl/{doi}']
    elif publisher == 'Wiley':
        slug = re.sub(r'[^0-9a-z]', '', suffix.lower())
        quoted = quote(doi, safe='')
        urls = ['https://onlinelibrary.wiley.com/action/downloadSupplement'
                f'?doi={quoted}&file={slug}-sup-0001-misc_information.pdf&download=true',
                f'https://onlinelibrary.wiley.com/doi/{doi}']
    elif publisher == 'RSC':
        urls = [f'https://pubs.rsc.org/en/content/articlelanding/{doi}']
    elif publisher == 'Science':
        urls = [f'https://www.science.org/doi/suppl/{doi}']
    else:
        urls = [f'https://doi.org/{doi}']
    return publisher, [EZPROXY.format(u) for u in urls]


def load_manifest(path):
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    return {}


def dump_manifest(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    # OneDrive briefly locks files it is syncing; WinError 5 is transient.
    for attempt in range(6):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(1.5)
