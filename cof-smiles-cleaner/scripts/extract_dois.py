# -*- coding: utf-8 -*-
"""
extract_dois.py - extract DOI strings from any JSON database and emit
download links ready for chrome_addressbar_download.ps1.

Walks every string value recursively (schema-free, like add_smiles.py),
matches DOI patterns, deduplicates, and writes:
  dois.json            list of unique DOIs (sorted)
  download_links.txt   one URL per line, template chosen by --platform

Input can also be a doi_map.json produced by resolve_dois.py (dict of
cof_name -> {..., doi, pdf_url}) - then two extra files are emitted:
  download_links_oa.txt   direct publisher/repository PDF URLs for the
                          open-access subset (legitimate, no login needed)
  download_links.txt      --platform links for every resolved DOI

Usage:
  python extract_dois.py <database.json> [--platform doi|sage|acs|rsc|wiley|springer] [--links-only]

Platforms (batch-download with ONE Chrome window, signed in to your
institution's library proxy so the publisher recognizes your access):
  doi       https://doi.org/<doi>                  (default, resolves anywhere)
  sage      https://journals.sagepub.com/doi/pdf/<doi>?download=true
  acs       https://pubs.acs.org/doi/pdf/<doi>
  rsc       https://pubs.rsc.org/en/content/articlepdf/<doi>
  wiley     https://onlinelibrary.wiley.com/doi/pdfdirect/<doi>
  springer  https://link.springer.com/content/pdf/<doi>.pdf

Then download with (exactly one Chrome window open, user signed in):
  powershell -File chrome_addressbar_download.ps1 -LinksFile download_links.txt `
      -Indices 0,1,2 -DownloadsDir "$env:USERPROFILE\\Downloads"

Papers you cannot access this way: use your library's interlibrary loan,
request the preprint/author copy (ChemRxiv/corresponding author), or check
the OA copy via Unpaywall (https://unpaywall.org).
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

# CrossRef-style DOI: 10.<4-9 digits>/<non-space suffix>
DOI_RE = re.compile(r'10\.\d{4,9}/\S+', re.I)

PLATFORMS = {
    'doi': 'https://doi.org/%s',
    'sage': 'https://journals.sagepub.com/doi/pdf/%s?download=true',
    'acs': 'https://pubs.acs.org/doi/pdf/%s',
    'rsc': 'https://pubs.rsc.org/en/content/articlepdf/%s',
    'wiley': 'https://onlinelibrary.wiley.com/doi/pdfdirect/%s',
    'springer': 'https://link.springer.com/content/pdf/%s.pdf',
}


def norm_doi(raw):
    """Trim trailing punctuation that commonly follows a DOI in prose."""
    d = raw.rstrip('.,;:)]}>')
    # URLs like https://doi.org/10.x/... -> keep just the DOI
    i = d.find('10.')
    return d[i:] if i >= 0 else d


def walk(o, acc):
    if isinstance(o, dict):
        for v in o.values():
            walk(v, acc)
    elif isinstance(o, list):
        for v in o:
            walk(v, acc)
    elif isinstance(o, str):
        for m in DOI_RE.findall(o):
            acc.add(norm_doi(m).lower())


def main():
    args = [a for a in sys.argv[1:]]
    path = args[0] if args and not args[0].startswith('-') else 'cof_data.json'
    platform = 'doi'
    if '--platform' in sys.argv:
        platform = sys.argv[sys.argv.index('--platform') + 1]
    if platform not in PLATFORMS:
        sys.exit('unknown platform %r; choose from: %s'
                 % (platform, ' '.join(sorted(PLATFORMS))))
    tpl = PLATFORMS[platform]

    data = json.load(open(path, encoding='utf-8'))

    dois = set()
    oa_links = []
    if isinstance(data, dict) and data and all(
            isinstance(v, dict) and 'doi' in v for v in data.values()):
        # resolve_dois.py output (doi_map.json): keep order + OA direct links
        for name, v in sorted(data.items()):
            if v.get('doi'):
                dois.add(v['doi'].lower())
                if v.get('pdf_url'):
                    oa_links.append(v['pdf_url'])
    else:
        walk(data, dois)
        dois = set(dois)

    dois = sorted(dois)
    if '--links-only' not in sys.argv:
        json.dump(dois, open('dois.json', 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    with open('download_links.txt', 'w', encoding='utf-8') as f:
        for d in dois:
            f.write(tpl % d + '\n')
    if oa_links:
        with open('download_links_oa.txt', 'w', encoding='utf-8') as f:
            for u in sorted(set(oa_links)):
                f.write(u + '\n')

    print('database: %s' % path)
    print('platform: %s' % platform)
    print('unique DOIs: %d -> dois.json' % len(dois))
    print('download links -> download_links.txt')
    if oa_links:
        print('open-access direct PDFs: %d -> download_links_oa.txt'
              % len(set(oa_links)))
    if not dois:
        print('NOTE: no DOI strings found. If the database has no DOI field,')
        print('resolve papers first (resolve_dois.py by cof_name),')
        print('then re-run this script on doi_map.json.')


if __name__ == '__main__':
    main()
