"""Download Elsevier SI (mmcN.<ext>) straight from ars.els-cdn.com using the
PII that Crossref exposes as alternative-id. No entitlement needed.

Files land as `<doi>__SI.<ext>` / `<doi>__SI-2.<ext>` (cofnames.py), so an SI
never sits in the article folder under a name that hides what it is."""
import json, os, sys, time
from curl_cffi import requests as cr
import cli_help  # noqa: E402  (--help answers, never jobs)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cofnames as C

QUEUE = os.environ.get('SI_QUEUE') or '数据文件/_si_queue_20261027.json'
OUT = '工作_si_main/pdf'
MAN = '数据文件/_elsevier_si_manifest.json'
EXTS = ['pdf', 'docx', 'zip', 'doc', 'xlsx', 'pptx']

os.makedirs(OUT, exist_ok=True)


def pii(doi):
    r = cr.get('https://api.crossref.org/works/' + doi, impersonate='chrome', timeout=30,
               headers={'User-Agent': 'cof-audit/1.0 (mailto:research@example.org)'})
    if r.status_code != 200:
        return None
    for a in r.json()['message'].get('alternative-id', []):
        if a.startswith('S'):
            return a
    return None


def main():
    cli_help.answer_if_help(__doc__)
    q = json.load(open(QUEUE, encoding='utf-8'))
    todo = [e['doi'] for e in q if e['prefix'] == '10.1016' and e['need_si']]
    man = json.load(open(MAN, encoding='utf-8')) if os.path.exists(MAN) else {}
    ok = bad = 0
    for doi in todo:
        if man.get(doi, {}).get('files'):
            print(f'  skip {doi}', flush=True)
            continue
        p = pii(doi)
        if not p:
            print(f'  no-PII {doi}', flush=True)
            man[doi] = {'error': 'no PII'}
            bad += 1
            continue
        files = []
        for n in range(1, 7):
            for ext in EXTS:
                u = f'https://ars.els-cdn.com/content/image/1-s2.0-{p}-mmc{n}.{ext}'
                try:
                    r = cr.get(u, impersonate='chrome', timeout=180)
                except Exception:
                    continue
                if r.status_code == 200 and len(r.content) > 3000:
                    dst = os.path.join(OUT, C.si_filename(doi, n, ext))
                    open(dst, 'wb').write(r.content)
                    files.append({'url': u, 'file': os.path.basename(dst), 'bytes': len(r.content)})
                    print(f'  ok {doi} mmc{n}.{ext} {len(r.content)//1024}KB', flush=True)
                    break
        man[doi] = {'pii': p, 'files': files} if files else {'pii': p, 'error': 'no mmc found'}
        ok += bool(files)
        bad += (not files)
        json.dump(man, open(MAN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        time.sleep(0.8)
    print(f'\ndone ok={ok} bad={bad}', flush=True)
    for d, v in man.items():
        if not v.get('files'):
            print('  miss', d, v.get('error'), v.get('pii'), flush=True)


if __name__ == '__main__':
    main()
