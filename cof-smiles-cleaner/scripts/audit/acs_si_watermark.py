"""Read the ACS download watermark as a printed identity mark for SI caches.

Gate 2 (`verify_job_doi_identity.py`) names a document by a printed DOI string or
by matching the DB row's `paper_title`. ACS Supporting Information prints neither:
the SI has no DOI, and most of these rows store a Chinese translation as the
title, so signal 2 cannot fire. Signal 3 is Crossref, which rate-limits by IP
(HTTP 429) and then cannot be asked at all. So an ACS SI row can be blocked with
no verdict either way - "could not ask" recorded as if it were "no".

What the SI *does* print is ACS's own download stamp in the page footer:

    Downloaded from pubs.acs.org/jacsat/article-supplement/157349/pdf/
    ja4c13256_si_001/ by HONG KONG POLYTECHNIC ...

`ja4c13256_si_001` is the manuscript ID ACS minted for that article: a journal
code plus the DOI's last segment (`10.1021/jacs.4c13256` -> `ja` + `4c13256`).
That is inside the document, not in its filename, so it survives the rule that a
filename DOI is never evidence. It is also falsifiable in the useful direction: a
watermark whose ID does *not* contain the DOI's last segment means the file on
disk is somebody else's SI filed under this name.

Journal codes are abbreviations, not the DOI's journal segment - Chem. Mater. is
`acs.chemmater` in the DOI and `cm` in the ID - so the test is on the last
segment of the DOI only.

Read-only. Writes JSON + a table, prints the counts, and exits non-zero if any
watermark contradicts its filename.

usage:
  python 工作_si_main/acs_si_watermark.py
  python 工作_si_main/acs_si_watermark.py --rows 数据文件/_nodoi_pairs_F1_20261031.json
"""
import argparse
import json
import os
import re
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import textindex as T                              # noqa: E402
import cut_si_jobs as C                            # noqa: E402
from audit_body_candidates import clean            # noqa: E402

# The full stamp, then a bare `<msid>_si_<n>` for pages where the footer lost its
# leading text. Both are ACS's own printing, not ours.
STAMP = re.compile(r'Downloaded\s+from\s+pubs\.?\s*acs\.?\s*org\S*?/pdf/([A-Za-z0-9]+)'
                   r'_si_(\d+)', re.I)
BARE = re.compile(r'\b([a-z]{2,6}\d[a-z0-9]{4,9})_si_(\d+)\b', re.I)


def last_segment(stem):
    """`10.1021_jacs.4c13256` -> `4c13256`; `10.1021_acs.chemmater.2c00738` -> same shape."""
    suf = stem.split('_', 1)[1] if '_' in stem else stem
    return suf.rsplit('.', 1)[-1].lower()


def watermark(txt):
    m = STAMP.search(txt) or BARE.search(txt)
    if not m:
        return None
    return {'msid': m.group(1).lower(), 'si_no': m.group(2),
            'full': m.group(0)[:160]}


def load_rows(path):
    d = json.load(open(path, encoding='utf-8'))
    return d['data'] if isinstance(d, dict) and 'data' in d else d


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', default=os.path.join(ROOT, '数据文件',
                                                 'cof_data_smiles_dois.json'))
    ap.add_argument('--rows', default='',
                    help='restrict to the DOIs in this rows/pairs JSON')
    ap.add_argument('--out', default='')
    ap.add_argument('--table', default='')
    a = ap.parse_args()
    date = time.strftime('%Y%m%d')

    only = set()
    if a.rows:
        rl = json.load(open(a.rows, encoding='utf-8'))
        for e in rl.get('rows', []):
            if e.get('doi'):
                only.add(e['doi'].replace('/', '_'))

    rows = load_rows(a.db)
    no_doi = {}
    for i, r in enumerate(rows):
        if (r.get('paper_doi') or '').strip():
            continue
        core = (r.get('cof_name') or '').split(' (')[0].strip()
        if core:
            no_doi.setdefault(C.squash(core).lower(), []).append(i)

    seen, agree, contra, nostamp = {}, [], [], 0
    for stem, kind, p in T.all_paths(None):
        if kind != T.SI or (only and stem not in only):
            continue
        if stem in seen:
            continue
        try:
            txt = C.squash(clean(open(p, encoding='utf-8', errors='ignore').read()))
        except OSError:
            continue
        seen[stem] = True
        w = watermark(txt)
        if not w:
            nostamp += 1
            continue
        tail = last_segment(stem)
        w['stem'] = stem
        w['doi'] = stem.replace('_', '/', 1)
        w['file'] = os.path.basename(p)
        w['tail'] = tail
        if tail and tail in w['msid']:
            w['verdict'] = 'agrees'
            agree.append(w)
        else:
            w['verdict'] = 'contradicts'
            contra.append(w)

    lines = ['# ACS SI 水印身份标记 %s' % date, '',
             '扫 SI 缓存 **%d** 份%s。' % (len(seen), '（限 %s 里的 DOI）' % os.path.basename(a.rows) if only else ''), '',
             '| 结果 | 份 |', '|---|---|',
             '| 水印 ID 含 DOI 末段（身份成立） | **%d** |' % len(agree),
             '| 水印 ID 与 DOI 末段矛盾（文件不是这份 SI） | **%d** |' % len(contra),
             '| 没有水印 | %d |' % nostamp]
    if contra:
        lines += ['', '## 🔴 矛盾的水印', '', '| 命名 DOI | 水印 ID | 文件 |', '|---|---|---|']
        for w in contra:
            lines.append('| `%s` | `%s` | `%s` |' % (w['doi'], w['msid'], w['file'][:60]))

    out = a.out or os.path.join(ROOT, '数据文件', '_acs_si_watermark_%s.json' % date)
    json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'),
               'db': os.path.basename(a.db), 'rows_filter': os.path.basename(a.rows),
               'si_caches_scanned': len(seen),
               'counts': {'agrees': len(agree), 'contradicts': len(contra),
                          'no_stamp': nostamp},
               'agrees': agree, 'contradicts': contra},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    table = a.table or os.path.join(ROOT, '数据文件', '_acs_si_watermark_%s.md' % date)
    open(table, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    print('SI caches scanned   %d' % len(seen))
    print('  watermark agrees  %d' % len(agree))
    print('  watermark CONTRA  %d' % len(contra))
    for w in contra:
        print('    %s != %s  (%s)' % (w['doi'], w['msid'], w['file']))
    print('  no watermark      %d' % nostamp)
    print('-> %s' % out)
    print('-> %s' % table)
    if contra:
        sys.exit(1)


if __name__ == '__main__':
    main()
