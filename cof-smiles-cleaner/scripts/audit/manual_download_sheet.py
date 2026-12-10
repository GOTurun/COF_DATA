# -*- coding: utf-8 -*-
"""One sheet of the downloads no tool is allowed to do, with the name each file
must land under.

Before this the blocked work lived in four files with four shapes - the gap
survey's browser channel, `blocked_meta.json` from a headless fetch that could not
get through, `_si_browser_queue_*.json` carrying EZproxy supplement URLs, and the
CCDC CIF queue behind a CAPTCHA - so answering "what do I have to click myself?"
meant reading four JSON files and still not knowing what to name the file when it
arrived. This merges them into one list, one line per (DOI, what is missing), and
puts the landing page, the entitled link and the *canonical* target name on it,
because a PDF downloaded by hand and named by hand is how a flyer ended up as
`__main.pdf` for ten rows.

What it deliberately does not do:

  * It never fetches anything. A Cloudflare/Akamai challenge is not solved
    headlessly, and an entitled link is only worth opening in the user's own
    signed-in session.
  * It never guesses a DOI to fill a gap. It reports the DOI the queue already
    holds, and a row whose need is a provenance question (no DOI at all) is out of
    scope by definition - that line is `nodoi_hunt.py`'s.
  * It names files with `cofnames.name_for`, the same call the writer uses, so a
    dropped file passes `intake_identity.py` and `normalize_names.py` instead of
    needing a rename afterwards.
  * It reads the intake ledger too: a body a person handed us is not a closed case,
    because the survey that built the other queues never had that DOI in it, and the
    SI those papers still owe would otherwise vanish from the sheet. The part is
    asked through `textindex`, so "do we have the SI?" has one answer in this repo.
  * It reads the mention-trail reports too, for the same reason: those DOIs were
    named by a citation inside a paper we already hold, so no queue built from the
    gap survey has ever seen them. `nodoi_body_intake.py` says which bodies every
    open channel refused (`blocked`) and which trails Crossref's own title makes
    doubtful (`suspect-trail`) - the second class is printed apart, because the work
    it asks for is a check before a click, not a click.
  * It reads the web-search leads too (`nodoi_web_intake.py`'s output). Those DOIs were
    named by a searcher working from a row's monomers and conditions, so the gap survey
    has never seen them either; a low-confidence one is printed in the check-first
    table, because the search hit is a pointer and not an identity.
  * It re-asks the corpus before it offers a line. Every queue here is a snapshot of
    one past run's failure, and the corpus moves: `10.1002/adma.202406256` was still
    on the sheet as "SI missing, 12 rows waiting" while `browser_intake.py --reconcile`
    called the very bytes we then downloaded a DUP of a file already in `si/`. A line whose part `textindex` now answers is printed in an
    already-on-disk table instead of a click table.

Usage:
  python 工作_si_main/manual_download_sheet.py [--show 30]
          [--out 数据文件/_manual_download_sheet_<date>.md]
          [--mkdir]        # also create the drop folder the sheet points at
          [--all]          # include DOIs a tool could still fetch (open channel)
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import cofnames as C                                              # noqa: E402

import textindex as T                                           # noqa: E402
from build_nodoi_mention_queue import holding, publisher         # noqa: E402

FETCH_GLOB = '_fetch_queue_*.json'
SIQ_GLOB = '_si_browser_queue*.json'
CIF_GLOB = '_cif_queue_*.json'
INTAKE_GLOB = '_browser_intake_*.json'
TRAIL_GLOB = '_nodoi_body_intake_*.json'
TRAIL_LIST_GLOB = '_browser_queue_*.json'
WEB_GLOB = '_nodoi_web_leads_*.json'
BLOCKED = 'blocked_meta.json'
EZPROXY = 'https://ezproxy.lb.polyu.edu.hk/login?url='


def newest(folder, pat):
    hits = sorted(glob.glob(os.path.join(folder, pat)), key=os.path.getmtime)
    return hits[-1] if hits else ''


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def wdoi(doi):
    """The DOI as a publisher writes it in a link: %2F for the slash."""
    return doi.replace('/', '%2F')


def load_fetch(date):
    """The survey's queue: it is the only source that knows how many rows wait."""
    path = os.path.join(DATA, '_fetch_queue_%s.json' % date) if date else ''
    if not os.path.isfile(path):
        path = newest(DATA, FETCH_GLOB)
    if not path:
        return [], ''
    entries = json.load(open(path, encoding='utf-8'))
    return entries, rel(path)


