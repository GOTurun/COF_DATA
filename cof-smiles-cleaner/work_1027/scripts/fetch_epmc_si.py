"""Pull supplementary files for queue DOIs straight from Europe PMC
(/PMCxxxx/supplementaryFiles returns a zip). Open-access subset only."""
import json, os, io, zipfile, time
from curl_cffi import requests as cr

LOOKUP = '数据文件/_epmc_lookup.json'
OUT = '工作_si_main/pdf'
MAN = '数据文件/_epmc_si_manifest.json'
os.makedirs(OUT, exist_ok=True)

import sys
sys.stdout.reconfigure(encoding='utf-8')


def main():
    lk = json.load(open(LOOKUP, encoding='utf-8'))
    todo = {d: v['pmcid'] for d, v in lk.items() if v.get('supp') == 'Y' and v.get('pmcid')}
    man = json.load(open(MAN, encoding='utf-8')) if os.path.exists(MAN) else {}
    ok = bad = 0
    for doi, pmc in sorted(todo.items()):
        if man.get(doi, {}).get('files'):
            continue
        u = f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/supplementaryFiles'
        try:
            r = cr.get(u, impersonate='chrome', timeout=120)
        except Exception as e:
            print(f'  ERR {doi} {type(e).__name__}', flush=True)
            bad += 1
            continue
        if r.status_code != 200 or r.content[:2] != b'PK':
            print(f'  zip-{r.status_code} {doi}', flush=True)
            man[doi] = {'pmcid': pmc, 'error': f'http {r.status_code}'}
            bad += 1
            continue
        stem = doi.replace('/', '_')
        files = []
        try:
            z = zipfile.ZipFile(io.BytesIO(r.content))
        except Exception as e:
            print(f'  bad-zip {doi} {type(e).__name__}', flush=True)
            bad += 1
            continue
        n = 0
        for info in z.infolist():
            if info.is_dir():
                continue
            name = os.path.basename(info.filename)
            low = name.lower()
            ext = low.rsplit('.', 1)[-1] if '.' in low else ''
            if ext not in ('pdf', 'docx', 'doc'):
                continue
            n += 1
            dst = os.path.join(OUT, f'{stem}_SI' + ('' if n == 1 else f'_{n}') + '.' + ext)
            open(dst, 'wb').write(z.read(info))
            files.append({'zip_name': name, 'file': os.path.basename(dst), 'bytes': info.file_size})
        man[doi] = {'pmcid': pmc, 'files': files} if files else {'pmcid': pmc, 'error': 'no doc in zip'}
        print(f'  {"ok" if files else "empty"} {doi} {len(files)} file(s)', flush=True)
        ok += bool(files)
        bad += (not files)
        json.dump(man, open(MAN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        time.sleep(0.5)
    print(f'\ndone ok={ok} bad={bad}', flush=True)


if __name__ == '__main__':
    main()
