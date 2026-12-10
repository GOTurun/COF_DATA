# -*- coding: utf-8 -*-
"""Extract text for whatever landed in the download folders and has no cache.

The intake step of the audit pipeline, and since 2026-10-28 the only job left
that used to invent its own file names. It now asks `cofnames.py` for every
target, so what it writes is always

    <doi>__main__mu.txt      -> 工作_si_main/text_body      (article, PyMuPDF)
    <doi>__SI__mu.txt        -> 工作_si_main/text_si        (SI, PyMuPDF)
    <doi>__SI__docx.txt      -> same folder, Word/OOXML dump
    <doi>__SI-001__mu.txt    -> same folder, one part of a numbered SI

and it refuses a document the index cannot name. "Which half of the paper is
this file?" is answered by the name when the name says it, and otherwise by the
folder it was landed into - the same decision `normalize_names.py --dirs <folder>`
makes, in the open, once; this job re-guesses nothing. That is also why the
Ghostscript `txtwrite` path is gone - it interleaved the two columns of a
double-column PDF into unreadable sentences and was the reason a slice of
"verbatim" evidence once had to be thrown away. PyMuPDF block order is the
extractor the matcher was built on.

    python 工作_si_main/extract_new.py                    # dry run: the plan
    python 工作_si_main/extract_new.py --write             # extract
    SRC_DIRS=工作_si_main/pdf python ...   # only that folder, e.g. a fresh drop

A document already held as text by the same tool, in any folder the index reads
(`textindex.py`), is skipped - that is what keeps re-runs cheap and stops the
same PDF being dumped twice under two folders.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cofnames as C  # noqa: E402
import textindex as T  # noqa: E402
from extract_body_text import extract  # noqa: E402  PyMuPDF block order + clean()
import cli_help  # noqa: E402  (--help answers, never jobs)

HERE = os.path.dirname(C.__file__)
COF = os.path.dirname(HERE)
DOC_EXT = ('.pdf', '.docx')
# one folder per kind: the article cache and the SI cache never share a file
OUT_BY_KIND = {C.MAIN: os.path.join(HERE, 'text_body'),
               C.SI: os.path.join(HERE, 'text_si')}
TOOL_BY_EXT = {'.pdf': 'mu', '.docx': 'docx'}
MIN_BYTES = int(os.environ.get('MIN_BYTES', 200))


def sources():
    """Every article / SI document in the intake folders that has no cache.

    The walk is recursive and the identity comes from `textindex`, because the
    one-level `glob('<folder>/*')` this used to run could not see a folder: `si/`
    keeps every paper with more than one file in a folder named after its DOI, so
    590 documents - 47 of them with no text cache anywhere - sat on disk invisible
    to the extractor, to the audit and to the download sheet, which all read that
    as "this SI has never been obtained". `SRC_DIRS` says *where to look*; it does
    not say how deep. A document the named folders hold but the index refuses to
    name is reported as REFUSED, which is the same open question the old no-kind
    token check raised: run `normalize_names.py --dirs <folder>` on it.
    """
    dirs = [d for d in os.environ.get('SRC_DIRS', '').split(':') if d]
    if not dirs:
        # no list to keep in step with: the folders to read are the folders the
        # corpus is defined by. `textindex.FOLDERS` already says which shelves hold
        # the articles and which the SI, and a default that named folders by hand
        # was how `si/`'s per-DOI folders stopped being extracted at all.
        dirs = [rel for rel, _kind in T.FOLDERS]
    dirs = [d for d in dirs if os.path.isdir(os.path.join(COF, d))]
    named = {os.path.realpath(p): (stem, kind)
             for stem, kind, p in T.all_paths() if not p.lower().endswith('.txt')}
    txt = {}
    for stem, kind, p in T.all_paths():
        if p.lower().endswith('.txt'):
            txt.setdefault((stem, kind), set()).add(
                C.parse_name(os.path.basename(p))['tool'])
    todo, refused, cached = [], [], 0
    for rel in dirs:
        folder = os.path.join(COF, rel.replace('/', os.sep))
        for path in sorted(T._walk(folder)):
            name = os.path.basename(path)
            p = C.parse_name(name)
            if p['ext'] not in DOC_EXT:
                continue
            hit = named.get(os.path.realpath(path))
            if not hit:
                refused.append(os.path.relpath(path, COF).replace(os.sep, '/'))
                continue
            stem, kind = hit
            tool = TOOL_BY_EXT[p['ext']]
            # ask the index, not one folder: rounds cached the same document in
            # more than one place, and any copy of the same tool is enough
            if tool in txt.get((stem, kind), ()):
                cached += 1
                continue
            try:
                cache = C.name_for(stem, kind, '.txt', tool=tool, part=p['part'])
                C.assert_canonical(cache, kind=kind, tool=tool)
            except C.BadName as exc:
                refused.append('%s (%s)' % (
                    os.path.relpath(path, COF).replace(os.sep, '/'), exc))
                continue
            todo.append((path, {'doi': stem, 'kind': kind, 'cache': cache}, tool))
    # Two documents of one DOI may not fight over one cache name. MOESM1, MOESM2
    # and MOESM3 in the same folder all resolve to that folder's DOI and kind, so
    # the last dump would silently overwrite the first two. Which part is which is
    # a naming decision, and naming decisions are made in the open by
    # `normalize_names.py --dirs <folder>` (`__SI.pdf` / `__SI-2.pdf`); here a
    # collision is reported and nothing is extracted for it.
    want = {}
    for item in todo:
        want.setdefault(item[1]['cache'], []).append(item)
    clash = sorted(k for k, v in want.items() if len(v) > 1)
    todo = [i for i in todo if i[1]['cache'] not in clash]
    return todo, refused, cached, clash


def docx_text(path):
    import docx
    d = docx.Document(path)
    parts = [para.text for para in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append('\t'.join(c.text.strip() for c in row.cells))
    return '\n'.join(x for x in parts if x.strip())


def main():
    cli_help.answer_if_help(__doc__)
    write = '--write' in sys.argv
    todo, refused, cached, clash = sources()
    kinds = {}
    for _p, parsed, tool in todo:
        k = (parsed['kind'], tool)
        kinds[k] = kinds.get(k, 0) + 1
    print(f'to_extract={len(todo)} {dict(kinds)} | already cached={cached} '
          f'| refused (the index cannot name it)={len(refused)} '
          f'| cache-name clashes={len(clash)} | write={write}')
    for r in refused:
        print('   REFUSED', r)
    for c in clash:
        print('   CLASH', c)
    if refused or clash:
        print('   -> run: python 工作_si_main/normalize_names.py --dirs '
               '<folder> --apply')
    if not write:
        for path, parsed, tool in todo[:40]:
            print(f"   {os.path.relpath(path, COF).replace(os.sep, '/'):58} -> "
                  f"{os.path.relpath(OUT_BY_KIND[parsed['kind']], COF).replace(os.sep, '/')}/"
                  f"{parsed['cache']}")
        print('(dry run - nothing written)')
        return
    done = small = err = 0
    for path, parsed, tool in todo:
        out_dir = OUT_BY_KIND[parsed['kind']]
        os.makedirs(out_dir, exist_ok=True)
        dst = os.path.join(out_dir, parsed['cache'])
        if tool == 'docx':
            try:
                text = docx_text(path)
                with open(dst, 'w', encoding='utf-8') as f:
                    f.write(text)
                n = len(text)
            except Exception as exc:
                print(f'  ERR {parsed["doi"]} {type(exc).__name__}: {exc}', flush=True)
                err += 1
                continue
        else:
            try:
                n = extract(path, dst)
            except Exception as exc:
                print(f'  ERR {parsed["doi"]} {type(exc).__name__}: {exc}', flush=True)
                err += 1
                os.path.exists(dst) and os.remove(dst)
                continue
        if n < MIN_BYTES:
            small += 1
            # The cache this run just wrote is not corpus content, it is this run's
            # own output, and an empty one is worse than none: `repo_lint.py` has to
            # report it as evidence that vanished, and every reader of the index
            # counts it as "this DOI has text". On 2026-10-30 one was written for
            # `smll.202070042`, landed in the repo, and was re-made by the next run
            # after `retire_caches.py` had taken it away. The document is not the
            # problem and is left alone - it is 21 MB of one page with 0 characters
            # and 1 image, a scan with no text layer, which is what this branch
            # actually means. Print the size of the source so the two readings
            # ("empty scan" / "broken extractor") are told apart on the spot.
            try:
                src_size = os.path.getsize(path)
            except OSError:
                src_size = -1
            print(f'  small {parsed["doi"]} {n} from a {src_size} B document - '
                  f'cache removed', flush=True)
            try:
                os.remove(dst)
            except OSError as exc:
                print(f'  STILL ON DISK {dst} ({exc}) - retire it with '
                      f'retire_caches.py', flush=True)
        else:
            done += 1
            print(f'  ok {os.path.basename(dst)} {n}', flush=True)
    print(f'extracted={done} too_small={small} errors={err}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
