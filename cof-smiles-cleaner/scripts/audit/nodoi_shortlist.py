# -*- coding: utf-8 -*-
"""Give every provenance-less row a SHORTLIST of candidate DOIs, then let the fine
pass choose one of them.

1561 rows carry no DOI and no title - only a name, its monomers and its conditions.
The hunt so far asked a yes/no question of one candidate at a time ("which cached
paper MAKES this?"), and the answer was increasingly "none of them" (measured
2026-10-30: 200 rows with a making hit, 513 mentioned-only, 827 absent from the
corpus). A row whose true paper is not on disk cannot be answered that way, and a
single guess is worse than no guess: it decides the download for one paper when
three are plausible.

So this tool stops deciding and starts *ranking*. Every source that can name a
candidate contributes one tier per row, and each tier records why it thinks so:

  same-name-row    a different row already cites a DOI for this exact material name
                   (+5, and it is the cheapest true lead in the whole file: the
                   database itself says "the paper that made COF-X is this one")
  monomer-pair     the same two monomers, cited by some DOI (+1: real papers do
                   reuse a monomer pair, so this is a hint to read, not to write)
  corpus-making    `scan_nodoi_corpus.py` found the name as a product in a cached
                   document (+4, already passed the four sentence vetoes)
  citation-trail   the paper that MENTIONS this material cites a DOI within two
                   sentences, or Crossref resolves that citation (+2)
  crossref / openalex / epmc
                   a bibliographic search on the name (+0; these arrive as strings
                   with no sentence attached, and are only here to say "read this")

A row can therefore hang several DOIs, which is what the download stage needs and
what the write stage never sees: the write path stays one DOI per row, chosen by
`audit_body_candidates.audit_row` over the caches and then gate 1 + gate 2 + an
independent reader + gate 3. Rows that already carry a DOI are skipped outright -
a DOI is the user's to withdraw, never this tool's to swap.

Rank-separated pair files (`..._r1.json`, `..._r2.json`) are written in the shape
`noquote_evidence.py` reads, so the fine pass is that same tool, not a new one:
score rank-1 candidates first, then re-run on rank 2 for the rows rank 1 left at
`none`, and so on down the shortlist. The download list is the mirror image: the
candidates with no cache anywhere, most-waiting-row first.

Usage:
  python 工作_si_main/nodoi_shortlist.py                       # offline tiers only
  python 工作_si_main/nodoi_shortlist.py --network --limit 200  # + Crossref/OpenAlex/EPMC
"""
import argparse
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, '工作_si_main')
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, HERE)

sys.stdout.reconfigure(encoding='utf-8')

import textindex as T  # noqa: E402
from audit_body_candidates import name_patterns  # noqa: E402  (one name rule)
from condition_mismatch import squash  # noqa: E402

MAILTO = 'cof-audit@users.noreply.github.com'
REVIEW = re.compile(r'\b(review|progresses?|advances? in|outlook|perspective|'
                    r'state of the art|recent advances|research progress)\b')
# a candidate is only "on disk" if the index can hand back readable text for it
WEIGHTS = {'same-name-row': 5, 'corpus-making': 4, 'web': 3,
           'monomer-pair': 1, 'citation-trail': 2, 'crossref': 0, 'openalex': 0,
           'epmc': 0}
TITLE_NAMES = 6      # the material's own name is in the article title
ABSTRACT_NAMES = 3   # ... or in whatever abstract/snippet the source returned
CONTEXT_COF = 2      # the text says "covalent organic framework"
MONOMER_MAX = 4


def newest(pattern, exclude=()):
    # by mtime, not by name: `_nodoi_mention_queue_20261029.json` sorts after the
    # 10-30 files it replaced, so a name sort hands the tool last week's answer.
    # `exclude` exists because that same rule bites prefixes: `_nodoi_scan_diff_*`
    # is a *text* report about the scan, and on 2026-10-31 it was the newest file
    # matching `_nodoi_scan_*.json`, so the default handed the tool prose to parse
    # and it died on line 1.
    fs = [f for f in glob.glob(os.path.join(DATA, pattern))
          if not any(x in os.path.basename(f) for x in exclude)]
    return max(fs, key=os.path.getmtime) if fs else ''


STEM_DOI = re.compile(r'^(10\.\d+)_(.+)$')


def stem_to_doi(stem):
    m = STEM_DOI.match(stem or '')
    return '%s/%s' % (m.group(1), m.group(2)) if m else ''


def ligkey(name):
    return re.sub(r'[^a-z0-9]', '', (name or '').lower())


