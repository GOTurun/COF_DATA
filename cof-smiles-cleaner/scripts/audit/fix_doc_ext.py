"""Rename a corpus document whose bytes disagree with the extension its name promises.

The extension in a corpus name is a routing decision, not a label: `__SI.pdf` is
handed to the PDF reader and `__SI.docx` to the Word one. When the two disagree the
document parses as nothing, the DOI reads as "SI on disk, no text", and every row
pointing at it is scored against an empty file - which looks like a weak paper
rather than a misnamed download.

Measured 2026-10-30: 1331 named documents, 4 mismatches, all four a Wiley SI
served as .docx and taken into the corpus as `.pdf`
(10.1002/adma.73490, 10.1002/advs.202401804, 10.1002/advs.202503693,
10.1002/anie.202502513 = 21 rows). Section A of `naming_regression.py` now counts
the same thing as a guard, so the next one is caught before it is cited.

Nothing here invents a name: the new one is `C.build()` of the DOI/kind/part the
old name already carried, and `C.assert_canonical` has to accept it. The rename is
written as a `_relabels_*` manifest with ROOT-relative `old`/`new` - the shape
section B of `naming_regression.py` chains through - so the old name is accounted
for rather than looking deleted, and `--undo --manifest <that file>` puts it back.

Usage:
  python 工作_si_main/fix_doc_ext.py                      # plan, nothing touched
  python 工作_si_main/fix_doc_ext.py --apply
  python 工作_si_main/fix_doc_ext.py --undo --apply --manifest 数据文件/_relabels_<ts>_docext.json
"""
import argparse
import datetime
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import cofnames as C          # noqa: E402
import textindex as T         # noqa: E402

DATA = os.path.join(ROOT, '数据文件')


def true_extension(path, magic):
    """The extension the extractor needs: an OOXML zip is a docx, not a zip."""
    if magic == 'zip':
        try:
            names = zipfile.ZipFile(path).namelist()
        except (OSError, zipfile.BadZipFile):
            return 'zip'
        return 'docx' if '[Content_Types].xml' in names else 'zip'
    if magic == 'ole':
        return 'doc'
    return 'pdf'


def plan():
    rows, seen = [], set()
    for stem, kind, fp in T.all_paths():
        if fp in seen or fp.lower().endswith('.txt'):
            continue
        seen.add(fp)
        p = C.parse_name(os.path.basename(fp))
        want = C.MAGIC_BY_EXT.get(p['ext'])
        if not (p['doi'] and want):
            continue
        got = C.magic_class(fp)
        if not got or got == want:
            continue
        ext = true_extension(fp, got)
        if ext == p['ext'].lstrip('.'):
            continue
        rows.append({'file': fp, 'name_says': p['ext'], 'bytes_are': got,
                     'doi': p['doi'], 'kind': kind, 'part': p['part'],
                     'old': os.path.basename(fp),
                     'new': C.build(p['doi'], kind, part=p['part'], ext=ext),
                     'bytes': os.path.getsize(fp)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    a = ap.parse_args()
    T.build(force=True)

    if a.undo:
        m = json.load(open(a.manifest, encoding='utf-8'))
        back = 0
        for mv in m['moves']:
            dst, src = os.path.join(ROOT, mv['old']), os.path.join(ROOT, mv['new'])
            if os.path.exists(src) and not os.path.exists(dst):
                if a.apply:
                    os.rename(src, dst)
                back += 1
        print(f'undo: {back} rename(s) '
              f'{"would reverse" if not a.apply else "reversed"}')
        sys.exit(0)

    rows = plan()
    print(f'corpus documents whose bytes disagree with their extension: {len(rows)}')
    for r in rows:
        print(f"  {r['old']}  says {r['name_says']}, bytes are {r['bytes_are']} "
              f"({r['bytes'] // 1024}KB)  -> {r['new']}")
    if not rows:
        print('verdict_ext: clean - every named document is the container it claims')
        sys.exit(0)
    if not a.apply:
        print('dry run - nothing renamed (--apply)')
        sys.exit(0)

    moves, done = [], 0
    for r in rows:
        dst = os.path.join(os.path.dirname(r['file']), r['new'])
        if os.path.exists(dst):
            print(f"  held back, {r['new']} already exists")
            continue
        os.rename(r['file'], dst)
        C.assert_canonical(r['new'], kind=r['kind'])
        # the shape `naming_regression.later_moves()` reads: ROOT-relative `old`
        # and `new`, under a `_relabels_*` file with direction 'relabel'. A rename
        # in any other shape is invisible to section B, so the promised old name
        # would read as an unaccounted disappearance.
        moves.append({'old': os.path.relpath(r['file'], ROOT).replace(os.sep, '/'),
                      'new': os.path.relpath(dst, ROOT).replace(os.sep, '/'),
                      'doi': r['doi'], 'kind': r['kind'], 'part': r['part'],
                      'ext': '.' + r['new'].rsplit('.', 1)[-1],
                      'name_said': r['name_says'], 'bytes_are': r['bytes_are']})
        done += 1
    out = os.path.join(DATA, '_relabels_%s_docext.json'
                       % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    json.dump({'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'direction': 'relabel', 'tool': 'fix_doc_ext.py',
               'manifest_of': out, 'renamed': done,
               'failed': len(rows) - done, 'moves': moves},
              open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'renamed {done} of {len(rows)} -> {os.path.basename(out)}')
    print('verdict_ext: ' + ('fixed' if done == len(rows) else 'partial'))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
