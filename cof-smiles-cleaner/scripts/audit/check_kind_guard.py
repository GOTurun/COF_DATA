# -*- coding: utf-8 -*-
"""Measure an intake batch against its own claim: `--as SI` is the operator's
word, this is the corpus's.

`normalize_names.py --dirs <folder> --as SI` labels a folder of bare downloads as
supporting information. That is the one step in intake where a human asserts
something a file cannot prove about itself, so it gets checked before any row
from the batch can be written: every landed document's cache is compared, by
6-gram containment (`cofnames.overlap`), with the same DOI's article cache.

What the bands mean, measured on this corpus:

    an article and its own SI      0.38 - 0.97   same document
    a real SI vs the article       0.01 - 0.14   different documents
    the cut                        0.30

A file above the cut is not automatically mislabelled - an ACS SI *cover page*
reprints the article title and authors and sits at 0.385 for exactly that reason
(`10.1021/jp807692w`, 2026-10-28). So the tool also reads the file's own first
line for a SUPPORTING/SUPPLEMENTARY INFORMATION header, and reports the two
signals together instead of acting on one:

    header + high overlap  -> argue  (almost always cover-page boilerplate)
    no header + ~1.0       -> suspect, hand it to `relabel_si.py`

    python 工作_si_main/check_kind_guard.py --dir 工作_si_main/si_acs_20261028
    python 工作_si_main/check_kind_guard.py --dir ... --out 数据文件/_kind_guard_x.json

Reads only. Exit 1 when a file has no SI header and reads like the article.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import cofnames as C          # noqa: E402
import textindex as T         # noqa: E402
import normalize_names as N   # noqa: E402  one spelling of the SI banner, not two

# an ACS/Nature SI cover page opens "1 Supporting Information ..." or "S1
# Supporting Information for ...": the marker comes first, so the anchored rule
# above does not see it. Both signals are reported; the verdict uses either.
PAGED_HEADER_RE = re.compile(
    r'^\s*(?:[0-9]+|[SP]?[0-9]{1,3}\s*[.)]?)?\s*'
    r'(SUPPORTING|SUPPLEMENTARY)\s+INFORMATION', re.I)
MATCH_CUT = 0.30
ARTICLE_CUT = 0.90
DOC_EXT = ('.pdf', '.docx', '.doc', '.zip')


def head_of(path, chars=120):
    try:
        with open(path, encoding='utf-8', errors='ignore') as fh:
            return ' '.join(fh.read(chars).split())
    except OSError:
        return ''


def pages(path):
    """Page count for a band-breaker only - importing PyMuPDF costs a second."""
    if not path.lower().endswith('.pdf'):
        return None
    try:
        import pymupdf
    except ImportError:
        return None
    try:
        with pymupdf.open(path) as doc:
            return doc.page_count
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True, help='intake folder that claims to be SI')
    ap.add_argument('--as', dest='claim', default=C.SI, choices=(C.SI, C.MAIN))
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    d = os.path.abspath(a.dir)
    T.build(force=True)
    rows, no_cache, no_article = [], 0, 0
    for name in sorted(os.listdir(d)):
        fp = os.path.join(d, name)
        p = C.parse_name(name)
        if not os.path.isfile(fp) or p['ext'] not in DOC_EXT or not p['doi']:
            continue
        doc_cache = T.cache_file(p['doi'], a.claim, C.cache_name(name, 'mu')) \
            or T.cache_file(p['doi'], a.claim, C.cache_name(name, 'docx'))
        if not doc_cache:
            no_cache += 1
            continue
        article = [t for t in T.texts(p['doi'], C.MAIN if a.claim == C.SI else C.SI)
                   if t != doc_cache]
        if not article:
            no_article += 1
            rows.append({'file': name, 'doi': p['doi'], 'overlap': None,
                         'si_header': N.header_kind(doc_cache) == C.SI,
                         'si_header_with_page_marker': False,
                         'verdict': 'unmeasurable: no opposite-kind cache'})
            continue
        ov = max(C.overlap(doc_cache, t) for t in article)
        # ask the planner's own test, not a 40-char copy of it: Science's banner
        # sits after two URL lines and would read as "no header" here
        header = N.header_kind(doc_cache) == C.SI
        paged = header or bool(PAGED_HEADER_RE.match(head_of(doc_cache, 40)))
        if ov >= ARTICLE_CUT and not paged:
            verdict = 'suspect_article'       # same document as the article, says nothing else
        elif ov >= MATCH_CUT:
            verdict = 'argue'                 # boilerplate overlap, or a real mislabel
        else:
            verdict = 'distinct_document'
        rows.append({'file': name, 'doi': p['doi'], 'cache': os.path.basename(doc_cache),
                     'overlap': round(ov, 3), 'si_header': header,
                     'si_header_with_page_marker': paged,
                     'verdict': verdict, 'head': head_of(doc_cache, 90)})

    bands = {}
    for r in rows:
        o = r['overlap']
        band = ('no article cache' if o is None else
                '>=0.90 (it IS the article)' if o >= ARTICLE_CUT else
                '0.30-0.90 (argue)' if o >= MATCH_CUT else
                '<0.30 (a different document)')
        bands[band] = bands.get(band, 0) + 1
    suspects = [r for r in rows if r['verdict'] == 'suspect_article']
    argued = sorted((r for r in rows if r['overlap'] or r['overlap'] == 0),
                    key=lambda r: -r['overlap'])[:10]
    report = {
        'folder': os.path.relpath(d, ROOT).replace(os.sep, '/'), 'claim': a.claim,
        'documents': len(rows) + no_cache, 'measured': len(rows),
        'without_a_cache_yet': no_cache, 'without_an_opposite_cache': no_article,
        'si_header_openers': sum(1 for r in rows if r['si_header']),
        'si_header_openers_including_paged': sum(
            1 for r in rows if r['si_header_with_page_marker']),
        'bands': bands, 'suspects': suspects,
        'top_overlaps': [{'doi': r['doi'], 'file': r['file'], 'overlap': r['overlap'],
                          'si_header': r['si_header'],
                          'paged_header': r['si_header_with_page_marker']}
                         for r in argued],
        'rule': 'header beats the shingle count; only a no-header ~1.0 hit is a relabel',
        'next': ('python 工作_si_main/relabel_si.py --dirs %s' % a.dir) if suspects
                else 'labels stand - record this report next to the probe output',
    }
    print('folder %s | claim %s | %d documents, %d measured'
          % (report['folder'], a.claim, report['documents'], report['measured']))
    print('  opens with an SI header: %d' % report['si_header_openers'])
    print('  no cache yet: %d | no opposite-kind cache to compare: %d'
          % (no_cache, no_article))
    for b, n in sorted(bands.items()):
        print('  %-34s %d' % (b, n))
    for r in argued[:10]:
        print('    %-46s %-7s %6.3f'
              % (r['file'], 'header' if r['si_header'] else
                 ('paged' if r['si_header_with_page_marker'] else '-'), r['overlap']))
    for r in suspects:
        print('  SUSPECT %s pages=%s head=%r' % (r['file'], pages(os.path.join(d, r['file'])), r['head']))
    print('  verdict: %s' % ('LABELS STAND' if not suspects else 'RUN relabel_si.py'))
    if a.out:
        out = os.path.abspath(a.out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(report, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', out)
    return 1 if suspects else 0


if __name__ == '__main__':
    sys.exit(main())
