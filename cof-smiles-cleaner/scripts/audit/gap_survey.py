# -*- coding: utf-8 -*-
"""Which database rows have no paper behind them, and which papers were never fetched.

Every other coverage tool in this pipeline starts from a *queue* - a list of DOIs
somebody already decided to chase - and then says what is on disk for each. That
answers "did the download work". It cannot answer the question the audit actually
needs, which starts from the database: of the 2954 rows, how many can be read
back to a document at all? A row whose DOI was never queued is invisible to a
queue-driven report, and a row with no DOI is invisible to everything.

So this walks the rows, not the queue, and resolves each one through `textindex`,
which is the only reader of the corpus that knows a file's kind from its name.
Three levels of gap, because they have three different fixes:

  * `no_doi`      - the row carries no `paper_doi`. Nothing can be fetched for it
                    until provenance is established; that is `cof-provenance-hunt`'s
                    job, not a downloader's.
  * `no_document` - the row has a DOI and the corpus holds nothing under it. This
                    is "the paper was never downloaded".
  * `no_main` / `no_si` / `no_text` - the DOI is partly covered. `no_text` means a
                    document is on disk but was never parsed, so no scorer can read
                    it: the cheapest gap to close, and the easiest to miss.

Row counts and DOI counts are both reported, and they disagree on purpose. One
missing Wiley article can strand eight rows, and "13 DOIs missing a body" and "36
rows unreadable" are the same fact told to two different audiences - the fetcher
needs the first, the audit needs the second.

`--queue` writes `数据文件/_fetch_queue_<date>.json` in the shape the three
open-channel fetchers already read (`SI_QUEUE=<file> python fetch_elsevier.py`),
with a `channel` field that says who has to do the fetching:

  * `elsevier` / `springer_nature` / `mdpi` / `epmc` - no entitlement needed, the
    tool can run headless;
  * `browser` - Wiley, ACS and RSC sit behind Cloudflare/Akamai or an institution
    login. Per the standing rule this project never solves one of those
    challenges; the URL is handed to the user's own signed-in browser.

A DOI that `browser_intake.py --absent` already recorded as "the article page has
no supplement" is marked `si_absent` and left out of the SI queue, so the count of
missing SI can actually fall for a reason someone can point at.

Usage:
  python 工作_si_main/gap_survey.py                       # the report
  python 工作_si_main/gap_survey.py --queue               # + write the fetch queue
  python 工作_si_main/gap_survey.py --show 25 --out 数据文件/_gap_survey_<date>.txt
"""
import argparse
import collections
import datetime
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import textindex as T                                              # noqa: E402
import cofnames as C                                               # noqa: E402

# a folder of structure files is not "an SI we can read", and a 4 KB stub is a
# download that returned an HTML error page with HTTP 200 - both counts as absent
READABLE = ('.pdf', '.docx', '.doc', '.zip')
MIN_BYTES = 20000

# who can fetch it. The open channels are the ones with a registered headless
# fetcher; everything else needs the user's own entitlement, and this project
# never drives a login form or clears a challenge on the user's behalf.
OPEN_CHANNEL = {
    '10.1016': 'elsevier',
    '10.1038': 'springer_nature',
    '10.1007': 'springer_nature',
    '10.3390': 'mdpi',
}
PUBLISHER = {
    '10.1002': 'Wiley', '10.1021': 'ACS', '10.1039': 'RSC', '10.1016': 'Elsevier',
    '10.1038': 'Nature/Springer', '10.1007': 'Springer', '10.3390': 'MDPI',
    '10.1126': 'AAAS', '10.1073': 'PNAS', '10.1063': 'AIP', '10.1093': 'OUP',
    '10.1080': 'Taylor & Francis', '10.1111': 'Wiley', '10.1166': 'ASP',
    '10.1088': 'IOP', '10.1118': 'AAPM', '10.1109': 'IEEE', '10.3762': 'Beilstein',
    '10.3724': 'Science China', '10.26434': 'ChemRxiv', '10.21203': 'bioRxiv',
    '10.20944': 'Preprints.org', '10.1016': 'Elsevier', '10.1021': 'ACS',
}