def load_rows(path):
    data = json.load(open(path, encoding='utf-8'))
    return data['data'] if isinstance(data, dict) and 'data' in data else data


def on_disk(doi):
    stem = doi.replace('/', '_')
    return {'body': bool(T.texts(stem, T.MAIN)), 'si': bool(T.texts(stem, T.SI))}


def offline_tiers(rows, scan_path, mention_path):
    """idx -> {doi: {'tiers': [...], 'why': [...]}} from the things we already hold."""
    cand = {}

    def add(i, doi, tier, why):
        if not doi:
            return
        c = cand.setdefault(i, {}).setdefault(doi, {'tiers': [], 'why': []})
        if tier not in c['tiers']:
            c['tiers'].append(tier)
            c['why'].append(why)

    # tier: the database's own answer - another row for this material name cites a DOI
    by_name = {}
    for r in rows:
        doi = (r.get('paper_doi') or '').strip()
        if doi:
            by_name.setdefault(ligkey(r.get('cof_name')), set()).add(doi)
    # tier: the same pair of monomers, used only as a reading hint
    by_monomers = {}
    for r in rows:
        doi = (r.get('paper_doi') or '').strip()
        ns = sorted({ligkey(l.get('name')) for l in (r.get('ligands') or [])} - {''})
        if doi and len(ns) == 2:
            by_monomers.setdefault(tuple(ns), set()).add(doi)

    for i, r in enumerate(rows):
        if (r.get('paper_doi') or '').strip():
            continue
        key = ligkey(r.get('cof_name'))
        for doi in sorted(by_name.get(key, ())):
            add(i, doi, 'same-name-row', '库内同名行已引该 DOI')
        ns = sorted({ligkey(l.get('name')) for l in (r.get('ligands') or [])} - {''})
        if len(ns) == 2:
            for doi in sorted(by_monomers.get(tuple(ns), ())):
                add(i, doi, 'monomer-pair', '同一对单体被该 DOI 的行引用')

    if scan_path and os.path.exists(scan_path):
        # `scan_nodoi_corpus.py` reports its hits as documents, not DOIs: each entry
        # is {role, kind, stem, quote}, and the stem is the cache name of the paper
        # that makes the material - which is the lead worth keeping
        for e in json.load(open(scan_path, encoding='utf-8')).get('detail', []):
            if e.get('status') not in ('corroborated', 'made-uncorroborated'):
                continue
            for hit in e.get('dois') or []:
                doi = hit.get('doi') or stem_to_doi(hit.get('stem') or '')
                if not doi:
                    continue
                add(int(e['idx']), doi, 'corpus-making',
                    '盘上文档把它当产物合成（%s，%s）' % (hit.get('role') or '?',
                                                  hit.get('kind') or '?'))

    if mention_path and os.path.exists(mention_path):
        q = json.load(open(mention_path, encoding='utf-8')).get('queue') or []
        for e in q:
            for doi in (e.get('trail_dois') or [])[:4]:
                add(int(e['idx']), doi, 'citation-trail', '提到它的论文在两句内引了该 DOI')
    return cand


def hits_of(entry):
    """A cached answer's hits, in either shape it was ever written.

    Before 2026-10-31 an answer was the bare hit list; now it is
    `{'sources': [...], 'hits': [...]}` because re-asking a name has to be
    justified by what the earlier run actually queried. A run started under the
    old code still writes lists, so the reader must not assume the dict.
    """
    if not entry:
        return []
    return entry['hits'] if isinstance(entry, dict) else entry


def _covered(entry, wanted):
    """Did a cached answer already ask every source this run wants?"""
    if not entry:
        return False
    if isinstance(entry, list):
        # the old shape records no denominator, but every hit names the source
        # that found it, so a list can prove coverage only when it holds a hit
        # from each source wanted - anything else is re-asked
        return set(wanted) <= {t for h in entry for t in (h.get('tiers') or [])}
    return all(s in entry['sources'] for s in wanted)


def http_json(url, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={'User-Agent': 'cof-audit/1.0 (mailto:%s)' % MAILTO})
            with urllib.request.urlopen(req, timeout=30) as fh:
                return json.load(fh)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429) and n < tries - 1:
                time.sleep(2 + 3 * n)   # a polite retry, not a hammering
                continue
            return {'_error': 'HTTP %s' % exc.code}
        except Exception as exc:  # noqa: BLE001  (a dead source is a finding, not a crash)
            return {'_error': repr(exc)[:80]}
    return {'_error': 'unreachable'}


