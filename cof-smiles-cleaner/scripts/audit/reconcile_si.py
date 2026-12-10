# -*- coding: utf-8 -*-
"""Rebuild SI/body coverage flags for the audit queue by scanning disk.

`has_body2` / `has_si2` say what we physically hold for a DOI, and the
si-fetcher skill reads them to decide what still has to be downloaded.

Kind comes from the file name (see cofnames.py): `<doi>__main.pdf` is the
article, `<doi>__SI.pdf` is its supporting information. Until the 2026-10-28
rename this script guessed with "'_si' appears in the name", which called an SI
downloaded under the bare DOI a body and an article parked in `si/` an SI. The
guess is gone: textindex.py walks the corpus once and every entry is classified
by its name, legacy names inheriting their folder's kind.

A folder that is only structure files (.cif/.fcf) is not "an SI we can read",
so - as before - only PDFs and Word/zip documents count.

"Still missing" and "checked, there is nothing to get" are different answers, and
the second one has to survive a script run: a DOI whose article page carries no
supplement is recorded by `browser_intake.py --absent` in
`数据文件/_browser_intake_<date>.json`, and that ledger marks the queue entry
`si_absent` here. Otherwise the queue re-asks for the same paper every day and the
count of missing SI never falls for a reason anyone can point at.
"""
import collections
import glob
import json
import os
import sys
import cli_help  # noqa: E402  (--help answers, never jobs)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textindex as T  # noqa: E402

ROOT = T.ROOT
DATA = os.path.join(ROOT, '数据文件')
QUEUE = os.environ.get('SI_QUEUE') or os.path.join(DATA, '_si_queue_20261027.json')
MIN_BYTES = int(os.environ.get('MIN_BYTES', 20000))
READABLE = ('.pdf', '.docx', '.doc', '.zip')


def absent_dois():
    """DOI -> what the browser saw, for every 'no SI exists' verdict on record."""
    out = {}
    for path in sorted(glob.glob(os.path.join(DATA, '_browser_intake_*.json'))):
        try:
            ledger = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        for c in ledger.get('checked', []):
            if c.get('status') == 'si-absent' and c.get('doi'):
                out[c['doi']] = {'evidence': c.get('evidence', ''),
                                 'ledger': os.path.basename(path),
                                 'checked_at': c.get('checked_at', '')}
    return out


def held(doi, kind):
    """Real documents we hold for one DOI, article or SI, best folder first."""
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


def main():
    cli_help.answer_if_help(__doc__)
    q = json.load(open(QUEUE, encoding='utf-8'))
    absent = absent_dois()
    for e in q:
        e['has_body2'] = bool(held(e['doi'], T.MAIN))
        e['has_si2'] = bool(held(e['doi'], T.SI))
        # a verdict is only a verdict while the file really is not there; if a later
        # download landed, the disk wins and the note stays as history
        note = absent.get(e['doi'])
        e['si_absent'] = bool(note) and not e['has_si2']
        if e['si_absent']:
            e['si_absent_evidence'] = note['evidence']
        else:
            e.pop('si_absent_evidence', None)
    json.dump(q, open(QUEUE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    tot = len(q)
    both = sum(1 for e in q if e['has_body2'] and e['has_si2'])
    si_only = sum(1 for e in q if e['has_si2'] and not e['has_body2'])
    body_only = sum(1 for e in q if e['has_body2'] and not e['has_si2'])
    neither = sum(1 for e in q if not e['has_body2'] and not e['has_si2'])
    print(f'queue {tot} | body+SI {both} | SI only {si_only} | body only {body_only} | neither {neither}')
    need = [e for e in q if not e['has_si2'] and not e['si_absent']]
    absent_rows = [e for e in q if e['si_absent']]
    print(f'still no SI: {len(need)} '
          f'(+ {len(absent_rows)} checked in a browser and there is no SI to get)')
    print('  by publisher:', dict(collections.Counter(e['prefix'] for e in need).most_common()))
    if absent_rows:
        print('  no SI exists:', ', '.join(e['doi'] for e in absent_rows))
    nrows = lambda e: len(e['rows']) if isinstance(e['rows'], list) else int(e['rows'])
    rows = sum(nrows(e) for e in q)
    rows_ok = sum(nrows(e) for e in q if e['has_si2'])
    rows_body = sum(nrows(e) for e in q if e['has_body2'])
    print(f'rows covered by a downloaded SI: {rows_ok} / {rows}')
    print(f'rows with a body on disk: {rows_body} / {rows}')
    print('neither sample:', [e['doi'] for e in q if not e['has_body2'] and not e['has_si2']])
    if '--detail' in sys.argv:
        for e in need:
            print('  no SI:', e['doi'], e['prefix'], nrows(e), 'rows')


if __name__ == '__main__':
    main()
