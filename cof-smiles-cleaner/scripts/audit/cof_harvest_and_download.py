# -*- coding: utf-8 -*-
"""OpenAlex-refresh driver for the COF provenance DB (agent-callable / cron-safe).

Behaviour each run:
  1. Test whether the OpenAlex API is reachable (it intermittently 429-throttles).
  2. If reachable: resume the append-safe 10-year COF harvest (titles+abstracts+DOIs).
  3. Then build a download list of COF papers that are (a) in the harvest, (b) not yet
     body-cached, (c) an entitled-fetchable publisher (Wiley/ACS/Springer/Nature), and
     fetch their bodies through the PolyU EZproxy entitled session.
  4. If OpenAlex is unreachable, no-op cleanly (so the cron stays cheap until it recovers).

Credentials (POLYU_ID / POLYU_PW) are read from the environment ONLY and never written;
if absent, the entitled fetch relies on the persistent Chrome profile staying signed in.
"""
import os, re, json, glob, subprocess, sys, time, unicodedata

HARVEST = "工作_si_main/cof_abstract_harvest.py"
A2BODY = "工作_si_main/cof_a2_body.py"
HARV = "数据文件/_cof_harvest.jsonl"
NEED = "数据文件/_cron_dl_need.json"
MANIFEST = "数据文件/_cron_dl_body.json"
def core(s): return re.sub(r'[^A-Za-z0-9]', '', unicodedata.normalize('NFKC', s or '')).lower()
def slug(d): return d.replace('/', '_').replace(':', '')

def openalex_ok():
    import urllib.request, urllib.parse
    u = "https://api.openalex.org/works?filter=publication_year:2024,title_and_abstract.search:covalent%20organic%20framework&per-page=1&select=doi"
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "cof-audit/1.0 (mailto:zh447@polyu.edu.hk)"})
        urllib.request.urlopen(req, timeout=25)
        return True
    except Exception as e:
        print("openalex_unreachable:", repr(e)[:60]); return False

def body_cached(doi):
    s = slug(doi)
    return bool(glob.glob(r'工作_si_main/text_body/%s__main*' % s) + glob.glob(r'_repo/cof-smiles-cleaner/paper_text/**/%s__main*' % s, recursive=True))

def run_harvest():
    print("== resuming OpenAlex harvest 2016-2026 ==")
    subprocess.run([sys.executable, HARVEST, "--years", "2016-2026", "--out", HARV, "--per-page", "200", "--sleep", "1.5"])

def build_download_need():
    if not os.path.exists(HARV):
        return 0
    # COF synthesis papers from the harvest that are uncached + fetchable publisher
    rows = json.load(open("数据文件/cof_data_smiles_dois.json", encoding="utf-8"))
    noidx = set(core(re.sub(r'(?i)\s*\(.*?\)', '', (r.get('cof_name') or '')).strip())
                for r in rows if not r.get('paper_doi'))
    need = {'Wiley': [], 'ACS': [], 'Springer': []}
    seen = set(); total = 0
    for ln in open(HARV, encoding='utf-8'):
        try: w = json.loads(ln)
        except Exception: continue
        doi = (w.get('doi') or '').lower().strip()
        if not doi.startswith('10.') or doi in seen: continue
        title = w.get('title') or ''
        # only 'synthesis'-ish COF papers
        if not re.search(r'covalent organic|COF', title, re.I): continue
        if not re.search(r'synthes|fabricat|prepar|construct|self-assembl|grow', title, re.I): continue
        seen.add(doi)
        if body_cached(doi): continue
        if doi.startswith('10.1002/'): need['Wiley'].append({'doi': doi}); total += 1
        elif doi.startswith('10.1021/'): need['ACS'].append({'doi': doi}); total += 1
        elif doi.startswith('10.1007/'): need['Springer'].append({'doi': doi}); total += 1
        if total >= 120: break     # bounded per run to keep the cron cheap
    json.dump(need, open(NEED, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print("download need:", {k: len(v) for k, v in need.items()})
    return total

def run_download():
    if not os.path.exists(NEED) or sum(len(v) for v in json.load(open(NEED, encoding='utf-8')).values()) == 0:
        print("nothing to download"); return
    print("== fetching bodies via PolyU entitled session ==")
    subprocess.run([sys.executable, A2BODY, "--need", NEED, "--manifest", MANIFEST])

if __name__ == "__main__":
    print("verdict_cron_refresh: start", time.strftime("%F %T"))
    if not openalex_ok():
        print("OpenAlex not reachable yet -> skipping this run (no-op)."); sys.exit(0)
    run_harvest()
    n = build_download_need()
    if n: run_download()
    print("verdict_cron_refresh: done")
