# -*- coding: utf-8 -*-
"""Ask Europe PMC which open-access articles contain a provenance-less COF's name,
and hand the ones worth reading to the body intake.

Why this exists (measured 2026-10-30): the on-disk corpus is spent for the reverse
scan. A re-scan left **10 rows** in the queue and `audit_verdict_filter.py` said
`0 of 10 may be written` - all ten are rows a second reader already refused. The
mention trail's 14 leads answered `0 bodies landed, 7 blocked behind a login, 7
refused as suspect trails`. So the remaining 1565 rows without provenance need
**documents we do not have**, and the only unblocked source is the open-access
corpus Europe PMC indexes and renders.

This is a front door, not an evidence step. EPMC searches full text, so a hit means
"this article contains the string", which is the same pre-filter the corpus scan
uses before it reads a sentence - and a mention is not a make. Therefore:

    tier `title-names-it`     the name is in the article title: a paper about this
                              material. Queued.
    tier `full-text-only`     the name is somewhere inside. NOT queued unless
                              `--include-fulltext`, because that is how a review
                              article that cites a material becomes a 4 MB download.

Nothing is decided here. The queued DOI goes to `nodoi_body_intake.py --list`, which
answers the open channels and applies the standing intake gate (`%PDF`/`PK`/OLE and
>= 10 KB, canonical name, never over an existing name); then the existing chain
(intake rename -> extract -> scan -> gate 1 -> gate 2 -> pack -> 6b readers -> gate 3)
does the rest. **A row can still only be written from a document that has landed, been
parsed, and passed the three gates with a second reader.**

A DOI already on disk is counted `already-held` and never queued: `textindex` is asked
through the index (`T.texts` / `T.pdfs`), not by globbing a folder, so the answer is
the same one every other tool gives. DOI shape and the Wiley double-DOI collapse come
from `build_nodoi_mention_queue`, shared import, cannot drift.

Search answers are cached in `数据文件/_epmc_namesearch.json` and committed, so a later
run reproduces offline and a name already searched is skipped unless `--redo` (a batch
that re-asked yesterday's questions buys nothing and hides the names still unasked).

Usage:
  python 工作_si_main/epmc_name_candidates.py --shape-census
  python 工作_si_main/epmc_name_candidates.py --names-until 30 --per-name 3 \
      --out 数据文件/_epmc_candidates_<date>.json \
      --list 数据文件/_epmc_fetch_list_<date>.txt \
      --paywalled 数据文件/_epmc_closed_<date>.txt \
      --review 数据文件/_epmc_review_<date>.md
  ... --include-fulltext        # also queue the "name appears inside" tier
"""
import argparse
import datetime
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8')

import textindex as T                                   # noqa: E402
from build_nodoi_mention_queue import (canonical_doi, plausible_doi, publisher)  # noqa: E402

REST = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
COF_WORDS = re.compile(r'covalent organic framework|\bCOFs?\b|porous organic', re.I)
# A blob that can only be a sample label: it carries a digit or a run of capitals, and
# it is not the generic word that sits after the label and describes its form.
COMMON = re.compile(r'^(cofs?|frameworks?|membranes?|films?|foams?|powders?|gels?|'
                    r'nanosheets?|nanoparticles?|microparticles?|particles?|crystals?|'
                    r'composites?|thin|standalone|free|standing|on|in|at|to|of|for|the|'
                    r'a|an|and|with|without|based|via|using|from|by|its|their)$', re.I)
CODE_RX = re.compile(r'^[A-Za-z0-9][A-Za-z0-9\-_/@()\[\]\+·≡]*$')


def base_name(row):
    return ((row.get('cof_name') or '').split(' (')[0]).strip()


def is_code(tok):
    t = tok.strip('.,()[]')
    if not t or COMMON.match(t):
        return False
    if not CODE_RX.match(t):
        return False
    return bool(re.search(r'\d', t) or re.search(r'[A-Z]{3,}', t))


def code_blob(name):
    """The longest run of adjacent label-shaped tokens in a row's `cof_name`."""
    best = ''
    for part in re.split(r'[\s,;]+', name):
        toks = part.split()
        i = 0
        while i < len(toks):
            if is_code(toks[i]):
                j = i
                while j + 1 < len(toks) and is_code(toks[j + 1]):
                    j += 1
                run = ' '.join(toks[i:j + 1])
                if len(run) > len(best):
                    best = run
                i = j + 1
            else:
                i += 1
    return best


