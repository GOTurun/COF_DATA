# -*- coding: utf-8 -*-
"""
resolve_dois.py - batch reverse-lookup DOIs for each unique cof_name via
OpenAlex (primary) with automatic Crossref fallback (daily-quota ban on
shared IPs lasts ~17 h; Crossref is keyless and independently limited).

For each name: two-pass search, take up to 8 candidates, then score.
The match grade is derived ONLY from actual boundary-aware occurrences of
the name as whole words in title/abstract - never from which search pass
produced the candidate (relevance search returns loosely related junk):
  - 'COF' does not match 'cofactor' (word boundary)
  - 'COF-1' does not match 'COF-10' (no trailing alnum)
  - 'TpPa-1' still matches 'TpPa1' / 'TpPa 1' (separator optional)
  - short names (<=6 joined chars) additionally require COF context words
    (covalent/framework/porous/cof), else the hit is demoted
    ('Cof-cof: descobrindo a tuberculose', FASEB abstracts about dATP
    must never resolve anything)
  - single tokens <=3 chars (COF/CTF/PIA) are skipped as unresolvable
Scoring: title hit +5, abstract hit +2, COF context +1, reviews -3.
Earliest year wins (a material name cannot predate its coinage, so the
earliest abstract-level mention IS the first report; score breaks ties).
Pure fulltext noise (score < 2) is rejected.

Sources (tried per name in this order; each source gets one attempt per
name ever, recorded in the cache, so re-runs after a quota reset only
fetch what is still missing):
  OpenAlex: filter=title.search:<name> then search=<name>
            (best abstract coverage; shared-IP daily quota ~100k)
  Crossref: query.title=<name> then query.bibliographic=<name>
            (metadata search only - no abstract search, low recall)
  S2:       graph/v1/paper/search?query=<name> - searches titles AND
            abstracts, keyless shared pool (gentle pacing required)

Outputs:
  doi_map.json      cof_name -> {doi, title, year, score, match,
                                 journal, open_access, pdf_url, source,
                                 candidates:[...]}
  dois.json         unique DOI list (extract_dois.py compatible)
  doi_report.md     summary + unmatched names

Resumable: caches every response in doi_cache.json, skips cached names.
A 429 whose Retry-After exceeds DAILY_BAN_S (shared-IP daily quota) makes
the run switch source once for the remainder of the session.

Run:  python resolve_dois.py [--limit N]
      [--source auto|openalex|crossref|s2]
"""
import html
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
SELECT = ('id,doi,title,publication_year,open_access,primary_location,'
          'abstract_inverted_index')
CACHE_FILE = 'doi_cache.json'
OVERRIDES_FILE = 'reviewed_doi_overrides.json'
PER_PAGE = 8
SLEEP = 0.2           # OpenAlex/Crossref polite pools are generous
SLEEP_S2 = 3.0        # Semantic Scholar keyless shared pool: stay ~20/min
RETRY = 6
DAILY_BAN_S = 600     # Retry-After above this = daily quota ban, skip source

# COF-specific context required when the name itself is too short to be
# distinctive on its own: 'COF-1' / 'DaTp' can't be trusted without COF
# words nearby ('Cof-cof: descobrindo a tuberculose' and FASEB abstracts
# about dATP must not match)
CONTEXT = ('covalent', 'framework', 'porous', 'cof')


def norm(s):
    """Lowercase, strip non-alphanumerics: 'COF-300' ~ 'COF 300' ~ 'cof300'."""
    return re.sub(r'[^a-z0-9]+', '', (s or '').lower())


def save_cache(cache):
    """Atomic cache dump: a kill mid-write can never truncate doi_cache.json
    (it cost us a 4 MB cache once - now writes go to .tmp then os.replace)."""
    tmp = CACHE_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CACHE_FILE)


def tokens(s):
    """Lowercase alphanumeric tokens."""
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).split()


def seps(s):
    """Lowercase text with every non-alphanumeric run collapsed to '#'."""
    return re.sub(r'[^a-z0-9]+', '#', (s or '').lower())


def name_re(name):
    """Boundary-aware pattern for a cof_name: tokens must appear as whole
    words (separator optional between them), so 'COF' does not match
    'cofactor', 'COF-1' does not match 'COF-10', but 'TpPa-1' still matches
    'TpPa1' / 'TpPa 1' writings."""
    toks = tokens(name)
    if not toks:
        return None
    pat = (r'(?<![a-z0-9])'
           + r'#{0,2}'.join(re.escape(t) for t in toks)
           + r'(?![a-z0-9])')
    return re.compile(pat)


