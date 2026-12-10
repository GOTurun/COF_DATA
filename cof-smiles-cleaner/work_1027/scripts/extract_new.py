# -*- coding: utf-8 -*-
"""Extract text for the 23 newly downloaded items into 工作_si_main/text/."""
import glob
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(ROOT, 'pdf')
TXT_DIR = os.path.join(ROOT, 'text')
GS = r'C:\Program Files\gs\gs10.04.0\bin\gswin64c.exe'
os.makedirs(TXT_DIR, exist_ok=True)


def gs_extract(pdf, txt):
    cmd = [GS, '-q', '-dNOPAUSE', '-dBATCH', '-dSAFER',
           '-sDEVICE=txtwrite', '-o', txt, pdf]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    return r.returncode == 0 and os.path.exists(txt) and os.path.getsize(txt) > 200


def docx_extract(path, txt):
    import docx
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append('\t'.join(c.text.strip() for c in row.cells))
    text = '\n'.join(x for x in parts if x.strip())
    with open(txt, 'w', encoding='utf-8') as f:
        f.write(text)
    return len(text) > 200


for path in sorted(glob.glob(os.path.join(PDF_DIR, '*'))):
    base, ext = os.path.splitext(os.path.basename(path))
    ext = ext.lower()
    if ext not in ('.pdf', '.docx'):
        continue
    txt = os.path.join(TXT_DIR, base + '.txt')
    if os.path.exists(txt) and os.path.getsize(txt) > 200:
        print('SKIP', base)
        continue
    ok = False
    if ext == '.pdf':
        try:
            ok = gs_extract(path, txt)
        except Exception as e:
            print('GS FAIL', base, e)
    else:
        try:
            ok = docx_extract(path, txt)
        except Exception as e:
            print('DOCX FAIL', base, e)
    size = os.path.getsize(txt) if os.path.exists(txt) else 0
    print(('OK   ' if ok else 'FAIL '), base, size)
