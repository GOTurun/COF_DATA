"""Re-extract body text with PyMuPDF (column-aware) for the audit queue."""
import glob
import json
import os
import re
import sys

import pymupdf

QUEUE = '数据文件/_si_queue_20261027.json'
SRC = '_repo/cof-smiles-cleaner/papers'
OUT = '工作_si_main/text_body'
LIG = {'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬀ': 'ff', 'ﬃ': 'ffi', 'ﬄ': 'ffl', 'ﬅ': 'ft', 'ﬆ': 'st'}


def clean(text):
    for k, v in LIG.items():
        text = text.replace(k, v)
    text = text.replace('\u2019', "'").replace('\u2013', '-').replace('\u2014', '--')
    text = re.sub(r'-\n(?=[a-z])', '', text)
    return text


def extract(pdf, dst):
    doc = pymupdf.open(pdf)
    blocks = []
    for page in doc:
        for b in page.get_text('blocks'):
            s = (b[4] or '').strip()
            if s:
                blocks.append(s)
    doc.close()
    text = clean('\n\n'.join(blocks))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(text)
    return len(text)


def main():
    q = json.load(open(QUEUE, encoding='utf-8'))
    todo = [e['doi'] for e in q if e.get('has_body2')]
    done = skip = fail = 0
    for doi in todo:
        stem = doi.replace('/', '_')
        dst = os.path.join(OUT, stem + '_mu.txt')
        if os.path.exists(dst) and os.path.getsize(dst) > 20000:
            skip += 1
            continue
        hits = [p for p in glob.glob(os.path.join(SRC, stem + '.pdf'))]
        if not hits:
            hits = [p for p in glob.glob(os.path.join(SRC, '*.pdf'))
                    if os.path.basename(p).lower().startswith(stem.lower())]
        if not hits:
            print(f'  no pdf {doi}', flush=True)
            fail += 1
            continue
        try:
            n = extract(hits[0], dst)
            print(f'  ok {doi} {n}', flush=True)
            done += 1
        except Exception as exc:
            print(f'  ERR {doi} {type(exc).__name__}: {exc}', flush=True)
            fail += 1
    print(f'extracted={done} skipped={skip} failed={fail}', flush=True)


if __name__ == '__main__':
    main()