def is_too_generic(name):
    """Single tokens of <=3 chars (COF, CTF, PIA...) cannot be resolved to
    one paper - skip them outright rather than guess."""
    t = tokens(name)
    return len(t) == 1 and len(t[0]) <= 3


def abstract_text(w):
    inv = w.get('abstract_inverted_index') or {}
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return ' '.join(pos[i] for i in sorted(pos))


def jats_to_text(s):
    """Crossref deposits abstracts as JATS XML; strip to plain words."""
    return re.sub(r'<[^>]+>', ' ', s or '')


def fetch(url):
    """GET with retries. Returns (status, headers, body). A 429 storm
    (3 consecutive, no usable Retry-After) reports status 429 so the
    caller can declare the source unavailable instead of recording a
    fake 'no results' answer for every name."""
    throttled = 0
    for attempt in range(RETRY):
        req = urllib.request.Request(
            url, headers={'User-Agent':
                          'cof-doi-resolver/1.0 (mailto:%s)' % MAILTO})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, dict(r.headers), r.read().decode('utf-8')
        except urllib.error.HTTPError as e:
            if e.code == 429:
                # shared-IP throttling: honour Retry-After, back off hard
                wait = float(e.headers.get('Retry-After') or 0)
                if wait > DAILY_BAN_S:
                    return 429, dict(e.headers), ''
                throttled += 1
                if throttled >= 3:
                    # persistent 429 with no Retry-After (S2 keyless pool
                    # saturation): give up fast, don't burn minutes
                    return 429, dict(e.headers), ''
                time.sleep(min(wait or 5, 90) * throttled)
                continue
            if 500 <= e.code < 600 and attempt < RETRY - 1:
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except Exception:
            if attempt == RETRY - 1:
                raise
            time.sleep(3 * (attempt + 1))
    return None, {}, ''


def fetch_openalex(params):
    q = urllib.parse.urlencode(params)
    q += '&mailto=' + urllib.parse.quote(MAILTO)
    status, headers, body = fetch('https://api.openalex.org/works?' + q)
    if status == 429:
        return 'BANNED', None
    if status != 200 or not body:
        return None, None
    return 'ok', json.loads(body)


def fetch_crossref(params):
    q = urllib.parse.urlencode(params)
    q += '&mailto=' + urllib.parse.quote(MAILTO)
    status, headers, body = fetch('https://api.crossref.org/works?' + q)
    if status == 429:
        return 'BANNED', None
    if status != 200 or not body:
        return None, None
    return 'ok', json.loads(body)


def fetch_s2(params):
    """Semantic Scholar graph API (keyless): shared pool, be gentle."""
    q = urllib.parse.urlencode(params)
    status, headers, body = fetch(
        'https://api.semanticscholar.org/graph/v1/paper/search?' + q)
    if status == 429:
        return 'BANNED', None
    if status != 200 or not body:
        return None, None
    return 'ok', json.loads(body)