def load_blocked():
    path = os.path.join(DATA, BLOCKED)
    if not os.path.isfile(path):
        return {}
    return json.load(open(path, encoding='utf-8'))


def load_si_queue():
    path = newest(DATA, SIQ_GLOB)
    if not path:
        return []
    raw = json.load(open(path, encoding='utf-8'))
    return raw.get('entries', []) if isinstance(raw, dict) else raw


def load_cif():
    path = newest(DATA, CIF_GLOB)
    if not path:
        return []
    raw = json.load(open(path, encoding='utf-8'))
    return raw.get('rows', []) if isinstance(raw, dict) else raw


def load_intake():
    """Bodies a person handed us (the intake ledger) whose SI the corpus still lacks.

    A manual batch is not finished when the PDF lands. The gap survey cannot see
    these: it only lists DOIs it had already given up on, and a body that arrived by
    hand was never in its queue - so the SI those papers still owe would fall off the
    sheet. The part is asked through `textindex`, the same call `index_ls.py` and
    `intake_identity.py` use, so no two tools can answer "do we have the SI?"
    differently. A retracted claim does not count as held: it was taken back.
    """
    out, seen = [], set()
    for path in sorted(glob.glob(os.path.join(DATA, INTAKE_GLOB))):
        try:
            led = json.load(open(path, encoding='utf-8'))
        except ValueError:
            continue
        gone = {c.get('doi') for c in led.get('retracted', [])}
        for c in led.get('claims', []):
            doi = c.get('doi')
            if not doi or c.get('kind') != 'main' or doi in gone or doi in seen:
                continue
            seen.add(doi)
            if not (T.texts(doi, T.SI) or T.pdfs(doi, T.SI)):
                out.append({'doi': doi, 'publisher': publisher(doi),
                            'landed': os.path.basename(path)})
    return out


def load_trail():
    """The mention-trail leads a person still has to act on, with their reasons.

    `nodoi_hunt.py` hands over two files that are not download queues: the list of
    paywalled DOIs it could not reach (`_browser_queue_<tag>_<date>.json`) and
    `nodoi_body_intake.py`'s per-DOI report (`_nodoi_body_intake_<date>.json`),
    which knows *why* - `blocked` means every open channel answered nothing,
    `suspect-trail` means Crossref's own title for that DOI carries no COF context,
    so the DOI may name the wrong paper. Neither appears in the gap survey, because
    these DOIs were only ever named by a citation inside a document already on disk:
    read the two files or the sheet silently loses them.

    A DOI is dropped once the corpus holds its body - `holding()` is the same call
    the trail builder uses, so "do we have it?" cannot answer differently here.
    """
    out, seen, urlmap = {}, set(), {}
    for path in sorted(glob.glob(os.path.join(DATA, TRAIL_GLOB)),
                       key=os.path.getmtime):
        try:
            rep = json.load(open(path, encoding='utf-8'))
        except ValueError:
            continue
        for rec in rep.get('detail', []):
            doi = rec.get('doi')
            if not doi or rec.get('status') not in ('blocked', 'suspect-trail'):
                continue
            out[doi] = dict(rec, report=os.path.basename(path))   # a later run restates
            seen.add(doi)
    for path in sorted(glob.glob(os.path.join(DATA, TRAIL_LIST_GLOB)),
                       key=os.path.getmtime):
        try:
            raw = json.load(open(path, encoding='utf-8'))
        except ValueError:
            continue
        for e in raw if isinstance(raw, list) else []:
            # two shapes were ever written: a bare list of DOI strings, and a list of
            # {doi, publisher, urls} records that carry the entitled EZproxy links
            doi = e.get('doi') if isinstance(e, dict) else e
            if not isinstance(doi, str):
                continue
            if isinstance(e, dict) and e.get('urls'):
                urlmap.setdefault(doi, list(e['urls']))
            if doi not in seen:
                seen.add(doi)
                out[doi] = {'doi': doi, 'publisher': publisher(doi),
                            'status': 'blocked', 'rows_pointed_at': 0,
                            'detail': 'named by a citation in a document already on '
                                      'disk; no open channel reaches it',
                            'report': os.path.basename(path)}
    return [dict(r, holding=holding(r['doi']), urls=urlmap.get(r['doi'], []))
            for r in out.values()]