def ask_for(name):
    """Return (query, shape): the string to search and why it is that string.

    Measured on the first 40 names this tool asked - `names with an OA record: 4`,
    `queued to land: 0` - and the table showed the reason: the pool is not all sample
    labels. `Anionic COF for organic pollutant`, `Mechanochemical COF for U(VI) remo`,
    `Isoreticular COFs based on TP` are truncated descriptions of what a row is about,
    and a phrase query for a string no paper ever printed returns 0 hits, which the
    cache then books as tried: one bad ordering turns into a permanent null. So a
    description is asked by its label (`Free-standing ACOF-1 membrane` -> `ACOF-1`),
    and a description with no label in it is reported, not asked.
    """
    whole = name.strip()
    ts = whole.split()
    if all(is_code(t) for t in ts):          # every token is a label: ask the name
        return whole, 'label'
    blob = code_blob(whole)                  # `HBAB-TAPA-COF Powder` -> `HBAB-TAPA-COF`
    if len(blob) >= 5:
        return blob, 'core-token'
    if len(ts) <= 2:                         # short enough that the phrase can be a title
        return blob or whole, 'label'
    return '', 'unsearchable'


def name_in(title, name):
    """Whole-token containment, the scan's own separator-free spelling."""
    parts = [re.escape(p) for p in re.split(r'[\s\-_]+', name) if p]
    rx = re.compile(r'[\s\-_]?' + r'[\s\-_]'.join(parts) + r'(?![A-Za-z0-9])', re.I)
    return bool(rx.search(title or ''))


def holding(doi):
    stem = doi.replace('/', '_', 1)
    return bool(T.texts(stem, T.MAIN) or T.texts(stem, T.SI)
                or T.pdfs(stem, T.MAIN) or T.pdfs(stem, T.SI))


def epmc_search(query, page_size=25):
    from curl_cffi import requests as cr
    import urllib.parse
    u = (REST + '?query=' + urllib.parse.quote(query)
         + '&format=json&resultType=core&pageSize=%d' % page_size)
    try:
        r = cr.get(u, impersonate='chrome', timeout=90)
    except Exception as e:                    # ebi.ac.uk drops TLS sessions; a 70-name
        return None, 'raised %s' % type(e).__name__  # batch must not die at name 41
    if r.status_code != 200:
        return None, 'http %d' % r.status_code
    try:
        d = r.json()
    except Exception:
        return None, 'not-json'
    return d, ''


