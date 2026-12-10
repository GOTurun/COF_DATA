# -*- coding: utf-8 -*-
"""Which rows with no DOI are worth a bibliographic search, and what to type into it.

`gap_survey.py` says 1525 of the 2954 rows carry no DOI at all, and
`scan_nodoi_corpus.py` has already squeezed the corpus for them. What is left is a
search question, so this prepares it - it does not search. Two measurements set the
shape:

  * of those 1525 rows, only **40** restate one of their own ligand acronyms inside
    their own `synthesis_conditions` text. So for the other 1485 a found paper
    cannot be confirmed from the row alone: the web result is a *candidate* that
    still has to produce a verbatim paragraph naming the material (gate 1), prove
    the document is that DOI (gate 2) and print the row's numbers (gate 4).
  * 59 of the names repeat across rows, so a name is not a key. The query therefore
    carries the monomer acronyms too, and the row is identified downstream by idx.

Two query strings per row, because the two fail differently: a coined material name
("TTF-COF-1") finds the paper that coined it, while the monomer pair finds the paper
even when the name in our row is a local label the authors never printed. Google
Scholar itself is not scripted: it answers a bot with a challenge page, and clearing
one headlessly is off-limits here. Whatever tool runs these strings - the WebSearch
tool, a person's browser, a library proxy - its output goes to
`nodoi_web_intake.py`, which is the only place a lead becomes pipeline data.

Usage:
  python 工作_si_main/nodoi_web_queries.py [--limit 40] [--per-batch 10]
      [--out 数据文件/_nodoi_web_queries_<date>.json]
      [--brief 数据文件/_nodoi_web_brief_<date>.md] [--all]

Default ranks by how searchable the name is and keeps `--limit` rows; `--all` keeps
every no-DOI row so nothing is silently dropped from the count.
"""
import argparse
import glob
import json
import os
import re
import sys
import time
import urllib.parse
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
sys.stdout.reconfigure(encoding='utf-8')

# a name that is only a class word cannot be searched: "COF" returns the field
GENERIC = {'cof', 'cofs', 'coc', 'cocs', 'cp', 'mps', 'cn'}
ACRONYM = re.compile(r'\(\s*([A-Za-z][A-Za-z0-9\-]{1,15})\s*\)')
COINED = re.compile(r'[A-Za-z]{2,}[-_]?\d+[A-Za-z0-9\-]*|\b[A-Z]{2,}[-_][A-Z]{2,}')


def flat(v):
    """Any cell of these rows into the words a search box would see."""
    if v is None:
        return ''
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, dict):
        return ' '.join(flat(x) for x in v.values())
    if isinstance(v, list):
        return ' '.join(flat(x) for x in v)
    return str(v)


def acronyms(ligands):
    out = []
    for lg in ligands or []:
        name = lg.get('name') if isinstance(lg, dict) else flat(lg)
        for m in ACRONYM.finditer(flat(name)):
            a = m.group(1)
            if a.lower() not in GENERIC and a not in out:
                out.append(a)
    return out