def open_trail(trail):
    """The trails that still cost a person something: no body on disk for them."""
    return [r for r in trail if not any(h.startswith('body') for h in r['holding'])]


def load_web():
    """Web-search leads whose document the corpus has never held.

    `nodoi_web_intake.py` vets a searcher's DOI and `nodoi_shortlist.py --web` ranks
    it, but both stop at the pointer: nothing may be written from a search hit, and
    the evidence gates can only quote a document that exists. So a lead whose body
    and SI are both absent is not a hunt step any more - it is a download, and it is
    the kind of download no tool here may do (Wiley/Elsevier/ACS/RSC pages sit behind
    a challenge or an institutional entitlement). Read the leads file or the sheet
    loses them the same way it used to lose the trails: the gap survey never saw a DOI
    that a search agent found yesterday. A lead whose document IS on disk is not a
    click and is dropped here, because sending a person to fetch what `textindex`
    already answers is how the sheet stopped being trustworthy.
    """
    path = newest(DATA, WEB_GLOB)
    if not path:
        return []
    try:
        raw = json.load(open(path, encoding='utf-8'))
    except ValueError:
        return []
    out = []
    for rec in raw.get('rows', []):
        doi = rec.get('doi')
        if not doi:
            continue
        if any(h.startswith(('body', 'si')) for h in holding(doi)):
            continue
        out.append({'doi': doi, 'idx': rec.get('idx'),
                    'cof_name': rec.get('cof_name') or '',
                    'title': rec.get('title') or '',
                    'publisher': publisher(doi),
                    'confidence': rec.get('confidence') or '',
                    'url': rec.get('url') or 'https://doi.org/%s' % doi,
                    'report': os.path.basename(path)})
    return out