def records(d, oa_only=True):
    out = []
    for rec in (d.get('resultList') or {}).get('result') or []:
        doi = (rec.get('doi') or '').strip()
        title = re.sub(r'\s+', ' ', rec.get('title') or '')
        pmcid = rec.get('pmcid') or ''
        oa = rec.get('isOpenAccess') == 'Y'
        # A PMCID is renderable through `articles/<PMCID>?pdf=render` even when the
        # isOpenAccess flag reads N: that flag means "the publisher sold it", not "Europe
        # PMC cannot open it" - the author manuscript in the PMC mirror renders anyway.
        renderable = bool(pmcid)
        if oa_only and not (oa and pmcid):
            continue                      # the fetch tier is open-access text only
        if doi and not plausible_doi(canonical_doi(doi)):
            continue                      # a truncated capture is not a DOI
        out.append({'doi': canonical_doi(doi) if doi else '', 'pmcid': pmcid,
                    'oa': oa, 'renderable': renderable,
                    'title': title, 'journal': rec.get('journalTitle') or '',
                    'year': rec.get('pubYear') or '',
                    'render': 'https://europepmc.org/articles/%s?pdf=render' % pmcid})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(DATA, 'cof_data_smiles_dois.json'))
    ap.add_argument('--cache', default=os.path.join(DATA, '_epmc_namesearch.json'))
    ap.add_argument('--out', help='candidate JSON (one record per string asked)')
    ap.add_argument('--list', help='a nodoi_body_intake.py --list sheet')
    ap.add_argument('--review', help='the review table')
    ap.add_argument('--paywalled',
                    help='DOIs Europe PMC indexes but has no open text for: a person to obtain')
    ap.add_argument('--names-until', type=int, default=30,
                    help='how many names this run may ask about')
    ap.add_argument('--per-name', type=int, default=3, help='candidates kept per name')
    ap.add_argument('--include-fulltext', action='store_true')
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--sleep', type=float, default=0.4)
    ap.add_argument('--dry', action='store_true', help='answer from the cache only')
    ap.add_argument('--shape-census', action='store_true',
                    help='print what the unasked pool is made of and stop: no network')
    a = ap.parse_args()
    # the three artefacts stay mandatory for a real run: an ask that writes no table is
    # an ask nobody can be held to later, and the only run allowed to write nothing is
    # the one that says so by being the census.
    if not a.shape_census and not (a.out and a.list and a.review):
        ap.error('--out, --list and --review are required unless --shape-census')

    rows = json.load(open(a.db, encoding='utf-8'))
    # the row is the unit, not the spelling: two rows may share a name and a search
    # answers for both, and the sheet has to say how many rows each DOI is worth
    todo = {}
    for i, r in enumerate(rows):
        if (r.get('paper_doi') or '').strip():
            continue
        nm = base_name(r)
        if len(nm) < 3:
            continue
        todo.setdefault(nm.lower(), []).append((i, nm))
    cache = json.load(open(a.cache, encoding='utf-8')) if os.path.exists(a.cache) else {}

    pool = {}
    for v in todo.values():
        for i, nm in v:
            pool.setdefault(nm, set()).add(i)
    names = [{'name': nm, 'rows': sorted(idxs), **dict(zip(('query', 'shape'),
                                                            ask_for(nm)))}
             for nm, idxs in pool.items()]
    census = {}
    for n in names:
        c = census.setdefault(n['shape'], {'names': 0, 'rows': 0, 'eg': []})
        c['names'] += 1
        c['rows'] += len(n['rows'])
        if len(c['eg']) < 8:
            c['eg'].append('%s -> %r' % (n['name'][:38], n['query']))
    if a.shape_census:
        print('pool: %d names / %d rows with no provenance'
              % (len(names), sum(len(n['rows']) for n in names)))
        for shp in ('label', 'core-token', 'unsearchable'):
            c = census.get(shp, {'names': 0, 'rows': 0, 'eg': []})
            print('  %-13s %5d names %6d rows | %s'
                  % (shp, c['names'], c['rows'], '; '.join(c['eg'][:4])))
        return 0

    # Which name is worth asking about first, measured on the first 12 this tool ran:
    # `AZO-1`, `CCF-1`, `CPF-1` are five-character labels that also exist as sample codes
    # in the biology literature, and the three candidates the title screen let through
    # were Aging Cell and BMC Complementary Medicine. So ask about the names that cannot
    # mean anything else first - one that says COF, then the longest.
    by_query = {}
    for n in names:
        if not n['query']:
            continue
        q = by_query.setdefault(n['query'].lower(),
                                {'query': n['query'], 'rows': set(), 'names': [],
                                 'shapes': set()})
        q['rows'].update(n['rows'])
        q['names'].append(n['name'])
        q['shapes'].add(n['shape'])
    order = sorted(by_query.values(),
                   key=lambda u: (0 if re.search(r'cof|framework', u['query'], re.I) else 1,
                                  -len(u['query']), u['query']))
    # A string counts as asked only when BOTH halves answered: an ask whose paywalled
    # probe errored is half a question, and re-running it must not be booked as done.
    asked = [u for u in order if a.redo or any(
        cache.get(u['query'].lower(), {}).get(k) is None
        for k in ('hit_count', 'hit_count_all'))]
    batch = asked[:a.names_until]

    results, queued, already_held, homonyms, outside = [], {}, 0, 0, {}
    tiers = {'title-names-it': 0, 'full-text-only': 0}
    for u in batch:
        name, idxs = u['query'], sorted(u['rows'])
        q = '"%s" AND OPEN_ACCESS:Y' % name
        d, err = (None, 'cached-only run')
        if not a.dry:
            d, err = epmc_search(q)
            time.sleep(a.sleep)
        if d is None:
            if not a.dry:
                cache.setdefault(name.lower(), {})['error'] = err
            results.append({'name': name, 'rows': idxs, 'shape': '+'.join(sorted(u['shapes'])),
                            'row_names': u['names'][:3], 'error': err})
            continue
        recs = records(d)
        # A title that prints the name is not enough: `CCF-1` is also a cell line and
        # `AZO-1` a dye batch code. The title has to place the material in this literature
        # as well, which is the same COF-context signal `resolve_dois.py` scores candidates
        # on - without it the download list fills with biology.
        titled = [r for r in recs if r['doi'] and name_in(r['title'], name)]
        named = [r for r in titled if COF_WORDS.search(r['title'])]
        homonyms += len(titled) - len(named)
        rest = [r for r in recs if r['doi'] and r not in titled]
        keep = named + (rest if a.include_fulltext else [])
        keep = keep[:a.per_name]
        tier_of = {id(r): 'title-names-it' for r in named}
        for r in keep:
            if not holding(r['doi']):
                continue
            already_held += 1
            r['already_held'] = True
        for r in keep:
            if r.get('already_held'):
                continue                      # we own it: the scan, not this tool, decides
            tier = tier_of.get(id(r), 'full-text-only')
            tiers[tier] += 1
            q_ = queued.setdefault(r['doi'], {'doi': r['doi'], 'pmcid': r['pmcid'],
                                              'title': r['title'], 'rows': set(),
                                              'asked': name})
            q_['rows'].update(idxs)
        # The second ask of the same string, with the open-access filter dropped. This is
        # the number the hunt actually needs: measured on 60 labels, 54 of them return
        # hitCount 0 even for the OA-only query, so the question is not "is it open" but
        # "does Europe PMC know this material at all". A hit with no open text is a
        # pointer for a person - the DOI of the paper the row came from, which no fetcher
        # here may open - and it is counted separately from the download list.
        d2, err2 = (None, 'cached-only run')
        if not a.dry:
            d2, err2 = epmc_search('"%s"' % name)
            time.sleep(a.sleep)
        all_recs = records(d2, oa_only=False) if d2 is not None else []
        payw = [r for r in all_recs if r['doi'] and not r['renderable']]
        ptitled = [r for r in payw if name_in(r['title'], name) and COF_WORDS.search(r['title'])]
        pout = (ptitled or payw)[:a.per_name]
        for r in pout:
            o = outside.setdefault(r['doi'], {'doi': r['doi'], 'title': r['title'],
                                              'journal': r['journal'], 'year': r['year'],
                                              'asked': name, 'rows': set(),
                                              'tier': 'title-names-it' if r in ptitled
                                              else 'text-names-it'})
            o['rows'].update(idxs)
        cache[name.lower()] = {'at': str(datetime.date.today()), 'rows': idxs,
                               'names': u['names'][:5], 'shape': '+'.join(sorted(u['shapes'])),
                               'hit_count': d.get('hitCount'),
                               'hit_count_all': d2.get('hitCount') if d2 is not None else None,
                               'title-names-it': [r['doi'] for r in named],
                               'paywalled': [{'doi': r['doi'], 'year': r['year'],
                                              'title': r['title'][:160]} for r in pout],
                               'considered': [{'doi': r['doi'], 'pmcid': r['pmcid'],
                                               'year': r['year'], 'title': r['title'][:160]}
                                              for r in recs[:10]]}
        results.append({'name': name, 'rows': idxs, 'shape': '+'.join(sorted(u['shapes'])),
                        'row_names': u['names'][:3],
                        'hit_count': d.get('hitCount'),
                        'hit_count_all': d2.get('hitCount') if d2 is not None else err2,
                        'oa_records': len(recs), 'title_names_it': len(named),
                        'paywalled': [r['doi'] for r in pout],
                        'queued': [r['doi'] for r in keep if not r.get('already_held')]})

    with open(a.cache, 'w', encoding='utf-8') as f:
        json.dump(cache, f, indent=1, ensure_ascii=False)

    sheet = sorted(queued.values(), key=lambda q: (-len(q['rows']), q['doi']))
    with open(a.list, 'w', encoding='utf-8') as f:
        for q in sheet:
            f.write('%s\t%s\t%d\n' % (q['doi'], publisher(q['doi']) or 'EPMC-OA',
                                      len(q['rows'])))
    for q in sheet:
        q['rows'] = sorted(q['rows'])            # a set is not a JSON value

    pay_sheet = sorted(outside.values(), key=lambda o: (-len(o['rows']), o['doi']))
    if a.paywalled:
        with open(a.paywalled, 'w', encoding='utf-8') as f:
            for o in pay_sheet:
                f.write('%s\t%s\t%d\n' % (o['doi'], publisher(o['doi']) or (o['journal']
                                                                            or 'EPMC'),
                                          len(o['rows'])))
    for o in pay_sheet:
        o['rows'] = sorted(o['rows'])

    md = ['# Europe PMC 候选：无 DOI 行的材料名，开放获取全文里出现了它（%s）'
          % datetime.date.today(), '',
          '这一张表**不写库**。Europe PMC 检索的是**全文包含**，包含不等于合成——'
          '它可能只是在讨论、对比或引用这个材料。所以只有标题里就印着材料名的那一部分'
          '（`title-names-it`）会被排进下载清单；`--include-fulltext` 才会把"正文里出现过"的也排进去。'
          '排进清单也不等于写库：DOI 要先由 `nodoi_body_intake.py` 把正文落地（`%PDF` 且 >=10 KB、'
          '规范命名、不覆盖已有名字），再走改名→解析→重扫→三道门→第二双眼睛。', '',
          f'- 本轮询问的材料串：{len(batch)}（还有 {max(len(asked) - len(batch), 0)} 个未问）',
          f'- 全池 {len(names)} 个名字里，**没有任何样品号形状的词、无法作为标题检索**的：'
          f'{census.get("unsearchable", {}).get("names", 0)} 个'
          f'（覆盖 {census.get("unsearchable", {}).get("rows", 0)} 行）——'
          '它们的名字是"某方法做的、用于某用途的 COF"这类被截断的描述，不是名字；'
          '这一路由 `resolve_dois.py` 的标题/摘要匹配负责，不在这里问',
          f'- 库里已握着正文/SI 的候选：{already_held} 个（不再下载）',
          f'- 标题印着材料名、但**没有 COF 语境**而同名拒绝的：{homonyms} 个'
          f'（`CCF-1`、`AZO-1` 这类短名字在生物学文献里也是样品号）',
          f'- 排入下载清单：{len(sheet)} 个 DOI（title-names-it {tiers["title-names-it"]}，'
          f'full-text-only {tiers["full-text-only"]}）',
          f'- Europe PMC **知道但没有开放全文**的命中：{len(pay_sheet)} 个 DOI'
          f'（`{os.path.basename(a.paywalled) if a.paywalled else "--paywalled"}`）——'
          '这些是"这一行出自哪篇文章"的指针，抓取器打不开，只能由人去取；'
          '拿到 DOI 不等于写库，仍要落地→解析→三门→第二双眼睛', '',
          '| 检索串 | 形状 | 行数 | OA 命中 | 全部命中 | 其中 OA 记录 | 标题印着它 | 排入清单 | 闭源指针 |',
          '|---|---|---|---|---|---|---|---|---|']
    for r in results:
        md.append('| %s | %s | %d | %s | %s | %s | %s | %s | %s |' % (
            r['name'][:34], r.get('shape', '-'), len(r['rows']),
            r.get('hit_count', r.get('error')), r.get('hit_count_all', '-'),
            r.get('oa_records', '-'), r.get('title_names_it', '-'),
            '<br>'.join(r.get('queued', [])[:3]) or '-',
            '<br>'.join(r.get('paywalled', [])[:2]) or '-'))
    open(a.review, 'w', encoding='utf-8').write('\n'.join(md) + '\n')

    print(f'asked: {len(batch)} | with an OA record: '
          f'{len([r for r in results if r.get("oa_records")])} | '
          f'homonyms refused (title names it, no COF context): {homonyms} | '
          f'candidates held already: {already_held} | '
          f'queued to land: {len(sheet)} '
          f'(title-names-it {tiers["title-names-it"]}, full-text-only {tiers["full-text-only"]})')
    print(f'labels EPMC returns zero hits for, open or closed: '
          f'{len([r for r in results if r.get("hit_count_all") == 0])} of {len(batch)} | '
          f'closed-source pointers for a person: {len(pay_sheet)} DOIs')
    print('pool shapes: ' + ' / '.join(
        '%s %d names %d rows' % (k, c['names'], c['rows'])
        for k, c in sorted(census.items(), key=lambda kv: -kv[1]['names'])))
    print(f'verdict_epmc_candidates: {len(sheet)} DOIs -> '
          f'{os.path.relpath(a.list, ROOT).replace(os.sep, "/")}')
    print('wrote', a.out, '/', a.review)
    json.dump({'at': str(datetime.date.today()), 'names_asked': len(batch),
               'pool_shapes': {k: {'names': c['names'], 'rows': c['rows']}
                               for k, c in census.items()},
               'results': results, 'queued': sheet, 'closed_source_pointers': pay_sheet},
              open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
