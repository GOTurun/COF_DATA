# -*- coding: utf-8 -*-
"""Re-extract PDF text with PyMuPDF block order (fixes two-column merges).

Writes the cache next to the naming scheme in cofnames.py, so the output says
which document it came from:

    10.1039_c3ce41091a__main.pdf  ->  10.1039_c3ce41091a__main__mu.txt
    10.1039_c3ce41091a__SI.pdf    ->  10.1039_c3ce41091a__SI__mu.txt

An SI dump therefore cannot be mistaken for the article's, which is how this
script's old `<name>_mu.txt` output used to poison the audit matcher.
"""
import glob
import os
import sys

import pymupdf

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cofnames as C  # noqa: E402
import textindex as T  # noqa: E402

import cli_help  # noqa: E402  (--help answers, never jobs)

ROOT = os.path.dirname(HERE)
PDF = os.path.join(ROOT, '工作_si_main', 'pdf')
OUT = os.path.join(ROOT, '工作_si_main', 'text')

cli_help.answer_if_help(__doc__)
only = sys.argv[1:] or None


def target(fn):
    """(cache path for this PDF, kind) under the cofnames scheme.

    The kind is in the file name; if it somehow is not, this script reads the
    article, so the article is the default. `OUT` is a mixed folder, so a cache
    that already exists anywhere in the corpus is reused instead of writing a
    second dump of the same document next to it.
    """
    p = C.parse_name(fn)
    kind = p['kind'] or C.MAIN
    name = C.build(p['doi'], kind, part=p['part'], tool='mu', ext='.txt')
    return p, kind, name


for p in sorted(glob.glob(os.path.join(PDF, '*.pdf'))):
    fn = os.path.basename(p)
    base = fn[:-4]
    if only and base not in only:
        continue
    parsed, kind, name = target(fn)
    cached = [q for q in T.texts(parsed['doi'], kind)
              if os.path.basename(q) == name]
    if cached:
        print('skip', base, '->', os.path.relpath(cached[0], ROOT))
        continue
    dst = os.path.join(OUT, name)
    try:
        doc = pymupdf.open(p)
        parts = []
        for page in doc:
            parts.append(page.get_text('blocks'))
        txt = []
        for blocks in parts:
            for b in blocks:
                s = (b[4] or '').strip()
                if s:
                    txt.append(s)
        out = '\n\n'.join(txt)
        open(dst, 'w', encoding='utf-8').write(out)
        print(f'{base}: {len(out)} chars -> {os.path.basename(dst)}')
    except Exception as e:
        print('FAIL', base, e)
