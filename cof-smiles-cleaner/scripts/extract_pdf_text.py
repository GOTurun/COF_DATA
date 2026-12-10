# -*- coding: utf-8 -*-
"""extract_pdf_text.py - pull plain text out of downloaded PDFs so agents
can read them as text (the current model relay rejects image/PDF input).

Uses Ghostscript's txtwrite device (already installed on this machine at
c:\\Program Files\\gs\\gs10.04.0\\bin\\gswin64c.exe); falls back to
pdfminer.six if gs is missing. Writes papers/<name>.txt next to each PDF."""
import glob
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

GS = r'C:\Program Files\gs\gs10.04.0\bin\gswin64c.exe'


def gs_extract(pdf, txt):
    cmd = [GS, '-q', '-dNOPAUSE', '-dBATCH', '-dSAFER',
           '-sDEVICE=txtwrite', '-o', txt, pdf]
    r = subprocess.run(cmd, capture_output=True, timeout=300)
    return r.returncode == 0 and os.path.getsize(txt) > 100


def miner_extract(pdf, txt):
    from pdfminer.high_level import extract_text
    text = extract_text(pdf)
    with open(txt, 'w', encoding='utf-8') as f:
        f.write(text)
    return len(text) > 100


for pdf in sorted(glob.glob('papers/*.pdf')):
    txt = pdf[:-4] + '.txt'
    if os.path.exists(txt):
        print('SKIP (exists) %s' % os.path.basename(txt))
        continue
    ok = False
    if os.path.exists(GS):
        try:
            ok = gs_extract(pdf, txt)
            how = 'ghostscript'
        except Exception as e:
            print('gs fail %s: %s' % (pdf, e))
    if not ok:
        try:
            ok = miner_extract(pdf, txt)
            how = 'pdfminer'
        except ImportError:
            print('NEED pip install pdfminer.six (and no Ghostscript)')
            break
        except Exception as e:
            print('miner fail %s: %s' % (pdf, e))
    if ok:
        with open(txt, encoding='utf-8', errors='replace') as f:
            n = len(f.read())
        print('OK %-50s %6.1f kB (%s)'
              % (os.path.basename(pdf), n / 1024, how))
    else:
        print('FAIL %s' % pdf)
