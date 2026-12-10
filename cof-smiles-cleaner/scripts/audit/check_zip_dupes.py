# -*- coding: utf-8 -*-
"""Deduplicate a delivered SI archive against the corpus before it is intaken.

A collaborator drops a zip of SI files; part of it is usually already on disk -
downloaded in an earlier round, or mis-filed as the article - and copying it in
again is how one DOI ends up holding two different documents under one name,
the failure `cofnames`/`textindex` exist to prevent. So the archive is checked
first and only the new bytes are landed.

    python 工作_si_main/check_zip_dupes.py --zip <path.zip>            # report
    python 工作_si_main/check_zip_dupes.py --zip <path.zip> --out 数据文件/_zip_dupes.json
    python 工作_si_main/check_zip_dupes.py --zip <path.zip> --extract 工作_si_main/pdf_intake

Each document in the archive (`.pdf`/`.docx`, and the contents of an inner
`.zip` - Wiley ships SI as a zip holding one Word file) is classified against
the corpus index that `textindex` itself builds:

  dupe_identical        a corpus file holds these exact bytes  -> skip
  self_dupe             the same bytes appear twice in the archive -> keep once
  same_doi_other_bytes  this DOI is on disk, but not this file -> a second SI
                        part, or a different version; lands as `__SI-<n>`
  new_doi               no corpus file for this DOI -> new

`--extract` writes only the non-duplicates into a landing folder, named through
`cofnames.si_filename` / `assert_canonical` with the next free SI part, so the
next step is plain intake (`normalize_names.py --dirs <folder> --as SI --apply`,
then `extract_new.py --write`). Read-only until `--extract`; it never deletes or
renames a corpus file.
"""
import argparse
import collections
import hashlib
import io
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
COF = os.path.dirname(HERE)
import cofnames as C  # noqa: E402
import textindex as T  # noqa: E402

DOC_EXT = ('.pdf', '.docx')
MARKERS = re.compile(r'(__SI-\d+|__SI-2|__SI|_SI\d*|_SM|_ESM\d*|_MOESM\d*|'
                     r'_SUPPL|_SUPPLEMENTARY|-SUP-\d+)$', re.I)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def stem_of(filename):
    """The DOI-ish stem of an archive member, trailing markers stripped.

    Anchored at the end and applied repeatedly, never as a substring search:
    `10.1002_smll.202406527_SI.pdf` is Small, not a marker, and cutting at the
    first `_sm` would mis-file the whole document under a stem of `10.1002`.
    """
    stem = os.path.splitext(os.path.basename(filename))[0]
    while True:
        m = MARKERS.search(stem)
        if not m:
            break
        stem = stem[:m.start()]
    return stem.replace('/', '_').strip('_.-').lower()


def members(path):
    """Yield (label, locator, stem, ext, bytes) for every document in the archive.

    A nested `.zip` is opened and its document members yielded instead of the
    container: the container's hash says nothing about what is inside it.
    `locator` is what `read_member()` needs to fetch the bytes again without
    holding the whole archive in memory.
    """
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            ext = os.path.splitext(info.filename)[1].lower()
            if ext == '.zip':
                raw = z.read(info)
                try:
                    inner = zipfile.ZipFile(io.BytesIO(raw))
                except zipfile.BadZipFile:
                    continue
                names = {os.path.basename(n.filename).lower()
                         for n in inner.infolist()}
                if 'word/document.xml' in names or '[content_types].xml' in names:
                    # a Word document wearing a .zip extension, which is how
                    # Wiley's SI download sometimes arrives: the container is
                    # the document, so its bytes are what to compare.
                    yield (info.filename, ('flat', info.filename),
                           stem_of(info.filename), '.docx', raw)
                    continue
                for ii in inner.infolist():
                    iext = os.path.splitext(ii.filename)[1].lower()
                    if iext in DOC_EXT:
                        yield ('%s :: %s' % (info.filename, ii.filename),
                               ('nested', info.filename, ii.filename),
                               stem_of(ii.filename) or stem_of(info.filename),
                               iext, inner.read(ii))
            elif ext in DOC_EXT:
                yield (info.filename, ('flat', info.filename),
                       stem_of(info.filename), ext, z.read(info))


def read_member(path, locator):
    with zipfile.ZipFile(path) as z:
        if locator[0] == 'flat':
            return z.read(locator[1])
        inner = zipfile.ZipFile(io.BytesIO(z.read(locator[1])))
        return inner.read(locator[2])


