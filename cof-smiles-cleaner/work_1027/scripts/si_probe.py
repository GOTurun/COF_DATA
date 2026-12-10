# -*- coding: utf-8 -*-
"""Probe a downloaded SI batch for the conditions the DB still lacks.

For every SI file under `SI_DIR` (default 工作_si_main/si_20261027b/SI_downloads)
whose DOI is in 数据文件/_si_queue_20261027.json, take the rows the body pass
could not settle (none / review / fix / defer / conflict) and run the same
evidence matcher over the SI text.  Text is cached under 工作_si_main/text_si
so a later SI-quality write can reuse it without re-parsing the PDFs.

No database writes; output is `SI_OUT` (default 数据文件/_si_probe_20261028.json).
"""
import json
import os
import re
import sys
import zipfile

import pymupdf

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
from audit_body_candidates import audit_row, clean  # noqa: E402

SI = os.environ.get('SI_DIR') or os.path.join(ROOT, '工作_si_main', 'si_20261027b', 'SI_downloads')
TXT = os.path.join(ROOT, '工作_si_main', 'text_si')
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
QUEUE = os.path.join(ROOT, '数据文件', '_si_queue_20261027.json')
CAND = os.path.join(ROOT, '数据文件', '_audit_body_candidates.json')
OUT = os.environ.get('SI_OUT') or os.path.join(ROOT, '数据文件', '_si_probe_20261028.json')

OPEN_STATUSES = ('none', 'review', 'fix', 'defer', 'conflict')


def doi_of(fname):
    base = fname.rsplit('.', 1)[0]
    m = re.match(r'^(\d+\.\d+_[A-Za-z0-9.]+?)(?:_SI\d*)?(?:_[A-Za-z0-9]+)?$', base)
    return m.group(1).replace('_', '/') if m else None


def pdf_text(path):
    doc = pymupdf.open(path)
    try:
        chunks = []
        for page in doc:
            for block in page.get_text('blocks'):
                chunks.append(block[4])
        return clean('\n'.join(chunks))
    finally:
        doc.close()


def docx_text(path):
    try:
        import docx
    except ImportError:
        with zipfile.ZipFile(path) as z:
            xml = z.read('word/document.xml').decode('utf-8', 'ignore')
        xml = re.sub(r'</w:p>', '\n', xml)
        return clean(re.sub(r'<[^>]+>', ' ', xml))
    d = docx.Document(path)
    return clean('\n'.join(p.text for p in d.paragraphs))


def main():
    os.makedirs(TXT, exist_ok=True)
    db = json.load(open(DB, encoding='utf-8'))
    queue = {e['doi']: e for e in json.load(open(QUEUE, encoding='utf-8'))}
    cand = json.load(open(CAND, encoding='utf-8'))

    files = sorted(f for f in os.listdir(SI) if f[0].isdigit())
    by_doi = {}
    for f in files:
        d = doi_of(f)
        if d:
            by_doi.setdefault(d, []).append(f)

    result, stats = {}, {'pdf': 0, 'docx': 0, 'zip_only': 0, 'rows_seen': 0}
    for doi, flist in sorted(by_doi.items()):
        entry = queue.get(doi)
        if not entry:
            continue
        todo = [r for r in entry['rows']
                if cand.get(str(r), {}).get('status') in OPEN_STATUSES]
        if not todo:
            continue
        text, kind = '', None
        for f in flist:
            low = f.lower()
            if low.endswith('.pdf'):
                cached = os.path.join(TXT, f[:-4] + '_mu.txt')
                if os.path.exists(cached) and os.path.getsize(cached) > 200:
                    text = open(cached, encoding='utf-8').read()
                else:
                    try:
                        text = pdf_text(os.path.join(SI, f))
                    except Exception as exc:
                        print('pdf fail', f, exc)
                        continue
                    open(cached, 'w', encoding='utf-8').write(text)
                kind = 'pdf'
                break
            if low.endswith('.zip'):
                # Wiley ships its SI as an OOXML document with a .zip extension;
                # a real archive (RSC CONTCOR bundles) has no word/document.xml.
                try:
                    with zipfile.ZipFile(os.path.join(SI, f)) as z:
                        if 'word/document.xml' not in z.namelist():
                            continue
                except zipfile.BadZipFile:
                    continue
                cached = os.path.join(TXT, f[:-4] + '_docx_mu.txt')
                if os.path.exists(cached) and os.path.getsize(cached) > 200:
                    text = open(cached, encoding='utf-8').read()
                else:
                    text = docx_text(os.path.join(SI, f))
                    open(cached, 'w', encoding='utf-8').write(text)
                kind = 'docx'
                break
            if low.endswith('.docx'):
                cached = os.path.join(TXT, f[:-5] + '_mu.txt')
                if os.path.exists(cached) and os.path.getsize(cached) > 200:
                    text = open(cached, encoding='utf-8').read()
                else:
                    text = docx_text(os.path.join(SI, f))
                    open(cached, 'w', encoding='utf-8').write(text)
                kind = 'docx'
                break
        if not text and all(f.lower().endswith('.zip') for f in flist):
            stats['zip_only'] += 1
            continue
        if not text:
            continue
        stats[kind] += 1
        for idx in todo:
            row = db[idx]
            hit = audit_row(row, text)
            stats['rows_seen'] += 1
            rec = {'doi': doi, 'si': flist[0], 'body_status': cand[str(idx)]['status'],
                   'si_status': (hit or {}).get('status'),
                   'cof_name': row.get('cof_name')}
            if hit:
                rec['quote'] = hit.get('quote', '')[:1200]
                rec['hits'] = hit.get('cond_hits')
                rec['ligand_hits'] = hit.get('ligand_hits')
                rec['section'] = hit.get('section')
            result[str(idx)] = rec
    json.dump(result, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    from collections import Counter
    print('files:', len(files), 'dois:', len(by_doi), stats)
    print('rows probed:', stats['rows_seen'])
    print('si_status:', Counter(v.get('si_status') for v in result.values()).most_common())
    up = [(k, v['body_status'], v['si_status'], v['cof_name'], v['doi'])
          for k, v in result.items() if v.get('si_status') in ('auto', 'fix', 'review')]
    print('rows with SI evidence:', len(up))
    for line in up[:15]:
        print('  ', line)


if __name__ == '__main__':
    main()