def build(fetch, blocked, siq, cif, include_open=False, intake=(), trail=(),
          web=()):
    """One row per (DOI, kind) - a paper that needs both body and SI is two clicks."""
    by_doi = {}
    for e in fetch:
        doi = e['doi']
        if e.get('channel') != 'browser' and not include_open:
            continue
        if e.get('need_body'):
            by_doi.setdefault((doi, 'main'), {'doi': doi, 'kind': 'main',
                                              'rows': [], 'why': set(), 'urls': []})
        if e.get('need_si'):
            by_doi.setdefault((doi, 'SI'), {'doi': doi, 'kind': 'SI',
                                            'rows': [], 'why': set(), 'urls': []})
    for e in fetch:
        doi = e['doi']
        for kind in ('main', 'SI'):
            rec = by_doi.get((doi, kind))
            if rec is None:
                continue
            rec['rows'] = sorted({int(r) for r in e.get('rows', [])})
            rec['title'] = (e.get('title') or '').strip()
            rec['publisher'] = e.get('publisher') or '?'
            rec['gap'] = e.get('gap') or ''
            for u in e.get('urls', []):
                if u not in rec['urls']:
                    rec['urls'].append(u)
    # a DOI the headless fetch could not get through is a named, blocked click even
    # when the survey's queue already covers it: the reason is what the human needs
    for doi, meta in blocked.items():
        for kind in ('main', 'SI'):
            rec = by_doi.get((doi, kind))
            if rec is None:
                continue
            rec['why'].add('headless fetch was blocked')
            rec['title'] = rec.get('title') or (meta.get('title') or '').strip()
    for e in siq:
        doi = e['doi']
        rec = by_doi.get((doi, 'SI'))
        if rec is None:
            rec = {'doi': doi, 'kind': 'SI', 'rows': [], 'why': set(), 'urls': [],
                   'publisher': e.get('publisher') or '?', 'gap': 'no_si', 'title': ''}
            by_doi[(doi, 'SI')] = rec
        rec['why'].add('SI only an entitled session reaches')
        for u in e.get('urls', []):
            if u not in rec['urls']:
                rec['urls'].insert(0, u)
    for e in intake:
        doi = e['doi']
        rec = by_doi.get((doi, 'SI'))
        if rec is None:
            rec = {'doi': doi, 'kind': 'SI', 'rows': [], 'why': set(), 'urls': [],
                   'publisher': e.get('publisher') or '?', 'gap': 'no_si', 'title': ''}
            by_doi[(doi, 'SI')] = rec
        rec['why'].add('the body arrived by hand; this paper\'s SI has never been obtained')
        if not rec['urls']:
            rec['urls'] = ['https://doi.org/%s' % doi]
    for e in trail:
        doi = e['doi']
        check = e.get('status') == 'suspect-trail'
        rec = by_doi.get((doi, 'main'))
        if rec is None:
            rec = {'doi': doi, 'kind': 'main', 'rows': [], 'why': set(), 'urls': [],
                   'publisher': e.get('publisher') or publisher(doi), 'gap': 'no_body',
                   'title': ''}
            by_doi[(doi, 'main')] = rec
        rec['why'].add('a citation in a paper we hold points here, and no open '
                       'channel answered' if not check else
                       'a citation points here, but Crossref titles it with no COF '
                       'context - check the DOI before spending a click')
        rec['check_first'] = check
        rec['pointed'] = max(rec.get('pointed', 0), e.get('rows_pointed_at') or 0)
        rec['detail'] = e.get('detail') or rec.get('detail', '')
        rec['from'] = e.get('report')
        urls = list(e.get('urls') or []) + rec['urls']
        if not urls:
            urls = ['https://doi.org/%s' % doi]
        rec['urls'] = [u for i, u in enumerate(urls) if u not in urls[:i]]
    for e in web:
        doi = e['doi']
        rec = by_doi.get((doi, 'main'))
        if rec is None:
            rec = {'doi': doi, 'kind': 'main', 'rows': [], 'why': set(), 'urls': [],
                   'publisher': e['publisher'], 'gap': 'no_body', 'title': ''}
            by_doi[(doi, 'main')] = rec
        rec['why'].add('a web search named this DOI for a no-DOI row; the publisher '
                       'page is behind a challenge or an entitlement')
        rec['web'] = True
        rec['check_first'] = rec.get('check_first') or e.get('confidence') == 'low'
        if e['idx'] is not None:
            rec['rows'] = sorted(set(rec['rows']) | {int(e['idx'])})
        rec['title'] = rec.get('title') or e['title']
        if e['url'] not in rec['urls']:
            rec['urls'].append(e['url'])
        rec['from'] = e.get('report')
    out = []
    for (doi, kind), rec in by_doi.items():
        try:
            name = C.name_for(doi, kind, 'pdf')
        except Exception as exc:
            name = 'UNNAMABLE (%s)' % exc
        ent = next((r for r in cif if r['doi'] == doi), None)
        # the queues are snapshots of a past failure; the corpus moved since. Ask it
        # now, or the sheet sells a person a click for a document already on disk.
        want = 'body' if kind == 'main' else 'si'
        closed_by = '+'.join(h for h in holding(doi) if h.startswith(want))
        out.append({'doi': doi, 'kind': kind, 'publisher': rec.get('publisher') or '?',
                    'gap': rec.get('gap') or '', 'rows': rec['rows'],
                    'title': rec.get('title') or blocked.get(doi, {}).get('title', ''),
                    'why': sorted(rec['why']), 'urls': rec['urls'],
                    'target_name': name,
                    'closed_by': closed_by,
                    'pointed': rec.get('pointed', 0),
                    'check_first': rec.get('check_first', False),
                    'web': rec.get('web', False),
                    'detail': rec.get('detail', ''), 'from': rec.get('from', ''),
                    'cif': (ent or {}).get('depositions', []),
                    'cif_urls': (ent or {}).get('urls', [])})
    out.sort(key=lambda r: (-len(r['rows']), r['publisher'], r['doi'], r['kind']))
    return out


def cif_rows(cif):
    """The structures are not articles: no name, no landing page, just the deposit."""
    rows = []
    for r in cif:
        if r.get('has_cif'):
            continue
        rows.append({'doi': r['doi'], 'kind': 'CIF', 'publisher': 'CCDC',
                     'gap': 'cif', 'rows': sorted({int(x) for x in r.get('rows', [])}),
                     'title': '', 'why': ['deposition download behind a CAPTCHA'],
                     'urls': r.get('urls', []),
                     'pointed': 0, 'check_first': False, 'detail': '', 'from': '',
                     'target_name': C.doi_stem(r['doi']) + '.cif',
                     'cif': r.get('depositions', []), 'cif_urls': r.get('urls', [])})
    return rows