def corpus():
    """The documents textindex itself sees: stem -> rows, plus a hash table.

    Anything that is not a cached `.txt` counts, `.zip` included: Wiley's Word
    SI often arrives as a zip-named container, and the earlier round landed it
    under `si/<batch>/<doi>__SI.zip`. Comparing only `.pdf`/`.docx` would call
    that same file new a second time.
    """
    by_sha = collections.defaultdict(list)
    by_stem = collections.defaultdict(list)
    seen = set()
    for (stem, kind), rows in T.build().items():
        for _rank, _prio, fp in rows:
            if fp.lower().endswith('.txt') or fp in seen:
                continue
            seen.add(fp)
            try:
                h = sha(open(fp, 'rb').read())
            except OSError:
                continue
            row = {'stem': stem, 'kind': kind, 'name': os.path.basename(fp),
                   'size': os.path.getsize(fp), 'sha': h,
                   'rel': os.path.relpath(fp, COF).replace('\\', '/')}
            by_sha[h].append(row)
            by_stem[stem].append(row)
    return by_sha, by_stem


def next_part(by_stem, taken, stem):
    """First SI part number not already used on disk or in this run."""
    used = set()
    for row in by_stem.get(stem, []):
        if row['kind'] != C.SI:
            continue
        m = re.search(r'__SI(?:-(\d+))?[._]', row['name'] + '_')
        used.add(int(m.group(1)) if m and m.group(1) else 1)
    used |= {n for (s, n) in taken if s == stem}
    n = 1
    while n in used:
        n += 1
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--zip', required=True)
    ap.add_argument('--extract', metavar='FOLDER',
                    help='landing folder for the non-duplicates')
    ap.add_argument('--out', help='write the JSON report here')
    args = ap.parse_args(argv)

    zpath = os.path.abspath(args.zip)
    if not os.path.exists(zpath):
        print('no such archive:', zpath)
        return 1

    by_sha, by_stem = corpus()
    counts = collections.Counter()
    plan, seen_arch = [], {}
    for label, locator, stem, ext, data in members(zpath):
        h = sha(data)
        rec = {'member': label, 'locator': locator, 'stem': stem, 'ext': ext,
               'bytes': len(data), 'sha': h}
        if h in seen_arch:
            rec['status'] = 'self_dupe'
            rec['also'] = seen_arch[h]
        elif by_sha.get(h):
            rec['status'] = 'dupe_identical'
            rec['corpus'] = [c['rel'] for c in by_sha[h]][:4]
        elif by_stem.get(stem):
            rec['status'] = 'same_doi_other_bytes'
            rec['corpus'] = ['%s (%s, %d B)' % (c['name'], c['kind'], c['size'])
                             for c in by_stem[stem]][:6]
        else:
            rec['status'] = 'new_doi'
        if rec['status'] != 'self_dupe':
            seen_arch[h] = label
        counts[rec['status']] += 1
        plan.append(rec)

    print('archive %s (%.1f MB, %d documents inside)'
          % (os.path.basename(zpath), os.path.getsize(zpath) / 1e6, len(plan)))
    print('corpus: %d documents over %d DOIs'
          % (sum(len(v) for v in by_stem.values()), len(by_stem)))
    print('verdict %s' % dict(counts))
    for rec in plan:
        if rec['status'] in ('dupe_identical', 'self_dupe'):
            continue
        print('   %-26s %-22s %9d B  %s'
              % (rec['stem'][:26], rec['status'], rec['bytes'],
                 rec['member'][-52:]))

    keep = [r for r in plan if r['status'] not in ('dupe_identical', 'self_dupe')]
    if not args.extract:
        print('report only - pass --extract <folder> to land these %d' % len(keep))
    else:
        out_dir = os.path.abspath(args.extract)
        os.makedirs(out_dir, exist_ok=True)
        taken, written = [], []
        for rec in keep:
            n = next_part(by_stem, taken, rec['stem'])
            ext = rec['ext'] if rec['ext'] != '.doc' else '.docx'
            name = C.si_filename(rec['stem'], n, ext)
            C.assert_canonical(name)
            target = os.path.join(out_dir, name)
            if os.path.exists(target):
                print('   skip, already landed this run:', name)
                continue
            with open(target, 'wb') as f:
                f.write(read_member(zpath, rec['locator']))
            taken.append((rec['stem'], n))
            written.append(name)
            print('   land %-46s <- %s' % (name, rec['member'][-46:]))
        print('landed %d of %d kept into %s' % (len(written), len(keep), out_dir))
        if written:
            print('next: python 工作_si_main/normalize_names.py --dirs %s --as SI'
                  % os.path.relpath(out_dir, COF).replace('\\', '/'))

    if args.out:
        for rec in plan:
            rec.pop('locator', None)
            rec['sha'] = rec['sha'][:16]
        json.dump({'archive': zpath, 'corpus_documents': sum(len(v) for v in by_stem.values()),
                   'counts': dict(counts), 'plan': plan},
                  open(os.path.abspath(args.out), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('wrote', args.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
