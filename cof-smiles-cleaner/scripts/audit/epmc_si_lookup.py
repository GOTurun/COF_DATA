# -*- coding: utf-8 -*-
"""Ask Europe PMC, DOI by DOI, whether an article it indexes has supplementary files
worth pulling - and write the answer into the file `fetch_epmc_si.py` reads.

Why this exists: `fetch_epmc_si.py` has always taken its queue from
`数据文件/_epmc_lookup.json`, but no script in the folder produced that file. So the
fetcher could only ever re-fetch the 424 DOIs somebody had looked up by hand once; a
new batch of leads had no way in. This is the missing half of the open channel.

Per DOI the EPMC search answers four things (`--verbose` prints them):
    pmcid  `PMC…` or None      EPMC indexes the full text
    oa     Y/N                 `isOpenAccess`
    epmc   Y/N                 `inEPMC` - the article is renderable there
    supp   Y/N                 `hasSuppl` - EPMC holds a supplementary zip

Only `pmcid and supp == Y` is fetchable by `fetch_epmc_si.py`, which takes its own
todo from this file. Everything else is an answer about the paper, not a failure of
the tool: `in EPMC, no SI on it` and `not in EPMC at all` are the two lines a person
needs before they open a browser, because they say which channel is dry.

Asks are cached in `数据文件/_epmc_lookup.json` and committed, so a re-run skips what
was already answered unless `--redo`. A request that raised or returned a non-2xx is
**never** written: a rate limit is not an answer about the paper, and booking it as
one would hide the DOI from every later run.

Usage:
  python 工作_si_main/epmc_si_lookup.py --queue 数据文件/_nodoi_fetch_list_<date>.txt
  python 工作_si_main/epmc_si_lookup.py --doi 10.1002/anie.202402095 --doi 10.1016/j.desal.2020.114312
  ... --redo                       # re-ask DOIs already answered
  ... --list 数据文件/_epmc_si_todo_<date>.txt    # the fetchable ones, for the record
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding='utf-8')

REST = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
LOOKUP = os.path.join(DATA, '_epmc_lookup.json')
DOI_RE = re.compile(r'\b10\.\d{4,5}/[^\s;"\'<>,]+\b')


def dois_from(path):
    """Read DOIs out of a .txt/.tsv (first field), a .json queue, or any file at all.

    The three shapes exist because the leads arrive from three tools: the mention
    trail writes a tab sheet, `nodoi_hunt` writes a JSON queue, a person types a list.
    """
    with open(path, encoding='utf-8', errors='ignore') as fh:
        raw = fh.read()
    if path.lower().endswith('.json'):
        try:
            d = json.loads(raw)
        except ValueError:
            d = None
        if d is not None:
            out = []
            items = d.values() if isinstance(d, dict) else d
            for it in items:
                doi = it.get('doi') if isinstance(it, dict) else it
                if isinstance(doi, str) and DOI_RE.search(doi):
                    out.append(DOI_RE.search(doi).group(0))
            return out
    out = []
    for line in raw.splitlines():
        m = DOI_RE.search(line.split('\t')[0])
        if m and m.group(0) not in out:
            out.append(m.group(0))
    return out


def epmc(doi, timeout=40):
    """One EPMC search for one DOI. Returns (row_or_None, hit_count, error_or_None)."""
    u = ('%s?query=%s&format=json&resultType=core&pageSize=5'
         % (REST, urllib.parse.quote('DOI:"%s"' % doi)))
    try:
        with urllib.request.urlopen(u, timeout=timeout) as r:
            if r.status != 200:
                return None, None, 'http %d' % r.status
            d = json.loads(r.read().decode('utf-8'))
    except Exception as exc:                       # noqa: BLE001 - an ask that failed is not an answer
        return None, None, 'raised %s' % type(exc).__name__
    rows = (d.get('resultList') or {}).get('result') or []
    hits = d.get('hitCount')
    want = doi.lower().rstrip('.')
    for row in rows:
        if (row.get('doi') or '').lower() == want:
            return row, hits, None
    return (rows[0], hits, 'doi-row-mismatch') if rows else (None, hits, None)


def ask(doi, row, hits, note=None):
    return {'pmcid': row.get('pmcid') if row else None,
            'oa': (row or {}).get('isOpenAccess', 'N') or 'N',
            'epmc': (row or {}).get('inEPMC', 'N') or 'N',
            'supp': (row or {}).get('hasSuppl', 'N') or 'N',
            'hit_count': hits,
            'at': str(datetime.date.today())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--queue', help='a .txt/.tsv/.json file of leads; DOIs are read out of it')
    ap.add_argument('--doi', action='append', default=[], help='one DOI (repeatable)')
    ap.add_argument('--out', default=LOOKUP, help='the lookup fetch_epmc_si.py reads')
    ap.add_argument('--list', help='write the fetchable DOIs here')
    ap.add_argument('--redo', action='store_true', help='re-ask DOIs the cache already answers')
    ap.add_argument('--sleep', type=float, default=0.25)
    ap.add_argument('--verbose', action='store_true')
    a = ap.parse_args()

    if not a.queue and not a.doi:
        ap.error('give --queue or at least one --doi')
    want = list(a.doi)
    if a.queue:
        want = dois_from(a.queue) + [d for d in want if d not in dois_from(a.queue)]
    want = [d.rstrip('.') for d in dict.fromkeys(want)]

    cache = json.load(open(a.out, encoding='utf-8')) if os.path.exists(a.out) else {}
    todo = [d for d in want
            if a.redo or not all(cache.get(d.lower(), {}).get(k) is not None
                                 for k in ('pmcid', 'oa', 'epmc', 'supp'))]
    print('asked for: %d DOI(s) | already answered, skipped: %d | asking now: %d'
          % (len(want), len(want) - len(todo), len(todo)))

    cats = {'fetchable (EPMC has the SI zip)': 0, 'in EPMC, no SI on it': 0,
            'indexed but not open / no PMCID': 0, 'not in EPMC at all': 0,
            'ask failed (not cached, rerun to retry)': 0}
    fetchable, errors = [], []
    for i, doi in enumerate(todo, 1):
        row, hits, err = epmc(doi)
        if err and err != 'doi-row-mismatch':
            print('  ERR %s %s' % (doi, err), flush=True)
            errors.append(doi)
            cats['ask failed (not cached, rerun to retry)'] += 1
            continue
        e = ask(doi, row, hits)
        cache[doi.lower()] = e
        if e['pmcid'] and e['supp'] == 'Y':
            key = 'fetchable (EPMC has the SI zip)'
            fetchable.append(doi)
        elif e['pmcid']:
            key = 'in EPMC, no SI on it'
        elif e['hit_count']:
            key = 'indexed but not open / no PMCID'
        else:
            key = 'not in EPMC at all'
        cats[key] += 1
        if a.verbose or err:
            print('  %-34s %s%s' % (doi, key, ' [%s]' % err if err else ''), flush=True)
        if i % 25 == 0:
            json.dump(cache, open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        time.sleep(a.sleep)

    json.dump(cache, open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    if a.list:
        with open(a.list, 'w', encoding='utf-8') as f:
            for d in fetchable:
                f.write('%s\t%s\n' % (d, cache[d.lower()]['pmcid']))

    print('\nlookup: %d entries in %s' % (len(cache), a.out))
    for k, v in cats.items():
        print('  %-46s %d' % (k, v))
    print('  %s' % ('fetchable this run: %d -> python 工作_si_main/fetch_epmc_si.py'
                    % len(fetchable)))
    print('  verdict_lookup: %s' % ('yes' if not errors else 'no (%d ask(s) failed)' % len(errors)))
    sys.exit(0 if not errors else 1)


if __name__ == '__main__':
    main()
