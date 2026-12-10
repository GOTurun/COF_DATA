# -*- coding: utf-8 -*-
"""Crystallographic data files: which papers carry one, and where it lands.

A CIF is part of a paper's supporting information, so it is named like one:
`<doi with / as _>__SI-<n>.cif`, with `n` continuing the package's own numbering
(part 1 is usually the SI PDF or Word file). `cofnames.parse_name` already reads
that name, and `textindex` lists it beside the SI it belongs to, which is what
makes "this paper has a structure" answerable without opening a PDF.

Four ways a CIF reaches us, in the order this tool tries them:

  1. **the SI archive we already hold** - RSC and Nature packages are zips, and
     the `.cif`/`.fcf` members inside are addressed by the same DOI as the
     package. `--from-zip` expands them; nothing is downloaded.
  2. **a single file the browser already downloaded** - `--from-file`. ACS puts
     each structure in its own download beside the SI PDF and names it
     `am0c04957_si_001.pdf`, so the extension is the publisher's, not the truth;
     this mode decides on the bytes and lands the copy under `.cif`.
  3. **the publisher's SI file list** - ACS ships a structure as its own
     `*_si_002.cif` next to the SI PDF. That page is behind Cloudflare, so it is
     a browser job, and `--queue` prints the URL to open.
  4. **CCDC Access Structures** by deposition number - also a browser job: the
     service answers a headless client with an Akamai `Validation request`
     interstitial, and this project never solves one. `--queue` hands the DOI and
     its deposition numbers to the user's signed-in browser instead.

What it will not do: guess that a paper has a CIF. A DOI enters the queue only
when its cached text prints a deposition number (`CCDC 1818058`) or it already
holds a `.cif`; a crystallography paper that never deposited under CCDC and never
shipped the file is simply a paper with no CIF to fetch.

Usage:
  python 工作_si_main/cif_fetch.py                      # inventory
  python 工作_si_main/cif_fetch.py --queue --out 数据文件/_cif_queue_<date>.json
  python 工作_si_main/cif_fetch.py --from-zip <zip> --doi <doi> [--apply]
  python 工作_si_main/cif_fetch.py --from-file <crystal file> --doi <doi> [--apply]
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import cofnames as C                                               # noqa: E402
import textindex as T                                              # noqa: E402

DATA = os.path.join(ROOT, '数据文件')
DEFAULT_OUT_DIR = os.path.join(ROOT, '工作_si_main', 'pdf')
CIF_EXT = ('.cif', '.fcf')
CCDC = re.compile(r'\bCCDC[\s-]?(\d{6,7})\b')
CCDC_URL = ('https://www.ccdc.cam.ac.uk/structures/Search'
            '?Ccdcid={ndep}&DatabaseToSearch=Published')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def held_cifs():
    """doi -> [(path, part)] for every CIF/FCF the index can see, one per name.

    The same file is usually reachable twice - the working copy and the repo copy -
    and a CIF counted twice would overstate how much crystallography is on disk.
    """
    out = collections.defaultdict(list)
    seen = set()
    T.build(force=True)
    for _stem, _kind, path in T.all_paths():
        if os.path.splitext(path)[1].lower() not in CIF_EXT:
            continue
        p = C.parse_name(os.path.basename(path))
        if not p['doi'] or os.path.basename(path) in seen:
            continue
        seen.add(os.path.basename(path))
        out[p['doi']].append((path, p['part']))
    return out


def depositions():
    """doi -> set of CCDC numbers printed in that DOI's cached text."""
    out = collections.defaultdict(set)
    seen = set()
    for _stem, _kind, path in T.all_paths():
        if not path.endswith('.txt') or path in seen:
            continue
        seen.add(path)
        p = C.parse_name(os.path.basename(path))
        if not p['doi']:
            continue
        try:
            text = open(path, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        for m in CCDC.finditer(text):
            out[p['doi']].add(m.group(1))
    return out


def next_part(doi, out_dir, taken=()):
    """The first free part number for this DOI's SI package.

    Part numbers belong to the DOI, not to one extension: a paper whose SI is
    `__SI.pdf` (part 1) starts its CIFs at 2, and a package that already shipped
    `__SI-1.zip` must not have its structures renumbered on top of it. So every
    part already visible for the DOI counts, whatever its suffix.
    """
    stem = C.doi_stem(doi)
    used = {int(x) for x in taken if str(x).isdigit()}
    try:
        names = os.listdir(out_dir)
    except OSError:
        names = []
    for name in names:
        p = C.parse_name(name)
        if p['doi'] == stem and p['part'] and str(p['part']).isdigit():
            used.add(int(p['part']))
    for _stem, _kind, path in T.all_paths():
        p = C.parse_name(os.path.basename(path))
        if p['doi'] == stem and p['part'] and str(p['part']).isdigit():
            used.add(int(p['part']))
    n = 1
    while n in used:
        n += 1
    return n


def crystal_head(path):
    """'cif'/'fcf' when the *bytes* are a crystal file, '' when they are not.

    The extension is the publisher's, not the truth: ACS names the two structures
    of `10.1021/acsami.0c04957` `am0c04957_si_001.pdf` and `_si_002.pdf`. A CIF
    opens with `data_<block>`, a SHELX/FCF with `#`, and nothing else does, so the
    first bytes decide which suffix the copy lands under.
    """
    try:
        with open(path, 'rb') as fh:
            head = fh.read(64).lstrip()
    except OSError:
        return ''
    if head[:5].lower().startswith(b'data_'):
        return '.cif'
    if head[:1] == b'#':
        return '.fcf'
    return ''


def plan_file(path, doi, out_dir, taken=()):
    """One loose crystal file, with the canonical name it would get.

    Refuses a document: a PDF that reached this mode means whatever triaged the
    download called a paper a structure, and landing it as `.cif` would put a
    whole SI behind a crystal extension where `textindex` reads it as one.
    """
    ext = crystal_head(path)
    if not ext:
        raise SystemExit(f'  REFUSE {os.path.basename(path)}: the bytes are not a '
                         'crystal file (no leading data_ or #), so it is not this '
                         "mode's to name")
    part = next_part(doi, out_dir, taken)
    name = C.build(doi, C.SI, part=part, ext=ext)
    C.assert_canonical(name)
    return {'name': name, 'source': path, 'bytes': os.path.getsize(path),
            'sha256': sha(path), 'part': part}


def plan_zip(zpath, doi, out_dir):
    """CIF/FCF members of a zip, each with the canonical name it would get."""
    plan, taken = [], []
    with zipfile.ZipFile(zpath) as z:
        members = [i for i in z.infolist()
                   if i.filename.lower().endswith(CIF_EXT) and not i.is_dir()]
        for item in members:
            part = next_part(doi, out_dir, taken)
            taken.append(part)
            name = C.build(doi, C.SI, part=part, ext=os.path.splitext(item.filename)[1].lower())
            C.assert_canonical(name)
            plan.append({'name': name, 'member': item.filename, 'bytes': item.file_size,
                         'sha256': hashlib.sha256(z.read(item)).hexdigest()})
    return plan


def queue_rows():
    held = held_cifs()
    deps = depositions()
    rows = []
    for doi in sorted(set(held) | set(deps)):
        nums = sorted(deps.get(doi, ()))
        rows.append({
            'doi': doi.replace('_', '/', 1) if '_' in doi else doi,
            'doi_stem': doi,
            'depositions': nums,
            'has_cif': bool(held.get(doi)),
            'cifs_held': [os.path.relpath(p, ROOT).replace(os.sep, '/')
                          for p, _n in held.get(doi, [])],
            'urls': [CCDC_URL.format(ndep=n) for n in nums],
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--queue', action='store_true',
                    help='write the per-DOI CIF queue instead of just counting')
    ap.add_argument('--out', default=os.path.join(
        DATA, '_cif_queue_%s.json' % datetime.date.today().strftime('%Y%m%d')))
    ap.add_argument('--from-zip', default='', help='expand the CIF members of this archive')
    ap.add_argument('--from-file', action='append', default=[],
                    help='land this loose crystal file (repeatable; the extension it was '
                         'downloaded under is ignored, the bytes decide)')
    ap.add_argument('--doi', default='', help='with --from-zip/--from-file: the DOI it belongs to')
    ap.add_argument('--out-dir', default=DEFAULT_OUT_DIR)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    if args.from_file:
        if not args.doi:
            sys.exit('--from-file needs --doi: the download name is not evidence')
        plan, taken = [], []
        for path in args.from_file:
            if not os.path.exists(path):
                sys.exit(f'no such file: {path}')
            x = plan_file(path, args.doi, args.out_dir, taken)
            taken.append(x['part'])
            plan.append(x)
        print(f'{len(plan)} loose crystal file(s) -> {C.doi_stem(args.doi)}')
        written = 0
        for x in plan:
            dst = os.path.join(args.out_dir, x['name'])
            print(f'  {os.path.basename(x["source"])}  ->  '
                  f'{os.path.relpath(dst, ROOT).replace(os.sep, "/")} ({x["bytes"]} B)')
            if args.apply:
                os.makedirs(args.out_dir, exist_ok=True)
                with open(x['source'], 'rb') as src, open(dst, 'wb') as fh:
                    fh.write(src.read())
                if sha(dst) != x['sha256']:
                    os.remove(dst)
                    sys.exit(f'  FAIL bytes differ after copying: {x["name"]}')
                written += 1
        print('  ' + ('wrote %d' % written if args.apply
                      else 'dry run (nothing written) - pass --apply'))
        return

    if args.from_zip:
        if not args.doi:
            sys.exit('--from-zip needs --doi: the archive name is not evidence')
        if not os.path.exists(args.from_zip):
            sys.exit(f'no such archive: {args.from_zip}')
        plan = plan_zip(args.from_zip, args.doi, args.out_dir)
        print(f'zip {os.path.basename(args.from_zip)} -> {len(plan)} crystallographic file(s)')
        if not plan:
            print('  no .cif/.fcf member: nothing to land')
        written = 0
        for x in plan:
            dst = os.path.join(args.out_dir, x['name'])
            print(f'  {x["member"]}  ->  {os.path.relpath(dst, ROOT).replace(os.sep, "/")} '
                  f'({x["bytes"]} B)')
            if args.apply:
                os.makedirs(args.out_dir, exist_ok=True)
                with zipfile.ZipFile(args.from_zip) as z, open(dst, 'wb') as fh:
                    fh.write(z.read(x['member']))
                if sha(dst) != x['sha256']:
                    os.remove(dst)
                    sys.exit(f'  FAIL bytes differ after extraction: {x["name"]}')
                written += 1
        print('  ' + ('wrote %d' % written if args.apply
                      else 'dry run (nothing written) - pass --apply'))
        return

    held = held_cifs()
    deps = depositions()
    no_cif = [d for d in deps if not held.get(d)]
    print(f'DOIs holding a CIF/FCF        : {len(held)} '
          f'({sum(len(v) for v in held.values())} files)')
    print(f'DOIs naming a CCDC deposition : {len(deps)} '
          f'({sum(len(v) for v in deps.values())} numbers)')
    print(f'  of those, no CIF on disk    : {len(no_cif)}')
    for doi in sorted(held)[:10]:
        print(f'    held   {doi}  {len(held[doi])} file(s)')
    for doi in sorted(no_cif)[:10]:
        print(f'    missing {doi}  CCDC {", ".join(sorted(deps[doi]))}')

    if args.queue:
        rows = queue_rows()
        json.dump({'at': datetime.datetime.now().isoformat(timespec='seconds'),
                   'rows': rows}, open(args.out, 'w', encoding='utf-8'),
                  indent=1, ensure_ascii=False)
        print(f'wrote {os.path.relpath(args.out, ROOT).replace(os.sep, "/")} '
              f'({len(rows)} DOIs, {sum(1 for r in rows if not r["has_cif"])} without a CIF)')


if __name__ == '__main__':
    main()