def landing(doi):
    """Where a human opens this DOI, on the publisher's own site."""
    d = doi.lower()
    if d.startswith('10.1038/'):
        return 'https://www.nature.com/articles/' + doi.split('/', 1)[1]
    if d.startswith('10.1002/'):
        return 'https://onlinelibrary.wiley.com/doi/' + doi
    if d.startswith('10.1021/'):
        return 'https://pubs.acs.org/doi/' + doi
    if d.startswith('10.1016/'):
        return 'https://doi.org/' + doi
    # RSC's article URLs carry a year and a journal code the DOI does not give, so
    # the resolver is both correct and shorter than a guess.
    return 'https://doi.org/' + doi


def absent_dois():
    """DOI -> the browser's note, for every 'there is no SI to get' verdict on record."""
    out = {}
    for path in sorted(glob.glob(os.path.join(DATA, '_browser_intake_*.json'))):
        try:
            ledger = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        for c in ledger.get('checked', []):
            if c.get('status') == 'si-absent' and c.get('doi'):
                out[c['doi']] = c.get('evidence', '')
    return out


def held(doi, kind):
    """Readable documents the index resolves for one DOI and kind."""
    out = []
    for p in T.documents(doi, kind):
        if not p.lower().endswith(READABLE):
            continue
        try:
            if os.path.getsize(p) < MIN_BYTES:
                continue
        except OSError:
            continue
        out.append(p)
    return out


def caches(doi, kind):
    """Parsed text the index can read for this DOI and kind, best tool first."""
    return [p for p in T.texts(doi, kind) if os.path.getsize(p) >= 8]


def survey(db_path=DB):
    """Per-DOI coverage for every row that carries a DOI, plus the rows that do not.

    Returns (per_doi, no_doi_rows) where `per_doi` maps a DOI stem to its row
    indices and what the corpus holds for it.
    """
    rows = json.load(open(db_path, encoding='utf-8'))
    per_doi = collections.OrderedDict()
    no_doi = []
    for i, r in enumerate(rows):
        doi = str(r.get('paper_doi') or '').strip()
        if not doi:
            no_doi.append(i)
            continue
        stem = C.doi_stem(doi)
        per_doi.setdefault(stem, {'doi': doi, 'rows': [], 'titles': set()})['rows'].append(i)
        t = str(r.get('paper_title') or '').strip()
        if t:
            per_doi[stem]['titles'].add(t)
    absent = absent_dois()
    for stem, e in per_doi.items():
        e['main'] = held(stem, T.MAIN)
        e['si'] = held(stem, T.SI)
        e['main_text'] = caches(stem, T.MAIN)
        e['si_text'] = caches(stem, T.SI)
        e['has_main'] = bool(e['main'])
        e['has_si'] = bool(e['si'])
        e['si_absent'] = bool(absent.get(e['doi'])) and not e['has_si']
        e['si_absent_evidence'] = absent.get(e['doi'], '')
        e['prefix'] = e['doi'].split('/')[0]
        e['publisher'] = PUBLISHER.get(e['prefix'], e['prefix'])
        e['channel'] = OPEN_CHANNEL.get(e['prefix'], 'browser')
        e['titles'] = sorted(e['titles'])
    return per_doi, no_doi


def bucket(e):
    """The single most serious gap this DOI has, or '' when it is fully covered."""
    if not e['has_main'] and not e['has_si']:
        return 'no_document'
    if not e['has_main']:
        return 'no_main'
    if not e['has_si'] and not e['si_absent']:
        return 'no_si'
    if not e['main_text'] and not e['si_text']:
        return 'no_text'
    return ''


