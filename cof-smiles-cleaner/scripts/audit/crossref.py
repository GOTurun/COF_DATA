#!/usr/bin/env python3
"""Crossref title lookup, with the answers kept on disk.

Two scripts need the same thing: `verify_job_doi_identity.py` when a cache carries
no internal mark for the DOI the row cites, and `fix_cache_doi.py` before it moves
a file from one DOI to another. Both need it to be *external* corroboration - the
standing rule is that a re-judgement of a document's identity is only made when
something outside the file agrees, because a file name and a file's own banner can
both be wrong (the 2026-10-29 batch had a zip entry named
`10.1007/s40843-025-3950-x` that was `...-026-4165-1`).

`数据文件/_crossref_titles.json` is the point of putting this in one module: the
answer a decision was taken against stays on disk, so the verdict can be re-checked
without the network and a reviewer can see the exact string. A failed lookup is
returned as an error and is never written to the cache - a missing title must not
become a title that later runs believe.
"""
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, '数据文件', '_crossref_titles.json')
REPO_CACHE = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner', 'data',
                          '_crossref_titles.json')


def _read(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _load():
    """The working copy, seeded from the committed one.

    Committed so a fresh clone re-checks the same titles offline: a verdict that
    rested on an external lookup is only reproducible if the string it was taken
    against travels with it.
    """
    d = _read(REPO_CACHE)
    d.update(_read(CACHE))
    return d


def _save(d):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)


_TAG = re.compile(r'<[^>]+>')


def plain_title(s):
    """A Crossref title as a paper could actually be matched against it.

    Crossref returns JATS markup, pretty-printed: `Photosynthesis of H\\n
    <sub>2</sub>\\n O<sub>2</sub>`. Compared word by word with a document's own
    front matter, the literal word `sub` becomes a title word no publisher ever
    prints, so an honest identity mark is scored as a miss - measured on
    2026-10-31, 22 of the 79 cached titles carry markup and `10.1002/anie.202218868`
    failed gate 2's Crossref signal at 0.71 while its SI cover page reprinted
    exactly that title. Tags out, entities decoded, whitespace squashed; the
    subscript's *digit* survives, because `H2O2` is what the cover prints.

    Applied on read as well as on write, so answers cached before this fix are
    compared in the same spelling as new ones.
    """
    return re.sub(r'\s+', ' ', _TAG.sub('', html.unescape(s or ''))).strip()


def _get(url, tries=5):
    """GET with a wait between attempts, and the last failure reported.

    Crossref answers 429 to a shared IP that is also running the shortlist's
    widening pass, and one 429 in a gate is indistinguishable from "this
    document has no identity mark" unless the run says which it was. So: back
    off, retry a few times, and hand the caller the exception text to record.

    The original ladder (5/10/15 s) was measured against the shortlist's own
    request stream on 2026-10-31 and did not outlast it: 5 of 8 DOIs went out of a
    gate-2 run as `no_identity_mark` with a 429 as their only reason, and the same
    3 DOIs verified minutes later. A 429 is a queue, so wait like one - honour
    `Retry-After` when the server sends it, otherwise 30/60/90/120 s, capped at
    five minutes per sleep. A gate that blocks writes is allowed to take a
    minute; a gate that guesses is not.
    """
    last = None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'COF-audit/1.0 (mailto:research@example.org)'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except (urllib.error.HTTPError, urllib.error.URLError, OSError,
                ValueError) as exc:
            last = exc
            code = getattr(exc, 'code', 0)
            if code not in (403, 429, 500, 502, 503) or n == tries - 1:
                break
            wait = 5 * (n + 1) if code == 403 else 30 * (n + 1)
            retry_after = (getattr(exc, 'headers', None) or {}).get('Retry-After')
            if retry_after:
                try:
                    wait = max(wait, int(float(retry_after)))
                except ValueError:
                    pass
            time.sleep(min(wait, 300))
    return last


def _resolver(doi):
    """Crossref's own record for this DOI, asked through the DOI resolver.

    Same registry, different door. `api.crossref.org` throttles per IP and this IP
    runs the shortlist's widening pass beside the audit, so on 2026-10-31 a gate-2
    round lost rows to `HTTP Error 429` while the identical metadata was being
    served - unthrottled - by `doi.org`'s content negotiation, which answers a
    Crossref-registered DOI with Crossref's CSL-JSON record. Only the transport
    changes: the string a verdict rests on is still the registry's, not the
    document's and not a guess, so it belongs in the same cache and the same gate.

    Returns the parsed record, or the exception, or None when the resolver answers
    with something that is not Crossref's JSON (a publisher's own page, which
    content negotiation may hand over for a DOI registered outside Crossref).
    """
    url = 'https://doi.org/' + urllib.parse.quote(doi, safe='')
    got = _get(url, tries=2)
    if isinstance(got, Exception):
        return got
    if not isinstance(got, dict):
        return None
    if not (got.get('title') or got.get('DOI')):
        return None
    return got


