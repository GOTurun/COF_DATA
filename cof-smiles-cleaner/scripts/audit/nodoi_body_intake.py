# -*- coding: utf-8 -*-
"""Land the ARTICLE BODY of every DOI the no-DOI mention trail points at.

The provenance hunt ends, for 500-odd rows, on a pointer: a cached paper mentions
our COF name, its sentence carries `[12]`, and Crossref resolves that reference
entry to a DOI. Knowing *which* paper makes the material is worthless unless the
audit can read it - and everything in the corpus that reads a DOI answers about
**this project's** papers. For a freshly resolved trail DOI there is no fetcher
for its body:

  * `fetch_elsevier.py` / `fetch_springer_nature.py` / `fetch_epmc_si.py` take the
    queue's `need_si` flag and chase supplements (mmc / ESM / supplementaryFiles),
    never the article;
  * `locate_papers.py` does resolve bodies (Unpaywall / OpenAlex / EPMC) but its
    input is hardcoded to `数据文件/si_main_papers_todo.json`, the SI-main package's
    own 38-paper queue - feeding it trail DOIs would overwrite that line's input
    and its fixed output;
  * `nodoi_hunt.py --fetch` therefore only buys SI for the open-prefix trail DOIs.

So the body half of "obtain that paper" had no tool, and an ad-hoc curl is not a
measurement. This is that tool. Per trail DOI it answers, in this order:

  held-locally   `textindex` already indexes a body (document or cache) for the
                 DOI - downloading it again would be a second copy nobody asked
                 for;
  si-artifact    the "DOI" is a publisher SI part number (`...s001`); it is a
                 supplement, not a body - the SI fetchers own it;
  suspect-trail  Crossref's own title for the DOI has no COF context at all
                 (`10.1529/biophysj.107.114181`, `10.2139/ssrn.4437970` both came
                 out of author+year+volume agreement on a reference string). It is
                 listed with the citing row and NOT downloaded - filing a
                 biophysics paper under a COF row is the mis-filing this project
                 has been burned by;
  landed         an OPEN channel (Unpaywall best_oa_location, OpenAlex
                 locations[].pdf_url, Europe PMC render for an OA record - never a
                 mirror, never a challenge) returned bytes that pass the standing
                 intake gate: magic `%PDF`/`PK\x03\x04`/OLE and >= 10 KB. The file
                 is named by `cofnames.build(doi, main)` and re-checked with
                 `assert_canonical` before it is written, and never over an
                 existing name;
  blocked        every channel answered 404/no-location, or the bytes failed the
                 gate (an HTML landing page, a Cloudflare interstitial). The DOI
                 goes to `--blocked-out` with the per-channel reason, for the
                 manual sheet / browser line. No challenge is ever cleared here.

Identity is NOT this tool's claim - a landed name is only a name. Run
`intake_identity.py --dir 工作_si_main/pdf` over what lands; the document has to
print the DOI itself before a row may cite it.

Dry run by default; `--apply` downloads. Nothing here touches the database.

Usage:
  python 工作_si_main/nodoi_body_intake.py --list 数据文件/_nodoi_fetch_list_<date>.txt \
      --out 数据文件/_nodoi_body_intake_<date>.json --blocked-out 数据文件/_nodoi_body_blocked_<date>.json
  ... --apply                                # land the bodies into 工作_si_main/pdf
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import cofnames as C            # noqa: E402
import textindex as T           # noqa: E402
import crossref                 # noqa: E402

DATA = os.path.join(ROOT, '数据文件')
EMAIL = 'zh447@connect.hku.hk'
UA = 'cof-audit/1.0 (mailto:' + EMAIL + ')'
MAGIC = (b'%PDF', b'PK\x03\x04', b'\xd0\xcf\x11\xe0')
COF_HINT = re.compile(r'covalent organic framework|\bCOF|\bCOFs\b', re.I)


def curl(url, timeout=60):
    """Bytes from an open channel, or b'' - never a solved challenge, never a mirror."""
    try:
        r = subprocess.run(['curl', '-sL', '--max-time', str(timeout), '-A', UA, url],
                           capture_output=True)
        return r.stdout or b''
    except Exception:
        return b''


def get_json(url):
    b = curl(url)
    try:
        return json.loads(b.decode('utf-8', 'replace'))
    except Exception:
        return {}


def passes_gate(b, min_bytes):
    return bool(b) and any(b.startswith(m) for m in MAGIC) and len(b) >= min_bytes


def looks_like_html(b):
    head = (b or b'')[:400].lstrip().lower()
    return head.startswith((b'<html', b'<!doctype', b'<?xml'))


def oa_candidates(doi):
    """Open-channel body locations, cheapest-signal first."""
    out = []
    u = get_json('https://api.unpaywall.org/v2/%s?email=%s'
                 % (urllib_quote(doi), EMAIL))
    for loc in ([u.get('best_oa_location')] if u.get('best_oa_location') else []) \
            + (u.get('oa_locations') or []):
        if loc and loc.get('url_for_pdf'):
            out.append({'src': 'unpaywall', 'url': loc['url_for_pdf'],
                        'host': loc.get('host_type')})
    o = get_json('https://api.openalex.org/works/doi:' + doi)
    for loc in (o.get('locations') or []):
        if loc.get('pdf_url'):
            out.append({'src': 'openalex', 'url': loc['pdf_url'],
                        'host': ((loc.get('source') or {}).get('display_name')
                                 or loc.get('landing_page_url'))})
    e = get_json('https://www.ebi.ac.uk/europepmc/webservices/rest/search'
                 '?query=DOI%%3A%%22%s%%22&format=json&resultType=core'
                 % urllib_quote(doi))
    res = ((((e.get('hitList') or {}).get('result') or [{}])[0]).get('pmcid'))
    oa = ((((e.get('hitList') or {}).get('result') or [{}])[0])
          .get('isOpenAccess', '')).upper() == 'Y'
    if res and oa:
        out.append({'src': 'epmc', 'url': 'https://europepmc.org/articles/%s?pdf=render'
                    % res, 'host': 'Europe PMC ' + res})
    return out


def urllib_quote(s):
    import urllib.parse
    return urllib.parse.quote(s, safe='')


def classify(row, min_bytes, apply_, dest):
    doi = row['doi']
    rec = {'doi': doi, 'publisher': row.get('publisher', ''),
           'rows_pointed_at': row.get('rows_pointed_at_by_a_citation'),
           'status': None, 'channels': [], 'detail': ''}
    if re.search(r'\.s00\d$', doi):
        rec['status'] = 'si-artifact'
        rec['detail'] = 'publisher SI part DOI; the SI fetchers own it, not the body'
        return rec
    docs = [p for p in (T.pdfs(doi, C.MAIN) + T.texts(doi, C.MAIN)) if p]
    if docs:
        rec['status'] = 'held-locally'
        rec['detail'] = '; '.join(os.path.relpath(p, ROOT).replace(os.sep, '/')
                                  for p in docs[:2])
        return rec
    t, src = crossref.title(doi)
    if t and src in ('cached', 'fetched') and not COF_HINT.search(t):
        rec['status'] = 'suspect-trail'
        rec['detail'] = 'Crossref title has no COF context: %s' % t[:120]
        return rec
    for cand in oa_candidates(doi):
        b = curl(cand['url'])
        if passes_gate(b, min_bytes):
            name = C.build(doi, C.MAIN, ext='pdf')
            C.assert_canonical(name, kind=C.MAIN)
            path = os.path.join(dest, name)
            if os.path.exists(path):
                rec['status'] = 'held-locally'
                rec['detail'] = 'name already on disk: ' + name
                return rec
            rec['channels'].append({**cand, 'bytes': len(b), 'ok': True})
            if apply_:
                with open(path, 'wb') as f:
                    f.write(b)
            rec['status'] = 'landed' if apply_ else 'landable-dry'
            rec['detail'] = '%s -> %s (%d KB)' % (cand['src'], name, len(b) // 1024)
            return rec
        why = 'html-or-challenge' if looks_like_html(b) else (
            'too-small' if b else 'no-bytes')
        rec['channels'].append({**cand, 'bytes': len(b), 'ok': False, 'why': why})
    rec['status'] = 'blocked'
    rec['detail'] = 'no open channel returned a document (paywalled, or 403/HTML)'
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', required=True,
                    help='a _nodoi_fetch_list_<date>.txt (doi<TAB>publisher<TAB>rows)')
    ap.add_argument('--out', default=os.path.join(DATA, '_nodoi_body_intake.json'))
    ap.add_argument('--blocked-out', default=os.path.join(DATA, '_nodoi_body_blocked.json'))
    ap.add_argument('--dest', default=os.path.join(HERE, 'pdf'))
    ap.add_argument('--min-bytes', type=int, default=10240)
    ap.add_argument('--apply', action='store_true', help='download (default: dry plan)')
    args = ap.parse_args()

    rows = []
    for ln in open(args.list, encoding='utf-8'):
        parts = ln.rstrip('\n').split('\t')
        if parts and parts[0].strip():
            rows.append({'doi': parts[0].strip(),
                         'publisher': parts[1] if len(parts) > 1 else '',
                         'rows_pointed_at_by_a_citation':
                             int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None})

    T.build()
    os.makedirs(args.dest, exist_ok=True)
    recs = [classify(r, args.min_bytes, args.apply, args.dest) for r in rows]

    from collections import Counter
    tally = Counter(x['status'] for x in recs)
    blocked = [x['doi'] for x in recs if x['status'] == 'blocked']
    suspect = [x['doi'] for x in recs if x['status'] == 'suspect-trail']
    json.dump({'at': datetime.date.today().isoformat(),
               'list': os.path.relpath(args.list, ROOT),
               'apply': args.apply, 'rows_in_list': len(rows), 'tally': dict(tally),
               'detail': recs},
              open(args.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    json.dump(blocked, open(args.blocked_out, 'w', encoding='utf-8'),
              indent=1, ensure_ascii=False)

    for x in recs:
        print('%-16s %-38s %s' % (x['status'], x['doi'], x['detail'][:96]))
    print('\nverdict_bodies_landed: %d (%s)' % (
        tally.get('landed', 0), 'applied' if args.apply else 'dry - nothing written'))
    print('verdict_already_held_locally: %d' % tally.get('held-locally', 0))
    print('verdict_si_artifact_dois_skipped: %d' % tally.get('si-artifact', 0))
    print('verdict_suspect_trails_not_downloaded: %d -> %s'
          % (len(suspect), [x for x in suspect]))
    print('verdict_blocked: %d -> %s' % (len(blocked),
                                         os.path.relpath(args.blocked_out, ROOT)))
    print('verdict_names_canonical: %s'
          % ('yes' if all(C.is_canonical(os.path.basename(
              os.path.join(args.dest, C.build(x['doi'], C.MAIN, ext='pdf'))))
             for x in recs if x['status'] in ('landed', 'landable-dry')) else 'NO'))


if __name__ == '__main__':
    main()