def markdown(rows, sources, date):
    import collections
    closed = [r for r in rows if r.get('closed_by')]
    checks = [r for r in rows if r.get('check_first') and not r.get('closed_by')]
    rows = [r for r in rows if not r.get('check_first') and not r.get('closed_by')]
    kinds = collections.Counter(r['kind'] for r in rows)
    pubs = collections.Counter(r['publisher'] for r in rows if r['kind'] != 'CIF')
    lines = ['# Manual download sheet %s' % date, '',
             'The clicks no tool may do: an entitled session, a human check. '
             'One line per (DOI, what is missing).', '',
             '- lines: **%d** (正文 %d / SI %d / CIF %d)'
             % (len(rows), kinds['main'], kinds['SI'], kinds['CIF']),
             '- rows waiting on them: **%d**'
             % len({n for r in rows for n in r['rows']}),
             '- publishers: ' + ', '.join('%s %d' % (p, c)
                                          for p, c in pubs.most_common()),
             '- bodies landed by hand whose SI the corpus still lacks: **%d**'
             % len([r for r in rows if 'arrived by hand' in ' '.join(r['why'])]),
             '- bodies a citation trail asks for and no open channel reached: **%d**'
             % len([r for r in rows if 'points here' in ' '.join(r['why'])]),
             '- bodies a web search named for a no-DOI row and no tool can reach: **%d**'
             % len([r for r in rows if r.get('web')]),
             '- trails to verify before spending a click: **%d** (own table below)'
             % len(checks),
             '- booked by an older queue but **already on disk now**: **%d** '
             '(own table below - a queue is a snapshot, the corpus is not)'
             % len(closed),
             '- drop folder: `工作_si_main/manual_intake_%s/` (pass `--mkdir`)' % date,
             '',
             '| # | DOI | 要什么 | 卡在哪 | 等它的行 | 出版商 | 落地名 | 链接 |',
             '|---|---|---|---|---|---|---|---|']
    for i, r in enumerate(rows, 1):
        urls = r['urls'] or r['cif_urls']
        link = ' '.join('[%s](%s)' % (('EZproxy' if u.startswith(EZPROXY) else
                                       ('CCDC' if 'ccdc' in u else '页')), u)
                        for u in urls[:3]) or '-'
        rows_txt = ('%d 行' % len(r['rows'])) if r['rows'] else (
            '%d 行·指针' % r['pointed'] if r.get('pointed') else '-')
        why = '; '.join(r['why']) or '浏览器/机构权限'
        lines.append('| %d | `%s` | %s | %s | %s | %s | `%s` | %s |'
                     % (i, r['doi'], {'main': '正文', 'SI': 'SI',
                                      'CIF': 'CIF ×%d' % len(r['cif'])}[r['kind']],
                        why, rows_txt, r['publisher'], r['target_name'], link))
    lines += ['', '## 先核对，再花这一次点击（引用轨迹里 Crossref 标题不含 COF 语境的）', '',
              'These are not booked as downloads above: the DOI was read out of a '
              'reference entry, and Crossref answers with a title that has no COF in '
              'it, so the trail may name the wrong paper. A person decides which of '
              'them is worth an entitled session.', '',
              '| # | DOI | 出版商 | 引用指向 | Crossref 给的标题 | 来自 |',
              '|---|---|---|---|---|---|']
    for i, r in enumerate(checks, 1):
        lines.append('| %d | `%s` | %s | %s | %s | `%s` |'
                     % (i, r['doi'], r['publisher'],
                        '%d 行' % r['pointed'] if r.get('pointed') else '-',
                        (r.get('detail') or '').replace('Crossref title has no COF context: ', ''),
                        r.get('from', '')))
    lines += ['', '## 队列还记着，盘上已经有了（不要点：这是旧快照留下的）', '',
              'A queue records the failure of the run that wrote it. The corpus moved '
              'since, so this half of the sheet is not work - it is the reason the '
              'queue must be re-asked against `textindex` before anyone is sent to a '
              'publisher.', '',
              '| # | DOI | 曾记为缺 | 现在由什么关掉的 |',
              '|---|---|---|---|']
    for i, r in enumerate(closed, 1):
        lines.append('| %d | `%s` | %s | `%s` |'
                     % (i, r['doi'], '正文' if r['kind'] == 'main' else 'SI',
                        r['closed_by']))
    lines += ['', 'Named this way each file passes `intake_identity.py` and '
              '`normalize_names.py` unchanged; a name typed by hand is how a '
              'promotional PDF became ten rows of "body".', '',
              'Sources: ' + '; '.join(rel(p) for p in sources if p), '']
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.datetime.now().strftime('%Y%m%d'))
    ap.add_argument('--out', default='')
    ap.add_argument('--show', type=int, default=20)
    ap.add_argument('--all', action='store_true',
                    help='also list DOIs a tool could still fetch itself')
    ap.add_argument('--mkdir', action='store_true',
                    help='create the drop folder the sheet points at')
    a = ap.parse_args()

    fetch, fetch_src = load_fetch(a.date)
    blocked = load_blocked()
    siq = load_si_queue()
    cif = load_cif()
    intake = load_intake()
    named_trail = load_trail()
    trail = open_trail(named_trail)
    web = load_web()
    rows = build(fetch, blocked, siq, cif, a.all, intake, trail, web) + cif_rows(cif)
    rows.sort(key=lambda r: (-len(r['rows']), r['publisher'], r['doi'], r['kind']))
    checks = [r for r in rows if r.get('check_first') and not r.get('closed_by')]
    closed = [r for r in rows if r.get('closed_by')]
    out = a.out or os.path.join(DATA, '_manual_download_sheet_%s.md' % a.date)
    lines = markdown(rows, [os.path.join(DATA, os.path.basename(fetch_src)),
                            os.path.join(DATA, BLOCKED),
                            newest(DATA, SIQ_GLOB), newest(DATA, CIF_GLOB),
                            '%d intake-ledger body/SI pair(s)' % len(intake),
                            '%d mention-trail body gap(s)' % len(trail),
                            '%d web-lead body gap(s)' % len(web)], a.date)
    with open(os.path.join(DATA, '_manual_download_sheet_%s.json' % a.date),
              'w', encoding='utf-8') as fh:
        json.dump({'at': datetime.datetime.now().isoformat(timespec='seconds'),
                   'fetch_queue': fetch_src,
                   'trail_named': len(named_trail),
                   'trail_on_sheet': len([r for r in rows if r.get('from')]),
                   'closed_by_the_corpus_since_the_queue': len(closed),
                   'trail_closed_by_a_body_on_disk': len(named_trail) - len(trail),
                   'rows': rows}, fh,
                  ensure_ascii=False, indent=1)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines))
    print('\n'.join(lines[:a.show + 12]))
    print('  ... %d click line(s) + %d to-verify + %d already on disk, '
          'full sheet in %s'
          % (len(rows) - len(checks) - len(closed), len(checks), len(closed), rel(out)))
    named = [r for r in rows if r['target_name'].startswith('UNNAMABLE')]
    listed = {r['doi'] for r in rows if r.get('from')}
    unlisted = [t['doi'] for t in trail if t['doi'] not in listed]
    print('  mention-trail leads named by the runs: %d | on the sheet: %d'
          ' (blocked %d / check first %d) | closed because a body is already on disk: %d'
          % (len(named_trail), len(listed),
             len([r for r in rows if r.get('from') and not r.get('check_first')]),
             len([r for r in rows if r.get('from') and r.get('check_first')]),
             len(named_trail) - len(trail)))
    if a.mkdir:
        folder = os.path.join(ROOT, '工作_si_main', 'manual_intake_%s' % a.date)
        os.makedirs(folder, exist_ok=True)
        print('  drop folder created: %s' % rel(folder))
    print('  verdict_sheet_written: %s'
          % ('yes' if os.path.isfile(out) and not named else
             'no - %d row(s) have no canonical name to land under' % len(named)))
    print('  verdict_trail_listed: %s'
          % ('yes - no named lead is silently dropped'
             if not unlisted else 'no - missing from the sheet: %s' % unlisted))
    print('  verdict_no_closed_gap_offered_as_work: %s'
          % ('yes - %d queue line(s) the corpus has since filled went to their own '
             'table instead of a click' % len(closed) if closed else
             'yes - every queue line is still a real gap'))
    on_sheet = {r['doi'] for r in rows}
    unlisted_web = sorted({e['doi'] for e in web} - on_sheet)
    print('  web leads with no document on disk: %d (rows %d) | on the sheet: %d'
          % (len(web), len({e['idx'] for e in web if e['idx'] is not None}),
             len([e for e in web if e['doi'] in on_sheet])))
    print('  verdict_web_listed: %s'
          % ('yes - no web lead is silently dropped'
             if not unlisted_web else 'no - missing from the sheet: %s' % unlisted_web))
    return 0 if not unlisted and not unlisted_web else 1


if __name__ == '__main__':
    sys.exit(main())