def queue_rows(per_doi):
    """The fetch queue, in the shape the open-channel fetchers already read.

    A `no_text` DOI is left out: it already holds the document, so what it needs is
    `extract_new.py`, and a queue entry with nothing to download is an entry a
    fetcher has to explain away.
    """
    out = []
    for stem, e in sorted(per_doi.items()):
        b = bucket(e)
        if not b or b == 'no_text':
            continue
        out.append({
            'doi': e['doi'], 'doi_stem': stem, 'prefix': e['prefix'],
            'publisher': e['publisher'], 'channel': e['channel'],
            'rows': list(e['rows']), 'title': (e['titles'] or [''])[0][:200],
            'gap': b, 'need_body': not e['has_main'],
            'need_si': not e['has_si'] and not e['si_absent'],
            'has_body2': e['has_main'], 'has_si2': e['has_si'],
            'si_absent': e['si_absent'],
            'urls': [landing(e['doi'])],
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--show', type=int, default=15)
    ap.add_argument('--queue', action='store_true', help='write the fetch queue')
    ap.add_argument('--out', default=os.path.join(
        DATA, '_gap_survey_%s.txt' % datetime.date.today().strftime('%Y%m%d')))
    ap.add_argument('--queue-out', default=os.path.join(
        DATA, '_fetch_queue_%s.json' % datetime.date.today().strftime('%Y%m%d')))
    args = ap.parse_args()

    T.build(force=True)
    per_doi, no_doi = survey(args.db)
    rows_total = sum(len(e['rows']) for e in per_doi.values()) + len(no_doi)
    by_bucket = collections.Counter()
    rows_by_bucket = collections.Counter()
    for e in per_doi.values():
        b = bucket(e) or 'covered'
        by_bucket[b] += 1
        rows_by_bucket[b] += len(e['rows'])

    lines = ['gap survey: which rows can be read back to a document?',
             f'  rows in the database   : {rows_total}',
             f'  rows with a DOI        : {rows_total - len(no_doi)} '
             f'({len(per_doi)} distinct DOIs)',
             f'  rows with no DOI at all: {len(no_doi)} '
             '(provenance, not fetching - see cof-provenance-hunt)',
             '',
             '  gap            DOIs    rows   what it means',
             '  ' + '-' * 66]
    MEAN = {
        'covered': 'a readable document and parsed text for at least one kind',
        'no_document': 'the paper was never downloaded',
        'no_main': 'SI only - no article body to score against',
        'no_si': 'body only - the recipe usually lives in the SI',
        'no_text': 'on disk but never parsed, so no scorer can read it',
    }
    for b in ('no_document', 'no_main', 'no_si', 'no_text', 'covered'):
        lines.append(f'  {b:<14} {by_bucket[b]:>5} {rows_by_bucket[b]:>7}   {MEAN[b]}')

    open_need = [e for e in per_doi.values() if bucket(e) and e['channel'] != 'browser']
    browser_need = [e for e in per_doi.values() if bucket(e) and e['channel'] == 'browser']
    lines += ['', f'  who has to fetch the {len(open_need) + len(browser_need)} DOI(s) with a gap:',
              f'    open channel (a tool can run headless): {len(open_need)}',
              f'    browser (entitled or challenged)      : {len(browser_need)}']
    for label, group in (('open', open_need), ('browser', browser_need)):
        c = collections.Counter(e['publisher'] for e in group)
        if c:
            lines.append(f'      {label}: ' + ', '.join(f'{k} {v}' for k, v in c.most_common()))
    absent = [e for e in per_doi.values() if e['si_absent']]
    lines.append(f'    recorded "no SI exists" by a browser  : {len(absent)} '
                 '(not re-asked for)')

    # the row-weighted view, because one missing article can strand eight rows
    stranded = sorted(((len(e['rows']), e) for e in per_doi.values()
                       if bucket(e) in ('no_document', 'no_main')),
                      key=lambda x: -x[0])
    lines += ['', f'  the {args.show} DOI(s) stranding the most rows:']
    for n, e in stranded[:args.show]:
        lines.append(f'    {n:>3} rows  {e["doi"]:<32} {bucket(e):<12} '
                     f'{e["publisher"]:<16} {(e["titles"] or [""])[0][:56]}')

    parse_only = [e for e in per_doi.values() if bucket(e) == 'no_text']
    if parse_only:
        lines += ['', f'  {len(parse_only)} DOI(s) hold a document that was never parsed '
                  '- extract_new.py, no download needed:']
        for e in parse_only[:args.show]:
            lines.append(f'    {e["doi"]:<32} main={len(e["main"])} si={len(e["si"])}')

    if args.queue:
        q = queue_rows(per_doi)
        json.dump(q, open(args.queue_out, 'w', encoding='utf-8'), indent=1,
                  ensure_ascii=False)
        lines += ['', f'  queue written: {os.path.relpath(args.queue_out, ROOT).replace(os.sep, "/")} '
                  f'({len(q)} DOIs, {sum(len(e["rows"]) for e in q)} rows)',
                  '    run an open channel with:  SI_QUEUE='
                  + os.path.relpath(args.queue_out, ROOT).replace(os.sep, '/')
                  + ' python 工作_si_main/fetch_elsevier.py',
                  '    the browser rows are for the user\'s own signed-in session - '
                  'this project never clears a challenge']

    text = '\n'.join(lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', os.path.relpath(args.out, ROOT).replace(os.sep, '/'))


if __name__ == '__main__':
    main()
