"""Rebuild SI/body coverage flags for the audit queue by scanning disk."""
import json, glob, os, collections

QUEUE = '数据文件/_si_queue_20261027.json'
DIRS = ['工作_si_main/pdf', '工作_si_main/si_20261027b/SI_downloads',
        '工作_1022_1/si', '_repo/cof-smiles-cleaner/papers']


def scan():
    files = []
    for d in DIRS:
        paths = list(glob.glob(os.path.join(d, '*')))
        for p in list(paths):
            paths.extend(glob.glob(os.path.join(p, '*')))   # one level of DOI dirs
        for p in paths:
            if os.path.isdir(p):
                continue
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            if sz < 20000:
                continue
            try:
                with open(p, 'rb') as f:
                    h = f.read(4)
            except OSError:
                continue
            if h[:4] == b'%PDF' or h[:2] == b'PK' or h == b'\xd0\xcf\x11\xe0':
                files.append((os.path.basename(p).lower(), p))
    return files


def main():
    q = json.load(open(QUEUE, encoding='utf-8'))
    files = scan()
    for e in q:
        st = e['doi'].replace('/', '_').lower()
        si = [p for n, p in files if n.startswith(st) and ('_si' in n or n.endswith('.docx') or n.endswith('.zip'))]
        body = [p for n, p in files if n.startswith(st) and '_si' not in n and n.endswith('.pdf')]
        e['has_body2'] = bool(body)
        e['has_si2'] = bool(si)
    json.dump(q, open(QUEUE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    tot = len(q)
    both = sum(1 for e in q if e['has_body2'] and e['has_si2'])
    si_only = sum(1 for e in q if e['has_si2'] and not e['has_body2'])
    body_only = sum(1 for e in q if e['has_body2'] and not e['has_si2'])
    neither = sum(1 for e in q if not e['has_body2'] and not e['has_si2'])
    print(f'queue {tot} | body+SI {both} | SI only {si_only} | body only {body_only} | neither {neither}')
    need = [e for e in q if not e['has_si2']]
    print('still no SI:', len(need))
    print('  by publisher:', dict(collections.Counter(e['prefix'] for e in need).most_common()))
    nrows = lambda e: len(e['rows']) if isinstance(e['rows'], list) else int(e['rows'])
    rows = sum(nrows(e) for e in q)
    rows_ok = sum(nrows(e) for e in q if e['has_si2'])
    rows_body = sum(nrows(e) for e in q if e['has_body2'])
    print(f'rows covered by a downloaded SI: {rows_ok} / {rows}')
    print(f'rows with a body on disk: {rows_body} / {rows}')
    print('neither sample:', [e['doi'] for e in q if not e['has_body2'] and not e['has_si2']])


if __name__ == '__main__':
    main()
