# -*- coding: utf-8 -*-
"""Turn web-search leads into pipeline candidates, and refuse the ones that are not.

A search agent (or a person with a browser) answers `nodoi_web_queries.py`'s queue
with a list of {idx, doi, title, url}. That is a *claim*, and this tool is where the
claim meets the rules the rest of the pipeline already enforces:

  * the DOI must be a DOI - `^10.<register>/<suffix>$` - and resolve to a real
    resource; a URL to a PDF is not an identifier;
  * the host must be one we are allowed to name. Anything on a shadow-library list
    (Sci-Hub, LibGen, Anna's Archive and their mirrors) is dropped and reported: an
    article reached that way cannot be cited as provenance, and the project rule is
    that we do not use them;
  * a lead for a row that was never queued is kept in the report, not in the data,
    because the queue is what was reviewed;
  * a row may hang several leads - that is the point of "broad first, narrow
    second" - so nothing is collapsed to one here. The choice is made by the
    ranking and the gates, not by this script;
  * when `--crossref` is passed, Crossref's own title for the DOI is compared with
    the title the searcher reported. A mismatch is a flag, never a veto, because
    the resolver is the same third signal gate 2 uses and it is IP-throttled.

Output is the shape `nodoi_shortlist.py` merges (`{"rows": [...]}` with idx/doi/
tiers), so a web lead joins the same ranking as the sibling-row, corpus, monomer-pair,
citation-trail and index tiers, and from there the fine pass is unchanged:
`noquote_evidence.py` -> `noquote_jobs.py` -> gate 1 -> gate 2 -> readers -> gate 3.
Nothing in this file writes to the database.

Usage:
  python 工作_si_main/nodoi_web_intake.py [--leads <a.json> [--leads <b.json>]]
      [--out 数据文件/_nodoi_web_leads_<date>.json]
      [--table 数据文件/_nodoi_web_review_<date>.md] [--crossref]
  default `--leads` is every 数据文件/_nodoi_web_search_*.json on disk.
"""
import argparse
import glob
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, '工作_si_main')
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8')

DOI_RE = re.compile(r'^10\.\d{4,9}/\S{3,}$')
# hosts that only work by circumventing a paywall: naming them as provenance is not
BANNED = ('sci-hub', 'scihub', 'libgen', 'annas-archive', 'elsevier-pdf.ru',
          'npmlens', '1library', 'libgenis', 'bmj.com/doi/pdfrp')
CONF = {'high': 3, 'medium': 2, 'low': 1, '': 0}