def title(doi, offline=False):
    """(title, source) where source is 'cached', 'fetched', 'fetched-resolver',
    'error', or 'offline'.

    On 'error' the first half of the tuple is the failure text, so the caller can
    put the reason (usually `HTTP Error 429`) into its report instead of leaving a
    blocked row looking like an unmarked document.

    Never raises: an audit run must still finish, and report that the external
    check could not be made, rather than dying halfway through a batch.
    """
    cached = _load()
    if doi in cached:
        return plain_title(cached[doi]), 'cached'
    if offline:
        return '', 'offline'
    url = 'https://api.crossref.org/works/' + urllib.parse.quote(doi, safe='')
    # How long to knock on the throttled door before using the unthrottled one.
    # A run that shares this IP with the shortlist's widening pass can spend ten
    # minutes per DOI on the default ladder, so a gate-2 round measured on
    # 2026-10-31 was killed mid-flight and re-run with `CROSSREF_TRIES=2`: the
    # titles it needed came back through the resolver in under a minute each. The
    # metadata is the same either way, so the only thing shortened is the waiting.
    got = _get(url, tries=int(os.environ.get('CROSSREF_TRIES', '5') or 5))
    if isinstance(got, Exception):
        alt = _resolver(doi)
        if isinstance(alt, Exception):
            return ('crossref failed: %s (resolver too: %s)' % (got, alt), 'error')
        got = alt
        via = 'fetched-resolver'
    else:
        via = 'fetched'
    if got is None:
        return ('crossref failed: the resolver answered but not with a metadata '
                'record for %s' % doi), 'error'
    msg = (got or {}).get('message', {}) or {}
    # api.crossref.org wraps the work in {"message": {...}}; the resolver's
    # CSL-JSON is the record itself, with `title` as a plain string.
    t = plain_title((msg.get('title') or [''])[0]) or plain_title(
        got.get('title') if isinstance(got.get('title'), str) else '')
    if not t:
        return '', 'error'
    d = _load()
    d[doi] = t
    _save(d)
    return t, via


def summary():
    d = _load()
    return {'cached_dois': len(d), 'file': os.path.relpath(CACHE, ROOT).replace(os.sep, '/')}


BIB = os.path.join(ROOT, '数据文件', '_crossref_bibsearch.json')
REPO_BIB = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner', 'data',
                        '_crossref_bibsearch.json')


def _bib_load():
    d = _read(REPO_BIB)
    d.update(_read(BIB))
    return d


def search_bib(query, rows=3, offline=False):
    """Crossref bibliographic search: the reference-list string in, candidates out.

    A reference entry in a COF paper almost never prints a DOI - it prints
    `J.-R. Wang, ... Nat. Commun. 2024, 15.` Crossref's `query.bibliographic`
    resolves exactly that string, so a citation in a reference list is a route to
    the paper to fetch. Returns a list of dicts (doi/title/journal/year/volume),
    possibly empty. Errors are NOT cached, so a failed lookup is retried next run
    instead of being remembered as "nothing found".
    """
    cached = _bib_load()
    if query in cached:
        return [dict(it, title=plain_title(it.get('title') or ''))
                for it in cached[query]], 'cached'
    if offline:
        return [], 'offline'
    url = ('https://api.crossref.org/works?rows=%d&select=DOI,title,container-title,'
           'issued,volume,page,author&query.bibliographic=' % rows
           + urllib.parse.quote(query[:300]))
    got = _get(url)
    if isinstance(got, Exception):
        return [], 'error'
    items = (got or {}).get('message', {}).get('items', []) or []
    out = [{'doi': (it.get('DOI') or '').lower(),
            'title': plain_title((it.get('title') or [''])[0]),
            'journal': (it.get('container-title') or [''])[0],
            'year': ((it.get('issued') or {}).get('date-parts') or [[None]])[0][0],
            'volume': it.get('volume') or '', 'page': it.get('page') or '',
            # the reference entry never prints the title, so the only name that
            # can confirm a hit is the author list; without it a volume+year
            # match returns whatever Crossref ranks first, which has been an
            # unrelated self-driving-car paper in Nat. Commun. 15 (2024)
            'authors': [a.get('family') or a.get('name') or ''
                        for a in (it.get('author') or [])]}
           for it in items if it.get('DOI')]
    if out:
        d = _bib_load()
        d[query] = out
        os.makedirs(os.path.dirname(BIB), exist_ok=True)
        with open(BIB, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
    return out, ('fetched' if out else 'empty')
