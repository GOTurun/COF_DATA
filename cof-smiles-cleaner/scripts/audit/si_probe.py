# -*- coding: utf-8 -*-
"""Probe a downloaded SI batch for the conditions the DB still lacks.

For every SI file under `SI_DIR` (default 工作_si_main/si_20261027b/SI_downloads)
whose DOI is in 数据文件/_si_queue_20261027.json, take the rows the body pass
could not settle (none / review / fix / defer / conflict) and run the same
evidence matcher over the SI text.  Text is cached under 工作_si_main/text_si
so a later SI-quality write can reuse it without re-parsing the PDFs.

No database writes; output is `SI_OUT` (default 数据文件/_si_probe_20261028.json).

Corpus mode (`SI_DOIS=<doi>[,<doi>...]`) skips the folder and the queue and reads
the SI straight out of the caches `textindex` indexes, scoring every row that
carries that DOI and is not yet synthesis-verified. Use it after a relabel: the
rename is what makes a DOI's SI reachable by name, and the rows behind it should
be re-scored in the same sitting rather than waiting for a download folder that
already went away.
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
import cofnames as C  # noqa: E402
import rowshape as RS  # noqa: E402
from audit_body_candidates import audit_row, clean  # noqa: E402
import cli_help  # noqa: E402  (--help answers, never jobs)

SI = os.environ.get('SI_DIR') or os.path.join(ROOT, '工作_si_main', 'si_20261027b', 'SI_downloads')
TXT = os.path.join(ROOT, '工作_si_main', 'text_si')
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
QUEUE = os.path.join(ROOT, '数据文件', '_si_queue_20261027.json')
CAND = os.path.join(ROOT, '数据文件', '_audit_body_candidates.json')
OUT = os.environ.get('SI_OUT') or os.path.join(ROOT, '数据文件', '_si_probe_20261028.json')

OPEN_STATUSES = ('none', 'review', 'fix', 'defer', 'conflict')


def doi_of(fname):
    """DOI of an SI download, from the name in cofnames.py (`<doi>__SI[-n].pdf`).

    Legacy downloads (`<doi>_SI.pdf`, `<doi>__<publisher name>.pdf`) parse too,
    so a batch fetched before the rename still resolves to its DOI.
    """
    p = C.parse_name(fname)
    stem = p['doi']
    return stem.replace('_', '/') if re.match(r'^\d{2,4}\.\d{3,5}', stem) else None


def _tool_of(ext):
    """Which extractor produced this download's text cache."""
    return 'docx' if ext in ('.zip', '.docx', '.doc') else 'mu'


def cache_name(src_fname):
    """The canonical text-cache name for one download: <doi>__SI[-n]__<tool>.txt."""
    p = C.parse_name(src_fname)
    return C.build(p['doi'], C.SI, part=p['part'], tool=_tool_of(p['ext']), ext='.txt')


def cache_reads(src_fname):
    """Every cache name this download could live under, canonical first.

    The 2026-10-28 rename moved `<doi>_SI_mu.txt` to `<doi>__SI__mu.txt` and the
    Wiley zip's `<doi>_SI_docx_mu.txt` to `<doi>__SI__docx.txt`. Reading the old
    spellings too means a folder restored from before the rename still reuses
    its extracts instead of re-parsing 170 PDFs.
    """
    p = C.parse_name(src_fname)
    stem, part, tool = p['doi'], p['part'], _tool_of(p['ext'])
    if part:
        marks = [f'_SI{part}', f'_SI-{part}']
    else:
        marks = ['_SI', '']
    tails = ['_docx_mu.txt', '_docx.txt', '_mu.txt', '.txt'] if tool == 'docx' \
        else ['_mu.txt', '.txt']
    return [cache_name(src_fname)] + [stem + m + t for m in marks for t in tails]


def cached_text(src_fname):
    """Path of an existing cache for this download, or where it should go."""
    for cand in cache_reads(src_fname):
        fp = os.path.join(TXT, cand)
        if os.path.exists(fp) and os.path.getsize(fp) > 200:
            return fp
    return os.path.join(TXT, cache_name(src_fname))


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
    cli_help.answer_if_help(__doc__)
    os.makedirs(TXT, exist_ok=True)
    db = json.load(open(DB, encoding='utf-8'))

    # Corpus mode: score the rows a SI we already hold can reach, with no download
    # folder involved. `si_20261027b/SI_downloads` was built for a batch that
    # arrived as files; a relabel (`relabel_si.py`) changes what the corpus says a
    # DOI *has*, and the rows behind it must be re-scoreable from the cache alone.
    #   SI_DOIS=10.1038/s41467-020-15918-1  SI_OUT=数据文件/_si_probe_relabel_*.json
    only = [d.strip() for d in os.environ.get('SI_DOIS', '').split(',') if d.strip()]
    if only:
        import textindex as T
        print(f'corpus mode: {len(only)} DOI(s) from textindex, no folder scan')
        out = {}
        for doi in only:
            paths = T.texts(doi.replace('/', '_'), T.SI)
            if not paths:
                print(f'  {doi}: no __SI cache in the corpus')
                continue
            text = clean(open(paths[0], encoding='utf-8', errors='ignore').read())
            rows = [i for i, r in enumerate(db)
                    if r.get('paper_doi') == doi
                    and (r.get('paper_match') != 'synthesis-verified'
                         # a `synthesis-verified` row that stores no quote is not
                         # verified by anything a reviewer can re-open, so the
                         # corpus pass re-scores it instead of skipping it
                         or not RS.stores_quote(r))]
            from collections import Counter
            stat = Counter()
            for idx in rows:
                hit = audit_row(db[idx], text) or {}
                stat[hit.get('status', 'none')] += 1
                rec = {'doi': doi, 'si': os.path.basename(paths[0]),
                       'body_status': ((db[idx].get('paper_match') or 'unsourced')
                                       + ('' if RS.stores_quote(db[idx])
                                          else '/no-quote')),
                       'si_status': hit.get('status'),
                       'cof_name': db[idx].get('cof_name'),
                       'source': 'corpus-cache'}
                if hit.get('quote'):
                    rec['quote'] = hit['quote'][:1200]
                    rec['hits'] = hit.get('cond_hits')
                    rec['ligand_hits'] = hit.get('ligand_hits')
                    rec['section'] = hit.get('section')
                out[str(idx)] = rec
            print(f'  {doi}: rows {len(rows)}, si_status {dict(stat)}')
        json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('rows probed:', len(out))
        from collections import Counter as _C
        print('si_status:', _C(v.get('si_status') for v in out.values()).most_common())
        print('wrote', OUT)
        return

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
                cached = cached_text(f)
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
                cached = cached_text(f)
                if os.path.exists(cached) and os.path.getsize(cached) > 200:
                    text = open(cached, encoding='utf-8').read()
                else:
                    text = docx_text(os.path.join(SI, f))
                    open(cached, 'w', encoding='utf-8').write(text)
                kind = 'docx'
                break
            if low.endswith('.docx'):
                cached = cached_text(f)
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
