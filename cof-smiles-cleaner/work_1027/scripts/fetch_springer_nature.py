"""Download SI for Nature (10.1038) and Springer (10.1007) DOIs via the
media.springernature.com / static-content.springer.com ESM links."""
import json, re, sys, os, time
from curl_cffi import requests as cr

QUEUE = '数据文件/_si_queue_20261027.json'
OUT = '工作_si_main/pdf'
PAGE = {'10.1038': 'https://www.nature.com/articles/{}',
        '10.1007': 'https://link.springer.com/article/{}'}
ESM = re.compile(r'https://(?:media\.springernature\.com/original/springer-static/esm|static-content\.springer\.com/esm)/[^"\'\s<>]+')

os.makedirs(OUT, exist_ok=True)


def stem(doi):
    return doi.replace('/', '_')


def main(prefixes):
    q = json.load(open(QUEUE, encoding='utf-8'))
    todo = [e['doi'] for e in q if e['prefix'] in prefixes and e['need_si']]
    print(f'{len(todo)} DOIs', flush=True)
    got, nodl, nodoc = [], [], []
    for doi in todo:
        dst = os.path.join(OUT, stem(doi) + '_SI.pdf')
        if os.path.exists(dst) and os.path.getsize(dst) > 20000:
            print(f'  skip {doi} (exists)', flush=True)
            got.append(doi)
            continue
        url = PAGE[doi.split('/')[0]].format(doi.split('/', 1)[1])
        try:
            r = cr.get(url, impersonate='chrome', timeout=45)
        except Exception as e:
            print(f'  PAGE-ERR {doi} {type(e).__name__}', flush=True)
            nodl.append(doi)
            continue
        if r.status_code != 200:
            print(f'  PAGE-{r.status_code} {doi}', flush=True)
            nodl.append(doi)
            continue
        links = []
        for m in ESM.finditer(r.text):
            u = m.group(0).replace('&amp;', '&')
            if u not in links:
                links.append(u)
        if not links:
            print(f'  no-esm {doi}', flush=True)
            nodl.append(doi)
            continue
        pdfs = [u for u in links if u.lower().endswith('.pdf')]
        pick = pdfs or links
        saved = 0
        for i, u in enumerate(pick[:3]):
            name = dst if i == 0 else dst.replace('_SI.pdf', f'_SI{i}.pdf')
            try:
                rr = cr.get(u, impersonate='chrome', timeout=90)
            except Exception as e:
                print(f'  DL-ERR {doi} {type(e).__name__}', flush=True)
                continue
            if rr.status_code == 200 and rr.content[:4] == b'%PDF':
                open(name, 'wb').write(rr.content)
                saved += 1
                print(f'  ok {doi} {os.path.basename(name)} {len(rr.content)//1024}KB', flush=True)
            else:
                ext = u.rsplit('.', 1)[-1]
                print(f'  dl-{rr.status_code} {doi} not-pdf ({ext}, {len(rr.content)}B)', flush=True)
        if saved:
            got.append(doi)
        else:
            nodoc.append((doi, links))
        time.sleep(0.6)
    print(f'\ndownloaded {len(got)} | failed {len(nodl)+len(nodoc)}', flush=True)
    for doi, links in nodoc:
        print('  non-pdf only:', doi, links[:2], flush=True)
    for doi in nodl:
        print('  no link:', doi, flush=True)


if __name__ == '__main__':
    main(set(sys.argv[1:] or ['10.1038', '10.1007']))
