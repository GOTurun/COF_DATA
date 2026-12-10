"""Size and verify the cutter's glued-heading false negative.

`cut_si_jobs.py` decides whether a document *makes* a material by matching
HEADING at the start of a sentence. A section title has no period, so it never
triggers a boundary and the recipe heading behind it lands mid-sentence:
`Experimental Methods Synthesis of X A pyrex tube was charged with …`. The
material is then reported as "appears only as mention - a procedure uses this
material, none makes it" while the sibling heading that happened to open its own
sentence is accepted. Found 2026-10-31 on 10.31635/ccschem.024.202404867 row
2194: NiSN3Por-PDAN-COF refused, NiN4Por-PDAN-COF accepted, same document.

This tool measures the phenomenon the way the cutter sees it - `squash(clean(..))`
first, so no line break survives - and segments with BOUND alone, so the count
does not move when HEAD_BOUND is fixed. It then asks the cutter about every row it
rescued, so the output is "does the fix actually deliver these rows", not "does a
string appear in a file".

Read-only on the DB. Writes JSON + a table and prints the counts.

usage:
  python 工作_si_main/cut_heading_glue.py
  python 工作_si_main/cut_heading_glue.py --no-verify     # size only, skip cutter
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import textindex as T                              # noqa: E402
import cut_si_jobs as C                            # noqa: E402
from audit_body_candidates import clean            # noqa: E402

CUTTER = os.path.join(ROOT, '工作_si_main', 'cut_si_jobs.py')

# The heading the cutter matches, and the same words as they appear mid-sentence.
# Title case and `of` are what separate a heading from prose ("the synthesis of").
GLUED = re.compile(r'\s((?:\d+[.)]\s*)?(?:Synthesis|Synthesizing|Preparation|'
                   r'Fabrication)\s+of\s+[^.;]{1,120})')


def segments(txt):
    """Sentences under BOUND alone - the splitter as it was before HEAD_BOUND."""
    out, pos = [], 0
    for m in C.BOUND.finditer(txt):
        out.append(txt[pos:m.start()].strip())
        pos = m.end()
    if pos < len(txt):
        out.append(txt[pos:].strip())
    return [t for t in out if t]


def glued(txt):
    """Headings that sit inside a BOUND sentence, so HEADING.match misses them."""
    out = []
    for t in segments(txt):
        if C.HEADING.match(t):
            continue
        m = GLUED.search(t)
        if m:
            out.append(C.squash(m.group(1)))
    return out


def names_of(head):
    m = re.match(r'^(?:\d+[.)]\s*)?\w+\s+of\s+(.+)$', head.strip())
    if not m:
        return []
    parts = re.split(r'\s+and\s+|,', m.group(1))
    return [p.strip(' .') for p in parts if p.strip(' .')]


def load_rows(path):
    d = json.load(open(path, encoding='utf-8'))
    return d['data'] if isinstance(d, dict) and 'data' in d else d


def verify(by_doi, tmp):
    """Ask the cutter about each rescued row; {idx: verdict}."""
    os.makedirs(tmp, exist_ok=True)
    out = {}
    for (doi, src), idxs in sorted(by_doi.items()):
        env = dict(os.environ, DOI=doi, SRC=src,
                   ROWS=','.join(str(i) for i in idxs))
        f = os.path.join(tmp, '%s__%s.json' % (C.squash(doi).replace('/', '_'), src))
        p = subprocess.run([sys.executable, CUTTER, '--out', f], env=env,
                           capture_output=True, text=True, encoding='utf-8',
                           errors='ignore')
        made = set()
        if os.path.exists(f):
            try:
                made = {j['idx'] for j in json.load(open(f, encoding='utf-8'))}
            except (ValueError, KeyError):
                pass
        for i in idxs:
            out[i] = 'accepted' if i in made else (
                'refused' if p.returncode == 0 else 'crashed')
        print('  cutter %s %s rows %s -> %s' % (
            doi, src, idxs, Counter(out[i] for i in idxs)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', default=os.path.join(ROOT, '数据文件',
                                                 'cof_data_smiles_dois.json'))
    ap.add_argument('--out', default='')
    ap.add_argument('--table', default='')
    ap.add_argument('--no-verify', action='store_true',
                    help='size only; do not ask the cutter about the rescued rows')
    ap.add_argument('--groups', default='',
                    help='skip the 4356-text scan and A/B the rows already recorded '
                         'in this JSON - a cutter change is measured in minutes, '
                         'not a quarter of an hour')
    ap.add_argument('--ab', action='store_true',
                    help='also run the cutter with HEAD_BOUND disabled '
                         '(_cutter_nofix.py) and report the delta, so a splitter '
                         'change is measured rather than assumed')
    a = ap.parse_args()
    date = time.strftime('%Y%m%d')

    rows = load_rows(a.db)
    no_doi = {}
    for i, r in enumerate(rows):
        if (r.get('paper_doi') or '').strip():
            continue
        core = (r.get('cof_name') or '').split(' (')[0].strip()
        if core:
            no_doi.setdefault(C.squash(core).lower(), []).append(i)

    docs, glued_total, rescuable, by_doi = [], 0, {}, {}
    scanned = 0
    if a.groups:
        prev = json.load(open(a.groups, encoding='utf-8'))
        rescuable = {int(k): v for k, v in (prev.get('rows') or {}).items()}
        for i, es in rescuable.items():
            for e in es:
                by_doi.setdefault((e['doi'], e['src']), set()).add(i)
        scanned = prev['texts_scanned']
        docs = prev.get('docs') or []
        glued_total = prev.get('glued_headings', 0)
        paths = []
        print('--groups: reusing %d rows / %d DOI groups from %s, scan skipped'
              % (len(rescuable), len(by_doi), os.path.basename(a.groups)))
    else:
        paths = T.all_paths(None)
        scanned = len(paths)
    for stem, kind, p in paths:
        try:
            raw = open(p, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        txt = C.squash(clean(raw))
        g = glued(txt)
        if not g:
            continue
        glued_total += len(g)
        doi = stem.replace('_', '/', 1)
        src = 'si' if kind == T.SI else 'body'
        hit = []
        for head in g:
            for nm in names_of(head):
                idxs = no_doi.get(C.squash(nm).lower())
                if not idxs:
                    continue
                hit.append({'name': nm, 'idx': idxs, 'heading': head[:120]})
                for i in idxs:
                    rescuable.setdefault(i, []).append(
                        {'name': nm, 'doi': doi, 'src': src,
                         'file': os.path.basename(p), 'heading': head[:120]})
                    by_doi.setdefault((doi, src), set()).add(i)
        docs.append({'file': os.path.basename(p), 'doi': doi, 'src': src,
                     'chars': len(txt),
                     'glued_headings': [h[:120] for h in g],
                     'matches_no_doi_rows': hit})

    order = sorted(rescuable)
    verdicts = {} if a.no_verify else verify(
        by_doi, os.path.join(ROOT, '数据文件', '_cut_heading_glue_verify_%s' % date))
    before = {}
    if a.ab and not a.no_verify:
        global CUTTER
        real, CUTTER = CUTTER, os.path.join(ROOT, '工作_si_main', '_cutter_nofix.py')
        print('--ab: cutter with HEAD_BOUND disabled')
        before = verify(by_doi, os.path.join(
            ROOT, '数据文件', '_cut_heading_glue_verify_off_%s' % date))
        CUTTER = real
        flip = [i for i in order if before.get(i) != 'accepted'
                and verdicts.get(i) == 'accepted']
        lost = [i for i in order if before.get(i) == 'accepted'
                and verdicts.get(i) != 'accepted']
        print('  fix flips to accepted %d %s' % (len(flip), flip))
        print('  fix loses             %d %s' % (len(lost), lost))

    tag = 'ab_%s' % a.groups[-11:-5] if a.groups else ''
    out = a.out or os.path.join(ROOT, '数据文件',
                               '_cut_heading_glue_%s%s.json' % (date, tag))
    json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'),
               'db': os.path.basename(a.db), 'db_mtime': time.strftime(
                   '%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(a.db))),
               'texts_scanned': scanned, 'texts_with_glued_heading': len(docs),
               'glued_headings': glued_total,
               'no_doi_rows': len({i for v in no_doi.values() for i in v}),
               'rescuable_rows': len(order),
               'cutter_verdicts': verdicts,
               'cutter_verdicts_before_fix': before,
               'rows': {str(i): rescuable[i] for i in order},
               'docs': docs},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    acc = [i for i in order if verdicts.get(i) == 'accepted']
    lines = ['# 粘连标题漏检 %s' % date, '',
             '按切割器自己的口径（`squash(clean())`，换行已没了；只用 BOUND 断句）扫 %d 份缓存文本。'
             % scanned, '',
             '| 量 | 数 |', '|---|---|',
             '| 含粘连标题的文本 | %d |' % len(docs),
             '| 粘连标题处数 | %d |' % glued_total,
             '| 标题材料名命中无 DOI 行 | **%d** |' % len(order)]
    if verdicts:
        lines.append('| 其中切割器现在肯做 | **%d** |' % len(acc))
        for v, n in Counter(verdicts[i] for i in order).most_common():
            lines.append('| 裁决 `%s` | %d |' % (v, n))
    lines += ['', '| 行 | 材料 | DOI | 标题 |', '|---|---|---|---|']
    for i in order:
        e = rescuable[i][0]
        lines.append('| %d%s | %s | `%s` | %s |' % (
            i, '' if not verdicts else (' ✅' if verdicts.get(i) == 'accepted' else ' ❌'),
            e['name'], e['doi'], e['heading'].replace('|', '/')[:60]))
    table = a.table or os.path.join(ROOT, '数据文件',
                                  '_cut_heading_glue_%s%s.md' % (date, tag))
    open(table, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    print('texts scanned         %d' % scanned)
    print('texts glued heading   %d' % len(docs))
    print('glued headings        %d' % glued_total)
    print('no-DOI rows rescuable %d' % len(order))
    if verdicts:
        print('  cutter now accepts  %d' % len(acc))
        print('  verdicts', dict(Counter(verdicts[i] for i in order)))
    print('-> %s' % out)
    print('-> %s' % table)


if __name__ == '__main__':
    main()
