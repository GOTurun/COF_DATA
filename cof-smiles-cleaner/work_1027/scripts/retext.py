# -*- coding: utf-8 -*-
"""Re-extract PDF text with PyMuPDF block order (fixes two-column merges)."""
import glob
import os
import sys

import pymupdf

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF'
PDF = os.path.join(ROOT, '工作_si_main', 'pdf')
OUT = os.path.join(ROOT, '工作_si_main', 'text')

only = sys.argv[1:] or None

for p in sorted(glob.glob(os.path.join(PDF, '*.pdf'))):
    base = os.path.basename(p)[:-4]
    if only and base not in only:
        continue
    dst = os.path.join(OUT, base + '_mu.txt')
    if os.path.exists(dst) and os.path.getsize(dst) > 200:
        print('skip', base)
        continue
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
        print(f'{base}: {len(out)} chars')
    except Exception as e:
        print('FAIL', base, e)
