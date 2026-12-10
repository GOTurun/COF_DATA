"""Download SI for Nature (10.1038) and Springer (10.1007) DOIs via the
media.springernature.com / static-content.springer.com ESM links.

The ESM URL says nothing about which article a file belongs to, so every
download is written under the DOI with its kind in the name
(`<doi>__SI.pdf`, `<doi>__SI-2.pdf`) - see cofnames.py."""
import json, re, sys, os, time
from curl_cffi import requests as cr
import cli_help  # noqa: E402  (--help answers, never jobs)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cofnames as C
import textindex as T

QUEUE = os.environ.get('SI_QUEUE') or '数据文件/_si_queue_20261027.json'
OUT = '工作_si_main/pdf'
PAGE = {'10.1038': 'https://www.nature.com/articles/{}',
        '10.1007': 'https://link.springer.com/article/{}'}
ESM = re.compile(r'https://(?:media\.springernature\.com/original/springer-static/esm|static-content\.springer\.com/esm)/[^"\'\s<>]+')

os.makedirs(OUT, exist_ok=True)


def main(prefixes):
    cli_help.answer_if_help(__doc__)
    q = json.load(open(QUEUE, encoding='utf-8'))
    todo = [e['doi'] for e in q if e['prefix'] in prefixes and e['need_si']]
    print(f'{len(todo)} DOIs', flush=True)
    got, nodl, nodoc = [], [], []
    for doi in todo:
        # anything already held for this DOI, whichever folder it lives in and
        # under which spelling - textindex reads the kind straight off the name
        if any(os.path.getsize(p) > 20000 for p in T.pdfs(doi, T.SI)):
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
            # the extension comes from the URL, not from a constant: Nature ships
            # SI as docx/zip as often as pdf, and a docx written as `.pdf` cannot be
            # opened by the extractor that reads the suffix out of the name
            ext = (u.rsplit('.', 1)[-1] or 'pdf').split('?')[0].lower()[:5]
            name = os.path.join(OUT, C.si_filename(doi, i + 1, ext))
            try:
                rr = cr.get(u, impersonate='chrome', timeout=90)
            except Exception as e:
                print(f'  DL-ERR {doi} {type(e).__name__}', flush=True)
                continue
            got = C.magic_bytes(rr.content)
            if rr.status_code == 200 and got and len(rr.content) >= 10240:
                open(name, 'wb').write(rr.content)
                saved += 1
                print(f'  ok {doi} {os.path.basename(name)} {len(rr.content)//1024}KB', flush=True)
            else:
                print(f'  dl-{rr.status_code} {doi} not-a-document '
                      f'({ext}, {len(rr.content)}B)', flush=True)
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