def clean_title(t):
    return squash(re.sub(r'<[^>]+>', '', t or '')).lower()


def search_crossref(name):
    url = ('https://api.crossref.org/works?rows=8&mailto=%s&query.bibliographic=%s'
           % (MAILTO, urllib.parse.quote('%s covalent organic framework' % name)))
    out = []
    for it in (http_json(url).get('message', {}) or {}).get('items', []) or []:
        out.append({'doi': (it.get('DOI') or '').lower(),
                    'title': clean_title((it.get('title') or [''])[0]),
                    'abstract': clean_title(it.get('abstract', '')),
                    'year': (it.get('issued', {}).get('date-parts', [[None]])[0] or [None])[0]})
    return [o for o in out if o['doi']]


def search_openalex(name):
    url = ('https://api.openalex.org/works?per-page=8&mailto=%s&filter=type:article&search=%s'
           % (MAILTO, urllib.parse.quote('"%s" covalent organic framework' % name)))
    out = []
    for it in http_json(url).get('results', []) or []:
        doi = (it.get('doi') or '').replace('https://doi.org/', '').lower()
        inv = it.get('index_abstract') or {}
        snippet = ' '.join(inv.get(k) or '' for k in sorted(inv))
        out.append({'doi': doi, 'title': clean_title(it.get('title')),
                    'abstract': clean_title(snippet),
                    'year': it.get('publication_year')})
    return [o for o in out if o['doi']]


def search_epmc(name):
    q = '"%s" AND ("covalent organic framework" OR "COF")' % name
    url = ('https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json'
           '&pageSize=8&resultType=lite&query=%s' % urllib.parse.quote(q))
    out = []
    for it in http_json(url).get('resultList', {}).get('result', []) or []:
        doi = (it.get('doi') or '').lower()
        if doi:
            out.append({'doi': doi, 'title': clean_title(it.get('title')),
                        'abstract': '', 'year': it.get('pubYear')})
    return out


NETWORK = {'crossref': search_crossref, 'openalex': search_openalex, 'epmc': search_epmc}