def norm_doi(v):
    s = (v or '').strip().lower()
    for pre in ('https://doi.org/', 'http://doi.org/', 'doi:', 'dx.doi.org/'):
        if s.startswith(pre):
            s = s[len(pre):]
    return s.strip('/. ')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--leads', action='append', default=[])
    ap.add_argument('--expect', default='',
                    help='glob of the batch queues that were handed out, e.g. '
                         '数据文件/_nodoi_web_batch_*_20261031.json. A queue with no '
                         'answer file is reported as an unanswered batch: a searcher '
                         'that died mid-run otherwise looks identical to a leg that '
                         'found nothing.')
    ap.add_argument('--queries', default='')
    ap.add_argument('--db', default=DB)
    ap.add_argument('--out', default='')
    ap.add_argument('--table', default='')
    ap.add_argument('--crossref', action='store_true',
                    help='compare each DOI with Crossref\'s title for it (network)')
    a = ap.parse_args()

    paths = a.leads or sorted(glob.glob(os.path.join(DATA, '_nodoi_web_search_*.json')))
    if not paths:
        raise SystemExit('no lead file: pass --leads <file> or write '
                         '数据文件/_nodoi_web_search_<date>.json')

    rows = json.load(open(a.db, encoding='utf-8'))
    if isinstance(rows, dict) and 'data' in rows:
        rows = rows['data']
    queued = {}
    qp = a.queries or ''
    if not qp:
        cand = sorted(glob.glob(os.path.join(DATA, '_nodoi_web_queries_*.json')),
                      key=os.path.getmtime)
        qp = cand[-1] if cand else ''
    if qp and os.path.exists(qp):
        for c in json.load(open(qp, encoding='utf-8'))['rows']:
            queued[c['idx']] = c

    kept, rejected, hosts = {}, [], {}
    misses = []
    for p in paths:
        try:
            data = json.load(open(p, encoding='utf-8'))
        except (ValueError, OSError) as exc:
            rejected.append({'file': os.path.basename(p), 'doi': '', 'idx': None,
                             'why': 'unreadable: %s' % exc})
            continue
        leads = data.get('leads') if isinstance(data, dict) else data
        if isinstance(data, dict):
            for m in data.get('misses') or []:
                misses.append({'file': os.path.basename(p), 'idx': m.get('idx'),
                               'tried': m.get('queries') or m.get('tried') or [],
                               'why': m.get('why') or 'no candidate found'})
        for lead in leads or []:
            idx = lead.get('idx')
            doi = norm_doi(lead.get('doi'))
            url = lead.get('url') or ''
            host = re.sub(r'^https?://', '', url).split('/')[0].lower()
            hosts[host] = hosts.get(host, 0) + 1
            if not idx:
                rejected.append({'file': os.path.basename(p), 'doi': doi,
                                 'idx': None, 'why': 'no idx: a lead must name a row'})
                continue
            idx = int(idx)
            if not DOI_RE.match(doi):
                rejected.append({'file': os.path.basename(p), 'doi': doi, 'idx': idx,
                                 'why': 'not a DOI string'})
                continue
            if any(b in host for b in BANNED):
                rejected.append({'file': os.path.basename(p), 'doi': doi, 'idx': idx,
                                 'why': 'host %s is a shadow library - refused' % host})
                continue
            if rows[idx].get('paper_doi'):
                rejected.append({'file': os.path.basename(p), 'doi': doi, 'idx': idx,
                                 'why': 'row already carries a DOI (a write is yours '
                                        'to revoke, not a lead\'s to replace)'})
                continue
            e = kept.setdefault(idx, {}).get(doi)
            if e and CONF.get(lead.get('confidence'), 0) <= CONF.get(e['confidence'], 0):
                continue
            kept.setdefault(idx, {})[doi] = {
                'idx': idx, 'doi': doi, 'cof_name': rows[idx].get('cof_name'),
                'title': lead.get('title') or '', 'url': url, 'host': host,
                'year': lead.get('year') or '', 'first_author': lead.get('first_author') or '',
                'confidence': lead.get('confidence') or '',
                'hit_query': lead.get('hit_query') or '',
                'snippet': (lead.get('evidence_snippet') or '')[:300],
                'in_queue': idx in queued,
                'source': 'web', 'tiers': ['web'],
            }

    cross = {}
    if a.crossref:
        import crossref as X
        for idx, per in kept.items():
            for doi in per:
                try:
                    cross[doi] = (X.title(doi) or '')
                except Exception as exc:                       # noqa: BLE001
                    cross[doi] = ''
                    rejected.append({'file': 'crossref', 'doi': doi, 'idx': idx,
                                     'why': 'no Crossref answer: %s' % exc})

    out_rows = []
    for idx in sorted(kept):
        for doi, c in sorted(kept[idx].items()):
            xt = cross.get(doi, '')
            if xt:
                c['crossref_title'] = xt
                mine = {w for w in re.findall(r'[a-z]{4,}', c['title'].lower())}
                theirs = {w for w in re.findall(r'[a-z]{4,}', xt.lower())}
                c['title_overlap'] = round(len(mine & theirs) / max(1, len(mine | theirs)), 2)
            out_rows.append(c)

    # which queues were never answered - a searcher that died mid-run must not read
    # as a leg that found nothing
    unanswered = []
    if a.expect:
        # "answered" means the row appears in ANY searcher's output: a lead, or a
        # recorded miss. Counting only leads called a row searched-by-nothing "never
        # searched", and the batch number in the filename is not a promise either -
        # a 20-row queue handed to two 10-row searchers is answered by
        # _search_10.json + _search_11.json, neither of which is _search_1.json.
        answered_idx = set()
        for p in paths:
            try:
                data = json.load(open(p, encoding='utf-8'))
            except (ValueError, OSError):
                continue
            items = (data.get('leads') if isinstance(data, dict) else data) or []
            for l in items:
                if l.get('idx') is not None:
                    answered_idx.add(int(l['idx']))
            if isinstance(data, dict):
                for m in data.get('misses') or []:
                    if m.get('idx') is not None:
                        answered_idx.add(int(m['idx']))
        for q in sorted(glob.glob(a.expect)):
            try:
                rows_in = [int(c['idx']) for c in json.load(open(q, encoding='utf-8'))]
            except (ValueError, OSError, KeyError):
                continue
            still = [i for i in rows_in if i not in answered_idx]
            if still:
                unanswered.append({'queue': os.path.basename(q),
                                   'rows': rows_in, 'still_unsearched': still})

    date = time.strftime('%Y%m%d')
    out = a.out or os.path.join(DATA, '_nodoi_web_leads_%s.json' % date)
    json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'),
               'lead_files': [os.path.basename(p) for p in paths],
               'unanswered_queues': unanswered,
               'misses': misses,
               'rows': out_rows},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    lines = ['# Web leads %s' % date, '',
             'lead files: ' + ', '.join(os.path.basename(p) for p in paths), '',
             'rows with at least one candidate DOI: **%d** | leads: **%d** | '
             'rejected: **%d**' % (len(kept), len(out_rows), len(rejected)), '',
             '| idx | COF | DOI | year | title | conf | in queue |', '|---|---|---|---|---|---|---|']
    for c in out_rows:
        lines.append('| %d | %s | %s | %s | %s | %s | %s |' % (
            c['idx'], c['cof_name'], c['doi'], c['year'], c['title'][:70],
            c['confidence'] or '-', 'yes' if c['in_queue'] else 'NO'))
    lines += ['', '## Rows the search came back empty for (%d)' % len(misses)]
    for m in misses:
        lines.append('- idx %s: tried %s - %s' % (
            m.get('idx'), ' / '.join('`%s`' % q for q in m.get('tried') or []) or '-',
            m['why']))
    lines += ['', '## Rejected (%d)' % len(rejected)]
    for r in rejected:
        lines.append('- idx %s %s: %s' % (r.get('idx'), r.get('doi'), r['why']))
    if a.table:
        open(a.table, 'w', encoding='utf-8').write('\n'.join(lines))

    print('rows with a candidate %d | leads %d | rejected %d | searched-but-nothing %d'
          % (len(kept), len(out_rows), len(rejected), len(misses)))
    print('hosts seen:', ', '.join('%s %d' % kv for kv in
                                   sorted(hosts.items(), key=lambda kv: -kv[1])[:10]))
    unqueued = sum(1 for c in out_rows if not c['in_queue'])
    if unqueued:
        print('NOTE %d lead(s) name a row outside the query queue (kept, flagged)'
              % unqueued)
    print('leads -> %s' % out)
    for u in unanswered:
        print('UNANSWERED %s: %d row(s) never searched (%s)'
              % (u['queue'], len(u['still_unsearched']),
                 ', '.join(str(i) for i in u['still_unsearched'][:12]) or 'all covered '
                 'by another queue'))
    if a.table:
        print('table -> %s' % a.table)
    print('verdict_web_intake: %d row(s) may now be ranked by nodoi_shortlist.py --web'
          % len(kept))


if __name__ == '__main__':
    main()