def fetch_epmc(params):
    """Europe PMC REST: free, generous limits, title+abstract phrase search."""
    q = urllib.parse.urlencode(params)
    status, headers, body = fetch(
        'https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + q)
    if status == 429:
        return 'BANNED', None
    if status != 200 or not body:
        return None, None
    return 'ok', json.loads(body)


def candidates_epmc(name):
    """Europe PMC: one quoted-phrase query over TITLE and ABSTRACT.
    Biomed-leaning index but sensors/chemistry Elsevier+RSC coverage is
    strong (TpPa-1: 100+ hits). resultType=core carries the abstract for
    grading; PUB_YEAR floor matches the other sources (COF post-2005)."""
    qname = (name or '').replace('"', '')
    st, r = fetch_epmc({
        'query': '(TITLE:"%s" OR ABSTRACT:"%s") AND PUB_YEAR:[2005 TO 2099]'
                 % (qname, qname),
        'format': 'json', 'pageSize': PER_PAGE, 'resultType': 'core'})
    if st == 'BANNED':
        return 'BANNED', []
    return 'ok', ((r or {}).get('resultList', {}) or {}).get('result', [])


def cand_epmc(name, it):
    """Europe PMC record -> unified candidate dict (or None)."""
    doi = (it.get('doi') or '').lower()
    if not doi:
        return None
    title = jats_to_text(html.unescape(it.get('title') or ''))
    abstract = jats_to_text(html.unescape(it.get('abstractText') or ''))
    year = None
    try:
        year = int(it.get('pubYear'))
    except (TypeError, ValueError):
        pass
    return {
        'doi': doi, 'title': title, 'year': year,
        'match': grade(name, title, abstract),
        'journal': it.get('journalTitle') or '',
        'open_access': it.get('isOpenAccess') == 'Y',
        'pdf_url': None,
        'abstract': abstract[:2000], 'source': 'epmc',
    }


def grade(name, title, abstract, pat=None):
    """Match grade from ACTUAL boundary-aware occurrence - never from which
    search pass produced the candidate (relevance search returns loosely
    related junk that must not count as a title hit). Short names
    (<=6 joined chars) additionally require COF context words in the text
    OUTSIDE the name occurrence itself (the name's own 'cof' substring must
    not satisfy the context check - 'CoFilm+' antivirus-coating papers
    must not resolve 'COFilm')."""
    pat = pat or name_re(name)
    if pat is None:
        return 'fulltext'
    t = title or ''
    a = abstract or ''
    m = ('title' if pat.search(seps(t))
         else ('abstract' if pat.search(seps(a)) else None))
    if m is None:
        return 'fulltext'
    if len(''.join(tokens(name))) <= 6:
        # strip the name occurrences, then require COF context in the rest
        rest = (pat.sub('#', seps(t)) + ' ' + pat.sub('#', seps(a)))
        if not any(c in rest for c in CONTEXT):
            return 'fulltext'
    return m


def candidates_openalex(name):
    """Two passes: title.search first (papers about THIS material); the
    full-text pass only runs when pass 1 shows no literal title hit.
    Journal articles from 2005 on - the COF literature does not predate
    Cote et al. 2005, and older/other-type hits are ranking noise."""
    base = {'per-page': PER_PAGE, 'select': SELECT}
    # commas/colons/parens are filter-syntax separators in OpenAlex:
    # 'title.search:2,3-DhaTab' parses as TWO filters -> HTTP 400.
    # Strip them for the filter value (tokenised search tolerates the gap;
    # grading still uses the original name, so no false positives slip in).
    fname = re.sub(r'[,:()&|]', ' ', name)
    filt = 'title.search:%s,from_publication_date:2005-01-01,type:article'
    out = []
    st, r1 = fetch_openalex(dict(base, filter=filt % fname))
    if st == 'BANNED':
        return 'BANNED', []
    works = (r1 or {}).get('results', [])
    if not any(grade(name, w.get('title'), abstract_text(w)) == 'title'
               for w in works):
        st, r2 = fetch_openalex(
            dict(base, search=name,
                 filter='from_publication_date:2005-01-01,type:article'))
        if st == 'BANNED':
            return 'BANNED', []
        works += (r2 or {}).get('results', [])
    return 'ok', works


def candidates_crossref(name):
    # journal articles from 2005 on: COF literature does not predate
    # Cote et al. 2005; dictionaries/book chapters/preprints are ranking
    # noise ('cof, adj.', TPPA trade-agreement books, 1993 electrochem)
    base = {'rows': PER_PAGE,
            'filter': 'type:journal-article,from-pub-date:2005-01-01'}
    q1 = dict(base)
    q1.update({'query.title': name,
               'select': 'DOI,title,abstract,issued,container-title,license'})
    st, r1 = fetch_crossref(q1)
    if st == 'BANNED':
        return 'BANNED', []
    items = ((r1 or {}).get('message', {}) or {}).get('items', [])
    if not any(grade(name,
                     (it.get('title') or [''])[0] if it.get('title') else '',
                     jats_to_text(it.get('abstract') or '')) == 'title'
              for it in items):
        q2 = dict(base)
        q2.update({'query.bibliographic': name})
        st, r2 = fetch_crossref(q2)
        if st == 'BANNED':
            return 'BANNED', []
        items += ((r2 or {}).get('message', {}) or {}).get('items', [])
    return 'ok', items


def cand_openalex(name, w):
    """OpenAlex work -> unified candidate dict (or None)."""
    doi = (w.get('doi') or '').replace('https://doi.org/', '')
    if not doi:
        return None
    oa = (w.get('open_access') or {})
    loc = (w.get('primary_location') or {})
    src = ((loc.get('source') or {}).get('display_name') or '') if loc else ''
    title = w.get('title') or ''
    abstract = abstract_text(w)
    return {
        'doi': doi, 'title': title,
        'year': w.get('publication_year'),
        'match': grade(name, title, abstract),
        'journal': src,
        'open_access': oa.get('is_oa', False),
        'pdf_url': loc.get('pdf_url') or oa.get('oa_url'),
        'abstract': abstract[:2000],
        'source': 'openalex',
    }


def cand_crossref(name, it):
    """Crossref item -> unified candidate dict (or None)."""
    doi = (it.get('DOI') or '').lower()
    if not doi:
        return None
    title = (it.get('title') or [''])[0] if it.get('title') else ''
    abstract = jats_to_text(it.get('abstract') or '')
    year = None
    try:
        year = it['issued']['date-parts'][0][0]
    except (KeyError, IndexError, TypeError):
        pass
    licenses = it.get('license') or []
    oa = any('creativecommons' in (l.get('URL') or '')
             or 'publicdomain' in (l.get('URL') or '') for l in licenses)
    return {
        'doi': doi, 'title': title, 'year': year,
        'match': grade(name, title, abstract),
        'journal': (it.get('container-title') or [''])[0]
                   if it.get('container-title') else '',
        'open_access': oa, 'pdf_url': None,
        'abstract': abstract[:2000], 'source': 'crossref',
    }


def candidates_s2(name):
    """Semantic Scholar: one search covers title AND abstract relevance.
    Keyless shared pool - pace with SLEEP_S2, expect occasional 429s."""
    st, r = fetch_s2({
        'query': name, 'limit': 10,
        'fields': 'title,abstract,year,externalIds,isOpenAccess,'
                  'openAccessPdf,venue'})
    if st == 'BANNED':
        return 'BANNED', []
    return 'ok', ((r or {}).get('data') or [])


def cand_s2(name, it):
    """Semantic Scholar paper -> unified candidate dict (or None)."""
    doi = ((it.get('externalIds') or {}).get('DOI') or '').lower()
    if not doi:
        return None
    title = it.get('title') or ''
    abstract = it.get('abstract') or ''
    oa_pdf = (it.get('openAccessPdf') or {}).get('url')
    return {
        'doi': doi, 'title': title, 'year': it.get('year'),
        'match': grade(name, title, abstract),
        'journal': it.get('venue') or '',
        'open_access': bool(it.get('isOpenAccess')),
        'pdf_url': oa_pdf,
        'abstract': (abstract or '')[:2000], 'source': 's2',
    }


def score(name, c):
    nn = norm(name)
    nt = norm(c.get('title') or '')
    s = 0
    if c['match'] == 'title':
        s += 5                          # name literally in the title
    if c['match'] == 'abstract':
        s += 2                          # name in abstract
    if 'covalentorganicframework' in nt or 'covalentorganic' in nt:
        s += 1                          # chemistry context
    if 'review' in (c.get('title') or '').lower():
        s -= 3                          # reviews cite, they don't report
    return s


def pick(cands):
    if not cands:
        return None, []
    for c in cands:
        c['score'] = score(c['_name'], c)
    # earliest year first: heuristically the name's coinage paper comes
    # first.  NOTE: an abstract-level mention is NOT proof of first report
    # (application/review papers also mention COF names); abstract hits are
    # candidates for the human-review queue, not verified assignments.
    cands.sort(key=lambda c: (c['year'] or 9999, -c['score']))
    best = cands[0]
    # require at least abstract-level mention; pure fulltext noise rejected
    if best['score'] < 2:
        return None, cands
    return best, cands


def main():
    limit = None
    source = 'auto'
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    if '--source' in sys.argv:
        source = sys.argv[sys.argv.index('--source') + 1]

    data = json.load(open('cof_data.json', encoding='utf-8'))
    names = sorted(set(e.get('cof_name', '') for e in data))
    names = [n for n in names if n.strip()]
    if limit:
        names = names[:limit]

    try:
        cache = json.load(open(CACHE_FILE, encoding='utf-8'))
    except Exception:
        cache = {}

    # cached names with a resolved best are skipped; UNMATCHED entries are
    # retried on every run so a later run (e.g. OpenAlex quota reset, or
    # the other source) can top up recall.
    todo = [n for n in names
            if n not in cache or not (cache.get(n) or {}).get('best')]
    print('unique names: %d, cached: %d, to fetch: %d (source: %s)'
          % (len(names), len(cache), len(todo), source))

    # source order: OpenAlex (best abstract coverage) -> Crossref ->
    # Europe PMC (abstract phrase search, no quota trouble) ->
    # Semantic Scholar. Per name, each source is tried at most once EVER
    # (recorded in cache[name]['tried']); a source banned for the day is
    # skipped this run but remains eligible after its quota resets.
    if source == 'auto':
        order = ['openalex', 'crossref', 'epmc', 's2']
    else:
        order = [source]
    builders = {
        'openalex': (candidates_openalex, cand_openalex, SLEEP),
        'crossref': (candidates_crossref, cand_crossref, SLEEP),
        'epmc': (candidates_epmc, cand_epmc, SLEEP),
        's2': (candidates_s2, cand_s2, SLEEP_S2),
    }
    state = {'banned': set(), 'sleep': SLEEP}

    def resolve(name):
        tried = set((cache.get(name) or {}).get('tried') or [])
        for src in order:
            if src in tried or src in state['banned']:
                continue
            cand_fn, map_fn, sleep = builders[src]
            st, items = cand_fn(name)
            state['sleep'] = sleep
            if st == 'BANNED':
                print('  %s daily quota hit -> skipping it this run' % src)
                state['banned'].add(src)
                continue
            tried.add(src)
            cands = [c for c in (map_fn(name, it) for it in items) if c]
            for c in cands:
                c['_name'] = name
            best, out = pick(cands)
            if best is not None:
                return best, out, tried
        return None, [], tried

    t0 = time.time()
    errs = 0
    generic = 0
    for i, name in enumerate(todo):
        if is_too_generic(name):
            # 'COF'/'CTF'/'PIA': unresolvable by name alone, don't waste quota
            cache[name] = {'best': None, 'candidates': [],
                           'reason': 'too-generic'}
            generic += 1
            continue
        try:
            best, cands, tried = resolve(name)
            errs = 0
        except Exception as e:
            print('  ERR %-50s %s' % (name[:50], e))
            errs += 1
            if errs >= 25:
                print('  25 consecutive errors, aborting (cache kept)')
                break
            continue
        clean = []
        for c in cands:
            c.pop('_name', None)
            clean.append({k: c.get(k) for k in
                          ('doi', 'title', 'year', 'score', 'match',
                           'journal', 'open_access', 'pdf_url', 'source')})
        if best is not None:
            best.pop('_name', None)
        # If this run only skipped banned/already-tried sources, keep the
        # previous candidates instead of blanking them (concurrent-safe and
        # keeps abstracts from earlier fetches for later re-grading).
        old = cache.get(name) or {}
        if not clean and old.get('candidates'):
            clean = old['candidates']
        cache[name] = {'best': best or old.get('best'),
                       'candidates': clean,
                       'tried': sorted(set(tried) |
                                       set(old.get('tried') or []))}
        if (i + 1) % 25 == 0 or i == len(todo) - 1:
            save_cache(cache)
            done = i + 1 - generic
            rate = done / max(time.time() - t0, 0.01)
            eta = (len(todo) - i - 1) / max(rate, 0.01) / 60
            print('  %d/%d  (%.1f/s, ETA %.1f min, %d generic-skipped)'
                  % (i + 1, len(todo), rate, eta, generic))
        time.sleep(state['sleep'])

    save_cache(cache)

    # ---- assemble outputs ----
    # human-review overlay: manual/verified DOIs must never be overwritten by
    # automatic re-resolution.  Only names whose reviews unanimously agree on
    # one verified DOI get it at the name level; mixed/rejected names keep
    # their automatic candidates for the review queue (record-level
    # overrides in apply_dois.py decide per recipe).
    try:
        _reviews = json.load(open(OVERRIDES_FILE,
                                  encoding='utf-8')).get('reviews', [])
    except Exception:
        _reviews = {}
    _reviews_by_name = {}
    for r in _reviews:
        _reviews_by_name.setdefault(r.get('cof_name'), []).append(r)

    doi_map, unmatched, weak = {}, [], []
    manual_count = 0
    for name in names:
        c = cache.get(name) or {}
        best = c.get('best')
        rvws = _reviews_by_name.get(name, [])
        ver = [r for r in rvws if r.get('status') == 'verified']
        if (ver and len({r.get('doi') for r in ver}) == 1
                and len(ver) == len(rvws)):
            r = ver[0]
            doi_map[name] = {
                'doi': r['doi'], 'title': r.get('title'),
                'year': r.get('year'), 'score': 99, 'match': 'manual',
                'journal': r.get('journal'), 'open_access': None,
                'pdf_url': None, 'source': 'manual', 'verified': True,
                'review_id': r.get('review_id'),
                'evidence': r.get('evidence'),
                'candidates': c.get('candidates', []),
            }
            manual_count += 1
            continue
        if not best:
            unmatched.append(name)
            continue
        if best['match'] != 'title':
            weak.append(name)
        doi_map[name] = {
            'doi': best['doi'], 'title': best['title'], 'year': best['year'],
            'score': best['score'], 'match': best['match'],
            'journal': best['journal'],
            'open_access': best['open_access'],
            'pdf_url': best['pdf_url'],
            'source': best.get('source', 'openalex'),
            'candidates': c.get('candidates', []),
        }

    json.dump(doi_map, open('doi_map.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    dois = sorted(set(v['doi'] for v in doi_map.values()))
    json.dump(dois, open('dois.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    oa = sum(1 for v in doi_map.values() if v['open_access'])
    with_pdf = sum(1 for v in doi_map.values() if v['pdf_url'])
    with open('doi_report.md', 'w', encoding='utf-8') as f:
        f.write('# cof_name -> DOI 反查报告\n\n')
        f.write('来源:OpenAlex(优先)→ Crossref → Semantic Scholar 三源;\n')
        f.write('每个名字每源只试一次(缓存记录 tried),配额恢复后重跑只补缺。\n')
        f.write('标题检索优先,无字面命中再全文兜底;match 只认名字以完整\n')
        f.write('单词边界出现在标题/摘要(COF 不匹配 cofactor,COF-1 不匹配\n')
        f.write('COF-10,TpPa-1 兼容 TpPa1 写法);短名(≤6 字符)须有 COF 语境\n')
        f.write('(covalent/framework/porous/cof);\n')
        f.write('单 token ≤3 字符(COF/CTF/PIA)视为不可解析直接跳过。\n')
        f.write('打分:标题 +5 / 摘要 +2 / COF 语境 +1 / 综述 -3;best <2 分\n')
        f.write('判为未找到。摘要命中**不等于**首次报道(应用/综述文也会提\n')
        f.write('到材料名),自动摘要命中只进入下方待审队列;人工验证 DOI 见\n')
        f.write('reviewed_doi_overrides.json(source=manual,不会被自动覆盖)\n\n')
        f.write('| 指标 | 数量 |\n|---|---|\n')
        f.write('| 唯一 cof_name | %d |\n' % len(names))
        f.write('| 找到 DOI | %d (%.1f%%) |\n'
                % (len(doi_map), 100.0 * len(doi_map) / max(len(names), 1)))
        f.write('| 标题命中(高置信) | %d |\n' % (len(doi_map) - len(weak)))
        f.write('| 摘要命中(需人工确认) | %d |\n' % len(weak))
        f.write('| 未找到/仅正文提及 | %d |\n' % len(unmatched))
        f.write('| 唯一 DOI | %d |\n' % len(dois))
        f.write('| 开放获取 | %d |\n' % oa)
        f.write('| 有直接 PDF 链接 | %d |\n\n' % with_pdf)
        f.write('## 摘要命中(需人工确认)\n\n')
        for n in weak:
            v = doi_map[n]
            f.write('- `%s` -> %s (%s, %s, %s)\n'
                    % (n, v['doi'], v['year'], v['journal'],
                       (v['title'] or '')[:70]))
        f.write('\n## 未找到\n\n')
        for n in unmatched:
            f.write('- `%s`\n' % n)
    print('\nDOI found: %d/%d (title %d, abstract %d, manual %d), unmatched %d'
          % (len(doi_map), len(names), len(doi_map) - len(weak) - manual_count,
             len(weak), manual_count, len(unmatched)))
    print('unique DOIs: %d (OA %d, pdf_url %d)' % (len(dois), oa, with_pdf))
    print('-> doi_map.json / dois.json / doi_report.md')


if __name__ == '__main__':
    main()