def score(row, cand):
    """Attach the name/title evidence a search result carries to a candidate."""
    pats, _core = name_patterns(row.get('cof_name') or '')
    ligs = [ligkey(l.get('name')) for l in (row.get('ligands') or [])]
    pts, why = 0, []
    hay = '%s %s' % (cand.get('title', ''), cand.get('abstract', ''))
    hay_key = re.sub(r'[^a-z0-9]', '', hay)
    if any(p.search(cand.get('title', '')) for p in pats):
        pts += TITLE_NAMES
        why.append('标题点名该材料(+%d)' % TITLE_NAMES)
    elif any(p.search(hay) for p in pats):
        pts += ABSTRACT_NAMES
        why.append('题名/摘要含该材料名(+%d)' % ABSTRACT_NAMES)
    if 'covalent organic framework' in hay:
        pts += CONTEXT_COF
    hit_ligs = sum(1 for l in ligs if l and l in hay_key)
    if hit_ligs:
        pts += min(MONOMER_MAX, 2 * hit_ligs)
        why.append('题名/摘要含 %d 个本行单体(+%d)' % (hit_ligs, min(MONOMER_MAX, 2 * hit_ligs)))
    if REVIEW.search(cand.get('title', '')):
        pts -= 4
        why.append('标题像综述(-4)')
    return pts, why


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(DATA, 'cof_data_smiles_dois.json'))
    ap.add_argument('--scan', default=newest('_nodoi_scan_*.json', exclude=('_diff_', '_log_')))
    ap.add_argument('--mention', default=newest('_nodoi_mention_*.json'))
    ap.add_argument('--out', default=os.path.join(
        DATA, '_nodoi_shortlist_%s.json' % time.strftime('%Y%m%d')))
    ap.add_argument('--pairs-prefix', default='', help='write ..._r1/_r2/_r3.json here')
    # a bibliographic search leg: `nodoi_web_queries.py` writes the strings, a person
    # or a search agent answers, `nodoi_web_intake.py` vets the answer into this shape.
    # It is a tier like any other - it buys a candidate, never a write.
    ap.add_argument('--web', default='', help='leads file from nodoi_web_intake.py')
    ap.add_argument('--download', default='')
    ap.add_argument('--table', default='')
    ap.add_argument('--network', action='store_true',
                    help='also ask Crossref / OpenAlex / Europe PMC (slow, cached)')
    ap.add_argument('--sources', default='crossref,openalex,epmc')
    ap.add_argument('--limit', type=int, default=0, help='only the first N rows')
    ap.add_argument('--cache', default=os.path.join(DATA, '_nodoi_shortlist_queries.json'))
    ap.add_argument('--top', type=int, default=5)
    ap.add_argument('--sleep', type=float, default=0.5)
    a = ap.parse_args()

    rows = load_rows(a.db)
    todo = [i for i, r in enumerate(rows) if not (r.get('paper_doi') or '').strip()]
    print('rows %d | without a DOI %d | with a name %d'
          % (len(rows), len(todo), sum(1 for i in todo
                                       if (rows[i].get('cof_name') or '').strip())))
    if a.scan:
        print('  scan artefact   :', os.path.basename(a.scan))
    if a.mention:
        print('  mention artefact:', os.path.basename(a.mention))

    cand = {i: {} for i in todo}
    for i, per in offline_tiers(rows, a.scan, a.mention).items():
        if i in cand:
            for doi, e in per.items():
                cand[i].setdefault(doi, {'tiers': [], 'why': []})
                for k in ('tiers', 'why'):
                    for v in e[k]:
                        if v not in cand[i][doi][k]:
                            cand[i][doi][k].append(v)

    if a.web and os.path.exists(a.web):
        leads = json.load(open(a.web, encoding='utf-8'))
        n_web = 0
        for c in leads.get('rows') or []:
            i = int(c['idx'])
            if i not in cand:
                continue                       # the row has a DOI since the search ran
            e = cand[i].setdefault(c['doi'], {'tiers': [], 'why': []})
            if 'web' not in e['tiers']:
                e['tiers'].append('web')
                n_web += 1
            e['why'].append('web lead: %s (%s, conf %s)' % (
                c.get('hit_query') or c.get('url') or '', c.get('host') or '?',
                c.get('confidence') or '-'))
            # the reporter's title is what lets `score()` see a name-in-title signal
            # without a download; the snippet is kept for the review table only
            if c.get('title') and not e.get('title'):
                e['title'] = c['title']
            e.setdefault('web_snippet', c.get('snippet') or '')
        print('  web leads     : %s -> %d candidate DOI(s) added'
              % (os.path.basename(a.web), n_web))

    qcache = json.load(open(a.cache, encoding='utf-8')) if os.path.exists(a.cache) else {}
    asked = fresh = 0
    if a.network:
        srcs = [(n, NETWORK[n]) for n in a.sources.split(',') if n in NETWORK]
        wanted = [n for n, _ in srcs]
        names = []
        for i in todo:
            nm = (rows[i].get('cof_name') or '').strip()
            # a cached answer only counts when it covers every source this run asks
            # for, or widening --sources later would silently reuse the old subset
            if nm and nm not in names and not _covered(qcache.get(nm), wanted):
                names.append(nm)
        if a.limit:
            names = names[:a.limit]
        print('  network: %d names to ask (%d already answered in the cache)'
              % (len(names), sum(1 for i in todo
                                 if (rows[i].get('cof_name') or '').strip() in qcache)))
        for n, nm in enumerate(names, 1):
            hits = {}
            for src_name, fn in srcs:
                for c in fn(nm) or []:
                    e = hits.setdefault(c['doi'], {'doi': c['doi'],
                                                   'title': c['title'],
                                                   'abstract': c.get('abstract', ''),
                                                   'year': c.get('year'), 'tiers': []})
                    if src_name not in e['tiers']:
                        e['tiers'].append(src_name)
                time.sleep(a.sleep)
            qcache[nm] = {'sources': wanted,
                          'hits': sorted(hits.values(), key=lambda x: x['doi'])}
            fresh += 1
            if n % 25 == 0 or n == len(names):
                print('    queried %d/%d names' % (n, len(names)))
                json.dump(qcache, open(a.cache, 'w', encoding='utf-8'),
                          ensure_ascii=False, indent=0)
        for i in todo:
            nm = (rows[i].get('cof_name') or '').strip()
            for c in hits_of(qcache.get(nm)):
                e = cand[i].setdefault(c['doi'], {'tiers': [], 'why': []})
                for t in c['tiers']:
                    if t not in e['tiers']:
                        e['tiers'].append(t)
                e['title'] = c.get('title') or ''
                e['abstract'] = c.get('abstract') or ''
                e['year'] = c.get('year')
        json.dump(qcache, open(a.cache, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        asked = len(names)

    out, download = {}, {}
    for i in todo:
        ranked = []
        for doi, e in cand[i].items():
            pts, why = score(rows[i], e) if (e.get('title') or e.get('abstract')) else (0, [])
            tier_pts = sum(WEIGHTS.get(t, 0) for t in e['tiers'])
            d = on_disk(doi)
            ranked.append({'doi': doi, 'score': tier_pts + pts, 'tier_score': tier_pts,
                           'text_score': pts, 'tiers': e['tiers'],
                           'why': e['why'] + why, 'title': (e.get('title') or '')[:200],
                           'body_on_disk': d['body'], 'si_on_disk': d['si'],
                           'readable': d['body'] or d['si']})
        ranked.sort(key=lambda x: (-x['score'], not x['readable'], x['doi']))
        if ranked:
            out[str(i)] = {'idx': i, 'cof_name': rows[i].get('cof_name'),
                           'candidates': ranked[:a.top]}
            for c in ranked[:a.top]:
                if not c['readable']:
                    download.setdefault(c['doi'], []).append(i)

    with_cand = len(out)
    readable = sum(1 for v in out.values() if any(c['readable'] for c in v['candidates']))
    rep = {'at': time.strftime('%Y-%m-%d %H:%M'), 'db': os.path.basename(a.db),
           'scan': os.path.basename(a.scan), 'mention': os.path.basename(a.mention),
           'network': bool(a.network), 'names_queried_this_run': asked,
           'names_answered_ever': len(qcache),
           'rows_without_doi': len(todo), 'rows_with_a_candidate': with_cand,
           'rows_with_a_readable_candidate': readable,
           'rows_with_no_candidate': len(todo) - with_cand,
           'download_dois': len(download),
           'tiers': {t: sum(1 for v in out.values() for c in v['candidates']
                            if t in c['tiers']) for t in WEIGHTS},
           'rows': out, 'download': {d: sorted(v) for d, v in
                                     sorted(download.items(), key=lambda kv: -len(kv[1]))}}
    json.dump(rep, open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

    for rank in (1, 2, 3):
        entries = []
        for v in out.values():
            if len(v['candidates']) < rank:
                continue
            c = v['candidates'][rank - 1]
            if not c['readable']:
                continue
            entries.append({'idx': v['idx'], 'doi': c['doi'],
                            'cof_name': v['cof_name'], 'source': '',
                            'score': c['score'], 'tiers': c['tiers']})
        if a.pairs_prefix and entries:
            p = '%s_r%d.json' % (a.pairs_prefix, rank)
            json.dump({'rows': entries}, open(p, 'w', encoding='utf-8'),
                      indent=1, ensure_ascii=False)
            print('  pairs rank %d: %3d row/DOI pairs -> %s' % (rank, len(entries), p))
    if a.download:
        with open(a.download, 'w', encoding='utf-8') as fh:
            for doi, idxs in rep['download'].items():
                fh.write('%s\t%d\n' % (doi, len(idxs)))
        print('  download list: %s' % a.download)
    if a.table:
        with open(a.table, 'w', encoding='utf-8') as fh:
            fh.write('# 无 DOI 行的候选 DOI 短清单（%s）\n\n' % time.strftime('%Y-%m-%d'))
            fh.write('| 行 | 材料名 | 候选 DOI | 分 | 来源层 | 盘上可读 | 理由 |\n|---|---|---|---|---|---|---|\n')
            for v in sorted(out.values(), key=lambda x: -len(x['candidates'])):
                for c in v['candidates'][:3]:
                    fh.write('| %d | %s | %s | %d | %s | %s | %s |\n' % (
                        v['idx'], (v['cof_name'] or '')[:28], c['doi'], c['score'],
                        '+'.join(c['tiers']), '是' if c['readable'] else '否',
                        '；'.join(c['why'])[:110]))
        print('  table: %s' % a.table)

    print('nodoi shortlist: %d/%d rows have a candidate, %d of them readable now, '
          '%d DOIs to fetch' % (with_cand, len(todo), readable, len(download)))
    for t, n in sorted(rep['tiers'].items(), key=lambda kv: -kv[1]):
        print('  tier %-14s %5d candidates' % (t, n))
    print('verdict_shortlist_rows_with_candidate: %s' % ('yes' if with_cand else 'no'))
    print('verdict_shortlist_fine_check_ready: %d pairs (rank 1..3, text on disk)'
          % sum(1 for v in out.values() for c in v['candidates'][:3] if c['readable']))
    print('wrote %s' % a.out)


if __name__ == '__main__':
    main()