def score(row, name_counts):
    """How likely a bibliographic search on this row's name finds one paper."""
    name = (row.get('cof_name') or '').strip()
    s, why = 0, []
    if COINED.search(name):
        s += 3
        why.append('coined label (letters+digits or X-Y form)')
    if name.lower() in GENERIC:
        s -= 6
        why.append('class word, not a material name')
    if len(name) < 3:
        s -= 3
        why.append('name too short to discriminate')
    n = name_counts.get(name, 0)
    if n == 1:
        s += 2
        why.append('name unique in the DB')
    elif n > 1:
        s -= 1
        why.append(f'name shared by {n} rows')
    if len(acronyms(row.get('ligands'))) >= 2:
        s += 1
        why.append('two monomer acronyms usable as a second query')
    if not row.get('ligands'):
        s -= 2
        why.append('no monomers to corroborate a hit')
    return s, '; '.join(why) or 'plain name'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--out', default='')
    ap.add_argument('--brief', default='')
    ap.add_argument('--limit', type=int, default=40)
    ap.add_argument('--split', type=int, default=0,
                    help='how many searchers to feed (0 = derive from --per-batch)')
    ap.add_argument('--per-batch', type=int, default=10,
                    help='rows per searcher. 20 is too many: on 2026-10-31 a searcher '
                         'given 20 rows spent 1.9M tokens and 44 tool calls and died '
                         'without writing its file, losing the whole half-queue')
    ap.add_argument('--batch-prefix', default=os.path.join(DATA, '_nodoi_web_batch'))
    ap.add_argument('--skip-searched', default='',
                    help='glob of the answer files already written by a searcher, e.g. '
                         '数据文件/_nodoi_web_search_*_20261031.json. Their rows - leads '
                         'AND recorded misses - are dropped before the limit, so a '
                         'second leg walks down the ranking instead of re-searching the '
                         'top 40 the first leg already spent its budget on.')
    ap.add_argument('--all', action='store_true', help='keep every no-DOI row')
    a = ap.parse_args()

    date = time.strftime('%Y%m%d')
    rows = json.load(open(a.db, encoding='utf-8'))
    if isinstance(rows, dict) and 'data' in rows:
        rows = rows['data']
    name_counts = Counter((r.get('cof_name') or '').strip() for r in rows)

    cand = []
    for i, r in enumerate(rows):
        if r.get('paper_doi'):
            continue
        sc, why = score(r, name_counts)
        name = (r.get('cof_name') or '').strip()
        acs = acronyms(r.get('ligands'))
        lig_names = [flat(lg.get('name')) for lg in (r.get('ligands') or [])
                     if isinstance(lg, dict)]
        cand.append({
            'idx': i,
            'cof_name': name,
            'acronyms': acs,
            'monomers': lig_names[:4],
            'method': flat((r.get('synthesis_conditions') or {}).get('method'))[:160],
            'score': sc,
            'why': why,
            # the two strings, spelled out so the searcher copies them verbatim
            'query_name': '"%s" covalent organic framework synthesis %s' % (
                name, ' '.join(acs[:2])),
            'query_monomers': '%s covalent organic framework' % ' '.join(
                acs[:2]) if len(acs) >= 2 else '%s covalent organic framework' % (
                ' and '.join(lig_names[:2]) or name),
            # for a person, not for a bot: Scholar answers an automated query with a
            # challenge page, and clearing one headlessly is off-limits, so the link
            # is printed and clicked by whoever has the browser open
            'scholar_url': 'https://scholar.google.com/scholar?q=%s' % urllib.parse.quote(
                '"%s" %s' % (name, ' '.join(acs[:2]))),
        })

    # self-describing rows are the 40 the corpus can already confirm; they sort
    # first because a hit there is checkable without a download
    def self_desc(r):
        conds = flat(r.get('synthesis_conditions'))
        return bool(set(acronyms(r.get('ligands'))) &
                    {m.group(1) for m in re.finditer(r'\b([A-Za-z][A-Za-z0-9\-]{1,15})\b', conds)})
    cand.sort(key=lambda c: (-c['score'], not self_desc(rows[c['idx']]), c['idx']))

    searched = []
    if a.skip_searched:
        done = set()
        for p in sorted(glob.glob(a.skip_searched)):
            try:
                data = json.load(open(p, encoding='utf-8'))
            except (ValueError, OSError):
                continue
            for l in (data.get('leads') or [] if isinstance(data, dict) else data) or []:
                if l.get('idx') is not None:
                    done.add(int(l['idx']))
            if isinstance(data, dict):
                for m in data.get('misses') or []:
                    if m.get('idx') is not None:
                        done.add(int(m['idx']))
        searched = sorted(done)
        cand = [c for c in cand if c['idx'] not in done]

    kept = cand if a.all else cand[:a.limit]
    out = a.out or os.path.join(DATA, '_nodoi_web_queries_%s.json' % date)
    json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'),
               'population': {'no_doi_rows': len(cand), 'listed': len(kept),
                              'skipped_already_searched': len(searched),
                              'self_describing': sum(1 for c in cand
                                                     if self_desc(rows[c['idx']]))},
               'rows': kept},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    size = max(1, a.per_batch)
    n = a.split if a.split else -(-len(kept) // size)
    n = max(1, n)
    size = -(-len(kept) // n)          # equal chunks, so no searcher gets 2x the queue
    for k in range(n):
        chunk = kept[k * size:(k + 1) * size]
        if not chunk:
            continue
        json.dump(chunk, open('%s_%d_%s.json' % (a.batch_prefix, k, date), 'w',
                              encoding='utf-8'), ensure_ascii=False, indent=1)

    brief = a.brief or os.path.join(DATA, '_nodoi_web_brief_%s.md' % date)
    lines = ['# Web search queue %s' % date, '',
             'no-DOI rows %d, listed here %d, of which self-describing %d.'
             % (len(cand), len(kept), sum(1 for c in cand if self_desc(rows[c['idx']]))),
             'A hit is a CANDIDATE DOI only. It is written to `数据文件/_nodoi_web_leads_<date>.json`',
             'and goes through `nodoi_web_intake.py` -> gates 1/2/4 -> independent readers.',
             'Never cite a paywall-circumventing host (Sci-Hub, LibGen, "pdf" mirrors).', '']
    for k in range(n):
        chunk = kept[k * size:(k + 1) * size]
        if not chunk:
            continue
        lines += ['## Batch %d - %d rows -> %s_%d_%s.json' % (k, len(chunk),
                                                              os.path.basename(a.batch_prefix), k, date), '',
                  '| idx | COF | score | query | monomers | Scholar |',
                  '|---|---|---|---|---|---|']
        for c in chunk:
            lines.append('| %d | %s | %d | `%s` | %s | [q](%s) |' % (
                c['idx'], c['cof_name'], c['score'], c['query_name'],
                ', '.join(c['acronyms'][:2]) or '-',
                c['scholar_url']))
        lines.append('')
    open(brief, 'w', encoding='utf-8').write('\n'.join(lines))

    print('no-DOI rows %d | listed %d (limit %d%s) | self-describing %d'
          % (len(cand), len(kept), a.limit, ' - ALL' if a.all else '',
             sum(1 for c in cand if self_desc(rows[c['idx']]))))
    if a.skip_searched:
        print('rows already answered by a searcher, dropped before the limit: %d'
              % len(searched))
    print('batches %d -> %s_0_%s.json ...' % (n, a.batch_prefix, date))
    print('brief -> %s' % brief)
    print('queries -> %s' % out)


if __name__ == '__main__':
    main()
