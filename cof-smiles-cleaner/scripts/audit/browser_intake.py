# -*- coding: utf-8 -*-
"""Install a document the browser downloaded as a canonical corpus file.

The corpus has two kinds of acquisition. Most of it comes through open channels
(`fetch_si.py`, the Elsevier/Europe PMC/Nature/MDPI fetchers) and lands already
named, because the URL carries the DOI. The rest comes from a **signed-in
browser** - ACS, Wiley, RSC, Science, ChemRxiv are behind Cloudflare or an
entitlement, and no mirror is ever used for them. That half arrives as an
unnamed file in `~/Downloads` with a random `*.tmp` / `*-1.pdf` name, and the
only thing tying it to a DOI is *which page was open when it appeared*.

Hand-copying that file into the corpus is how a neighbouring paper ends up
filed under the wrong DOI, so it goes through here. One claim per call: the tool
takes the newest unclaimed document-shaped file in the download folder, checks
it is really a document (a PDF/ZIP/OLE magic byte plus a size floor - an HTTP
200 or a Cloudflare page saved by mistake is not evidence), names it with
`cofnames` and records the hash in a manifest.

What it refuses:

  * a file already claimed by an earlier run (the manifest is the ledger);
  * a file that does not start with a document magic byte, or is smaller than
    `--min-bytes` (default 10 KB, the same floor as the fetchers);
  * a file older than `--max-age-minutes` (default 30). The download folder holds
    weeks of other people's files, and "the newest unclaimed one" is only *this*
    DOI's copy if it appeared while this page was open;
  * a DOI whose canonical name already exists in `--out-dir` - "we already hold
    this" is answered before downloading, not after;
  * a name that `cofnames.assert_canonical` rejects.

The other half of the answer is "there is nothing to download". A DOI whose
article page carries no supplementary link is not a failure of the browser leg:
it is a fact about the paper, and it has to be recorded or the queue will ask for
it again tomorrow. `--absent --doi X --evidence "<what the page showed>"` writes
that verdict into the ledger, and `reconcile_si.py` reads the ledger to mark those
queue entries `si_absent` instead of counting them as missing.

The DOI itself is *not* verified here: identity is gate 2's job
(`verify_job_doi_identity.py`) once the cache exists. This tool's verdict is only
"this byte string was installed under this name, and the ledger says so".

Usage:
  python 工作_si_main/browser_intake.py --doi 10.1021/jacs.9b00542 \
      [--part 1] [--downloads-dir <path>] [--out-dir 工作_si_main/pdf] [--apply]
  python 工作_si_main/browser_intake.py --list          # what is claimable now
  python 工作_si_main/browser_intake.py --reconcile     # folder vs corpus, byte by byte
  python 工作_si_main/browser_intake.py --doi <doi> --name <file> --apply
  python 工作_si_main/browser_intake.py --status        # what this ledger already claimed
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import cofnames as C                                               # noqa: E402
import textindex as T                                              # noqa: E402

DEFAULT_DOWNLOADS = os.path.join(os.path.expanduser('~'), 'Downloads')
MIN_BYTES = 10000
# the magic bytes the fetchers accept, and the only ones worth claiming: a
# downloaded "paper" that is really an HTML error page is worse than nothing
MAGIC = {'%PDF': '.pdf', 'PK': '.zip', '\xd0\xcf\x11\xe0': '.doc'}
DOC_SUFFIXES = ('.pdf', '.docx', '.doc', '.zip', '.cif', '.fcf', '.html', '.htm',
                '.tmp')
# a browser writes `name.pdf` or `name (1).pdf`; the counter is not part of the name
COUNTER = re.compile(r'\(\d+\)$')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def magic_of(path):
    with open(path, 'rb') as fh:
        head = fh.read(4)
    for marker, ext in MAGIC.items():
        if head.startswith(marker.encode('latin-1')):
            return ext
    return None


def ledger_path(date):
    return os.path.join(DATA, f'_browser_intake_{date}.json')


def load_ledger(path):
    if not os.path.exists(path):
        return {'claims': []}
    return json.load(open(path, encoding='utf-8'))


def claimed_paths(ledger):
    return {c['download'] for c in ledger.get('claims', [])}


def still_writing(path, settle=2.0):
    """True when the file is still growing - the browser has not finished.

    A download is not a file yet. Chrome writes the bytes under the final name on
    Windows, so "it has a .pdf name" proves nothing; on 2026-10-29 a ChemRxiv SI
    was claimed at 14.9 MB while it was on its way to 15.4 MB, and the copy opened
    as 116 pages with an unreadable page tree. Size is the only signal Chrome gives,
    so the test is: unchanged for `settle` seconds.
    """
    try:
        first = os.path.getsize(path)
    except OSError:
        return True
    time.sleep(settle)
    try:
        return os.path.getsize(path) != first
    except OSError:
        return True


def looks_truncated(path):
    """A PDF without `%%EOF` near its end was cut off in transit."""
    try:
        with open(path, 'rb') as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 4096))
            tail = fh.read()
    except OSError:
        return True
    return b'%%EOF' not in tail


def settled_name(path, digest, nbytes, downloads):
    """The file the browser left behind, after it may have renamed it.

    Chrome sometimes writes `<guid>.tmp` and renames it to the server's own file
    name the moment the transfer completes, so the path a claim recorded can
    vanish while the same bytes sit next to it under a new name (seen on
    2026-10-29: `si_for_juc-564_20200614.pdf` was claimed as
    `17104a58-...tmp`).  The ledger must point at the name that exists, or the
    next `--reconcile` reports the document as an unclaimed NEW file.
    """
    if os.path.exists(path):
        return path
    hits = []
    for name in os.listdir(downloads):
        fp = os.path.join(downloads, name)
        try:
            if os.path.isfile(fp) and os.path.getsize(fp) == nbytes and sha(fp) == digest:
                hits.append(fp)
        except OSError:
            continue
    # prefer the finished name over another .tmp the browser is still juggling
    hits.sort(key=lambda p: p.lower().endswith('.tmp'))
    return hits[0] if hits else path


def candidates(downloads, ledger, min_bytes, max_age_minutes):
    """Document-shaped files in the download folder that nobody has claimed.

    `max_age_minutes` is what makes a wrong filing impossible-by-default: the
    folder holds weeks of earlier downloads, and "the newest unclaimed file" is
    only this DOI's copy if it appeared *now*. 0 turns the window off for --list.
    """
    seen = claimed_paths(ledger)
    cutoff = time.time() - 60 * max_age_minutes if max_age_minutes else None
    out = []
    for name in os.listdir(downloads):
        fp = os.path.join(downloads, name)
        if not os.path.isfile(fp) or fp in seen:
            continue
        stem, ext = os.path.splitext(name)
        if ext.lower() not in DOC_SUFFIXES and not name.lower().endswith('.tmp'):
            continue
        try:
            size = os.path.getsize(fp)
            mtime = os.path.getmtime(fp)
        except OSError:
            continue
        if size < min_bytes:
            continue
        if cutoff and mtime < cutoff:
            continue
        kind = magic_of(fp)
        if not kind:
            continue                      # not a document - not claimable
        out.append({'path': fp, 'name': name, 'bytes': size, 'magic': kind,
                    'mtime': mtime,
                    'stripped': bool(COUNTER.search(stem))})
    return sorted(out, key=lambda c: -c['mtime'])


def corpus_by_size():
    """Byte size -> corpus document names, for "have we already got these bytes?".

    Hashing 5000 files to answer one question would be silly, so only the files
    that could possibly match (same size) are hashed, and the hashes are cached.
    """
    by_size = {}
    for _stem, _kind, path in T.all_paths():
        if path.lower().endswith('.txt'):
            continue
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        by_size.setdefault(size, []).append(path)
    return by_size


def already_in_corpus(c, by_size, cache):
    """The corpus path holding identical bytes, or None."""
    for p in by_size.get(c['bytes'], []):
        h = cache.get(p)
        if h is None:
            h = cache[p] = sha(p)
        if h == c['sha']:
            return p
    return None


def named_as(c):
    """(doi, kind) when the file's own name is a canonical corpus name.

    `parse_name` is deliberately permissive, so a publisher name like
    `ja9b00543_si_001.pdf` or `adma_201201185_sm_suppl.pdf` comes back with a
    "doi" and kind `SI` that mean nothing. The line is drawn by the naming guard
    itself: only a name `assert_canonical` accepts is allowed to speak.
    """
    try:
        C.assert_canonical(c['name'])
    except C.BadName:
        return '', ''
    p = C.parse_name(c['name'])
    return (p['doi'], p['kind']) if str(p['doi']).startswith('10.') else ('', '')


def reconcile(downloads, ledger, min_bytes):
    """Every unclaimed download, and what installing it would actually add.

    The folder is not a queue: it holds a week of files. This answers the two
    questions a person has before pointing a claim at a stale file - *what does the
    corpus already have?* and *does the file's own name say which DOI it is?*

    Three kinds of "already have it", and they are not the same claim:

      DUP      the corpus holds these exact bytes - nothing to gain;
      HELD     the corpus holds a document of that DOI+kind, different bytes.
               That is normal for publisher PDFs: ACS writes the downloading
               institution into the file, so the same SI re-downloaded a day later
               differs by a few KB and hashes differently. It is **not** a second
               volume, so it must not be installed as `__SI-2`; the queue, not the
               folder, decides whether a DOI is still missing an SI.
      NEW      the name is canonical and the corpus holds no document of that
               DOI+kind at all - installable with `--doi X --name <file> --apply`.

    Anything the name cannot speak for (a publisher stem like `ja9b00543_si_001`)
    is UNNAMED: only safe to claim straight after the browser wrote it, inside the
    age window.
    """
    cands = candidates(downloads, {'claims': []}, min_bytes, 0)
    seen = claimed_paths(ledger)
    by_size = corpus_by_size()
    hashes = {}
    rows = []
    for c in cands:
        if c['path'] in seen:
            continue
        c['doi'], c['kind'] = named_as(c)
        c['sha'] = sha(c['path'])
        dup = already_in_corpus(c, by_size, hashes)
        c['corpus_dup'] = (os.path.relpath(dup, ROOT).replace(os.sep, '/')
                          if dup else '')
        held = [p for p in T.documents(c['doi'], c['kind'])] if c['doi'] else []
        # one document lands in two folders (working copy + repo copy); count it once
        c['corpus_same'] = sorted({os.path.basename(p) for p in held})
        c['corpus_bytes'] = max([os.path.getsize(p) for p in held], default=0)
        rows.append(c)
    twins = {}
    for r in rows:
        twins.setdefault(r['sha'], []).append(r['name'])
    for r in rows:
        others = [n for n in twins[r['sha']] if n != r['name']]
        r['twin'] = others[0] if others else ''
        r['tag'] = ('DUP' if r['corpus_dup'] else 'UNNAMED' if not r['doi']
                   else 'HELD' if r['corpus_same'] else 'NEW')
    lines = [f'browser intake reconcile: {len(rows)} unclaimed file(s) in {downloads}',
             f'  DUP   corpus holds these bytes      : {sum(1 for r in rows if r["tag"] == "DUP")}',
             f'  HELD  corpus holds that DOI+kind    : {sum(1 for r in rows if r["tag"] == "HELD")} '
             '(different bytes, same document - do not install)',
             f'  NEW   installable, corpus has neither: {sum(1 for r in rows if r["tag"] == "NEW")}',
             f'  UNNAMED publisher-named, window only : {sum(1 for r in rows if r["tag"] == "UNNAMED")}',
             f'  a second copy inside this folder     : '
             f'{sum(1 for r in rows if r["twin"])} (same bytes, other name - install one)']
    for r in sorted(rows, key=lambda x: (x['tag'], -x['bytes'])):
        lines.append(f'  [{r["tag"]:>7}] {r["name"]}  {r["bytes"]} B  '
                     + (f'{r["doi"]} {r["kind"]}  ' if r['doi'] else '')
                     + (f'-> {r["corpus_dup"]}' if r['corpus_dup'] else '')
                     + (f'= {r["corpus_same"][0]} ({r["corpus_bytes"]} B, '
                        f'{r["bytes"] - r["corpus_bytes"]:+d} B)' if r['tag'] == 'HELD' else '')
                     + (f'  same bytes as {r["twin"]}' if r['twin'] else ''))
    print('\n'.join(lines))
    print("  NEW is installable with --doi <doi> --name <file> --apply; "
          "identity stays gate 2's to confirm, never the filename's")


def queue_progress(path, ledger):
    """How far a browser queue got: held, verified-absent, or still to fetch.

    The queue a fetch run leaves behind is a plan, not a record of what happened;
    after a browser session the only honest way to shrink it is to ask the disk and
    the ledger which entries are already answered. Entries are left in the file's
    own shape so the reduced queue can be handed back to the next run unchanged.
    """
    q = json.load(open(path, encoding='utf-8'))
    if isinstance(q, dict):
        q = q.get('entries') or q.get('dois') or []
    absent = {c['doi'] for c in ledger.get('checked', [])
              if c.get('status') == 'si-absent'}
    rows = []
    for e in q:
        doi = e if isinstance(e, str) else e.get('doi', '')
        if not doi:
            continue
        held = T.documents(doi, C.SI)
        rows.append({'entry': e, 'doi': doi,
                     'held': len(held),
                     'absent': doi in absent,
                     'publisher': e.get('publisher', e.get('prefix', ''))
                     if isinstance(e, dict) else ''})
    got = [r for r in rows if r['held']]
    absent_rows = [r for r in rows if not r['held'] and r['absent']]
    left = [r for r in rows if not r['held'] and not r['absent']]
    lines = [f'browser intake queue: {len(rows)} entries in {os.path.basename(path)}',
             f'  SI on disk            : {len(got)}',
             f'  verified to have no SI: {len(absent_rows)}',
             f'  still to get          : {len(left)}'
             + (f'  {dict(collections.Counter(r["publisher"] for r in left))}'
                if left else '')]
    for r in left:
        lines.append(f'    LEFT {r["doi"]}  {r["publisher"]}')
    return lines, left


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doi', action='append', default=[],
                    help='DOI the next newest unclaimed document belongs to; repeatable, '
                         'each repeat claims the next file')
    ap.add_argument('--name', action='append', default=[],
                    help='install exactly this download-folder file, ignoring the age '
                         'window (pair it with --doi; only safe when --reconcile tags it NEW)')
    ap.add_argument('--part', type=int, default=0,
                    help='SI part number for a multi-volume SI (0 = the single volume)')
    ap.add_argument('--si', dest='si', action='store_true', default=True,
                    help='land it as an SI document (the default: this is the SI queue)')
    ap.add_argument('--main', dest='si', action='store_false',
                    help='land it as the article body instead')
    ap.add_argument('--downloads-dir', default=DEFAULT_DOWNLOADS)
    ap.add_argument('--out-dir', default=os.path.join('工作_si_main', 'pdf'))
    ap.add_argument('--min-bytes', type=int, default=MIN_BYTES)
    ap.add_argument('--max-age-minutes', type=int, default=30,
                    help='only claim a download this fresh; 0 disables the window '
                         '(a stale file in ~/Downloads belongs to some earlier DOI)')
    ap.add_argument('--date', default=datetime.datetime.now().strftime('%Y%m%d'))
    ap.add_argument('--list', action='store_true', help='print what is claimable now')
    ap.add_argument('--reconcile', action='store_true',
                    help='print every unclaimed download and what installing it would add')
    ap.add_argument('--queue', default='',
                    help='report how far a browser queue got (held / no SI exists / '
                         'still to get); with --blocked-out and --apply, write the '
                         'entries that are still unresolved')
    ap.add_argument('--blocked-out', default='',
                    help='with --queue: write the still-to-get entries here')
    ap.add_argument('--absent', action='store_true',
                    help='record that the publisher page has no SI for --doi (no file to '
                         'install); requires --evidence with what you saw')
    ap.add_argument('--evidence', action='append', default=[],
                    help='what the page showed, for --absent: give one per --doi, in the '
                         'same order ("no supplementary link on the article page; the '
                         'suppl_file URL redirects back")')
    ap.add_argument('--retract', action='store_true',
                    help='take back a claim for --doi: remove the installed copy and the '
                         'claim entry. The copy is deleted only when its sha256 still '
                         'matches the claim, so a retraction can never remove a file '
                         'that was re-installed by someone else')
    ap.add_argument('--status', action='store_true', help='print this ledger')
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    out_dir = os.path.join(ROOT, args.out_dir.replace('/', os.sep))
    lp = ledger_path(args.date)
    ledger = load_ledger(lp)
    T.build(force=True)

    if args.absent:
        if not args.doi or not args.evidence:
            print('browser intake: --absent needs at least one --doi and an --evidence '
                  'string; "absent" without a reason is indistinguishable from "I gave up"')
            print('  verdict_intake: no')
            sys.exit(2)
        if len(args.evidence) != len(args.doi):
            print(f'browser intake: {len(args.doi)} --doi but {len(args.evidence)} '
                  '--evidence; they pair by position, so a shared string would file one '
                  "paper's reason under another's DOI")
            print('  verdict_intake: no')
            sys.exit(2)
        checked = list(ledger.get('checked', []))
        now = datetime.datetime.now().isoformat(timespec='seconds')
        added = corrected = 0
        for doi, why in zip(args.doi, args.evidence):
            prior = next((c for c in checked if c['doi'] == doi), None)
            if prior is not None:
                if prior.get('evidence') == why:
                    print(f'  already recorded: {doi}')
                    continue
                # a wrong reason is worse than no reason, so the latest observation wins
                prior.update({'status': 'si-absent', 'evidence': why,
                              'checked_at': now, 'channel': 'browser'})
                corrected += 1
                print(f'  corrected {doi}: {why[:100]}')
                continue
            checked.append({'doi': doi, 'status': 'si-absent', 'evidence': why,
                            'checked_at': now, 'channel': 'browser'})
            added += 1
            print(f'  {doi}  si-absent  {why[:100]}')
        ledger['checked'] = checked
        if args.apply:
            os.makedirs(DATA, exist_ok=True)
            json.dump(ledger, open(lp, 'w', encoding='utf-8'), indent=1,
                      ensure_ascii=False)
        print(f'browser intake absent: {added} added, {corrected} corrected '
              f'({"APPLY" if args.apply else "dry run"})')
        print(f'  verdict_intake: {"yes" if added or corrected else "no"}')
        sys.exit(0)

    if args.retract:
        if not args.doi:
            print('browser intake: --retract needs --doi; a retraction without a DOI '
                  'cannot say which install it takes back')
            print('  verdict_intake: no')
            sys.exit(2)
        claims = list(ledger.get('claims', []))
        gone = list(ledger.get('retracted', []))
        moved = kept = 0
        for doi in args.doi:
            mine = [c for c in claims if c['doi'] == doi]
            if not mine:
                print(f'  {doi}: no claim on record, nothing to retract')
                continue
            for c in mine:
                dst = os.path.join(ROOT, c['installed'].replace('/', os.sep))
                if os.path.exists(dst):
                    if sha(dst) != c['sha256']:
                        # the file changed since the claim: not the one we are retracting
                        print(f'  {doi}: {c["installed"]} no longer matches the claim '
                              f'({os.path.getsize(dst)} B on disk); left in place')
                        kept += 1
                        continue
                    if args.apply:
                        os.remove(dst)
                claims.remove(c)
                gone.append({'doi': doi, 'installed': c['installed'],
                             'bytes': c['bytes'], 'sha256': c['sha256'],
                             'reason': args.evidence[0] if args.evidence else '',
                             'retracted_at': datetime.datetime.now().isoformat(
                                 timespec='seconds')})
                moved += 1
                print(f'  {doi}: retracted {c["installed"]} ({c["bytes"]} B)'
                      + ('' if args.apply else '  [dry run]'))
        ledger['claims'] = claims
        ledger['retracted'] = gone
        if args.apply:
            os.makedirs(DATA, exist_ok=True)
            json.dump(ledger, open(lp, 'w', encoding='utf-8'), indent=1,
                      ensure_ascii=False)
        print(f'browser intake retract: {moved} retracted, {kept} left in place '
              f'({"APPLY" if args.apply else "dry run"})')
        print(f'  verdict_intake: {"yes" if moved and not kept else "no"}')
        sys.exit(0 if moved and not kept else 1)

    if args.reconcile:
        reconcile(args.downloads_dir, ledger, args.min_bytes)
        sys.exit(0)

    if args.queue:
        lines, left = queue_progress(args.queue, ledger)
        print('\n'.join(lines))
        if args.blocked_out and args.apply:
            out = os.path.join(ROOT, args.blocked_out.replace('/', os.sep))
            json.dump([r['entry'] for r in left], open(out, 'w', encoding='utf-8'),
                      indent=1, ensure_ascii=False)
            print(f'  wrote {len(left)} unresolved entries to {args.blocked_out}')
        sys.exit(0)

    if args.status:
        print(f'browser intake ledger {os.path.basename(lp)}: '
              f'{len(ledger.get("claims", []))} claim(s), '
              f'{len(ledger.get("checked", []))} checked')
        for c in ledger.get('claims', []):
            print(f'  {c["doi"]}  ->  {c["installed"]}  ({c["bytes"]} B) '
                  f'{"[missing]" if not os.path.exists(os.path.join(ROOT, c["installed"])) else ""}')
        for c in ledger.get('checked', []):
            print(f'  {c["doi"]}  {c["status"]}  {c["evidence"][:90]}')
        sys.exit(0)

    # --list answers "what is in there at all", so it is not filtered by the window;
    # a claim is. The age is printed either way so a stale file is visible, not hidden.
    pool = candidates(args.downloads_dir, ledger, args.min_bytes, 0)
    by_name = {c['name']: c for c in pool}
    window = 0 if (args.list or args.name) else args.max_age_minutes
    cands = [c for c in pool if not window
             or (time.time() - c['mtime']) / 60 <= window]
    if args.list or not args.doi:
        print(f'browser intake: {len(cands)} unclaimed document-shaped file(s) '
              f'in {args.downloads_dir}'
              + (f' (the folder holds {len(pool)} in total)' if window else ''))
        print(f'  claim window  : '
              + ('--list shows every age' if args.list
                 else f'{args.max_age_minutes} min (older files belong to earlier DOIs)'))
        for c in cands[:20]:
            age = (time.time() - c['mtime']) / 60
            print(f'  {c["name"]}  {c["bytes"]} B  [{c["magic"]}]  '
                  f'{datetime.datetime.fromtimestamp(c["mtime"]):%m-%d %H:%M}  '
                  f'({age:.0f} min old)')
        print('  mode: ' + ('APPLY' if args.apply else 'dry run'))
        sys.exit(0)

    lines = [f'browser intake: {len(args.doi)} DOI(s) to install, '
             f'{len(cands)} unclaimed file(s) to choose from',
             f'  mode            : {"APPLY" if args.apply else "dry run"}',
             f'  out dir         : {args.out_dir}',
             f'  ledger          : {os.path.relpath(lp, ROOT).replace(os.sep, "/")}']
    installed = refused = 0
    taken = set()
    queue = list(cands)
    claims = list(ledger.get('claims', []))
    # `--doi X --name f.pdf` pairs a DOI with the file it belongs to, by position.
    # Without --name the newest file inside the window is taken, which is only
    # defensible while the browser is the thing that just wrote it.
    if args.name:
        if len(args.name) != len(args.doi):
            print(f'browser intake: {len(args.doi)} --doi but {len(args.name)} --name; '
                  'they pair by position, so a skipped pair would shift every file '
                  'after it')
            print('  verdict_intake: no')
            sys.exit(1)
        pairs = list(zip(args.doi, args.name))
    else:
        pairs = [(doi, None) for doi in args.doi]
    for doi, want in pairs:
        kind = C.SI if args.si else C.MAIN
        # "do we already hold it" is answered from the index, before picking a file
        held = T.documents(doi, kind)
        if held:
            lines.append(f'  SKIP {doi}: already holds {len(held)} document(s) of this kind')
            refused += 1
            continue
        if want:
            c = by_name.get(want)
            if c is None:
                lines.append(f'  FAIL {doi}: no unclaimed file named {want} '
                             f'in {args.downloads_dir}')
                refused += 1
                continue
        elif queue:
            c = queue.pop(0)
        else:
            lines.append(f'  FAIL {doi}: nothing unclaimed to install')
            refused += 1
            continue
        if still_writing(c['path']):
            lines.append(f'  FAIL {doi}: {c["name"]} is still being written by the '
                         'browser; wait for the download to finish')
            refused += 1
            continue
        if c['magic'] == '.pdf' and looks_truncated(c['path']):
            lines.append(f'  FAIL {doi}: {c["name"]} has no %%EOF near its end - '
                         'a truncated transfer, not a document')
            refused += 1
            continue
        # trust the bytes over the extension: a browser saves a PDF as `*.tmp` and
        # a Word SI as `*.docx` that unzips as `PK`
        name_ext = os.path.splitext(c['name'])[1].lower()
        ext = name_ext if name_ext in ('.pdf', '.docx', '.doc', '.cif', '.fcf') \
            else c['magic']
        try:
            name = C.build(doi, kind, part=args.part or None, ext=ext)
            C.assert_canonical(name)
        except C.BadName as exc:
            lines.append(f'  FAIL {doi}: {exc}')
            refused += 1
            continue
        dst = os.path.join(out_dir, name)
        if os.path.exists(dst) or name in taken:
            # the index said "we do not hold this DOI+kind", yet the name is there:
            # either a file the index cannot see or a second download of the same SI.
            # Refuse rather than overwrite someone's document.
            lines.append(f'  FAIL {doi}: {args.out_dir}/{name} already exists')
            refused += 1
            continue
        taken.add(name)
        lines.append(f'  {doi}  <-  {c["name"]} ({c["bytes"]} B, {c["magic"]})  '
                     f'->  {args.out_dir}/{name}')
        if args.apply:
            os.makedirs(out_dir, exist_ok=True)
            with open(c['path'], 'rb') as src, open(dst, 'wb') as dst_fh:
                dst_fh.write(src.read())
            if sha(dst) != sha(c['path']):
                os.remove(dst)
                lines.append(f'    FAIL sha256 differs after copy; {dst} removed')
                refused += 1
                taken.discard(name)
                continue
            if os.path.getsize(c['path']) != c['bytes']:
                # the download resumed during the copy: the copy is a prefix of it
                os.remove(dst)
                lines.append(f'    FAIL {c["name"]} grew during the copy '
                             f'({c["bytes"]} -> {os.path.getsize(c["path"])} B); '
                             f'{dst} removed, claim it once it settles')
                refused += 1
                taken.discard(name)
                continue
            claims.append({'doi': doi, 'download': settled_name(
                               c['path'], sha(dst), c['bytes'], args.downloads_dir), 'installed':
                           os.path.relpath(dst, ROOT).replace(os.sep, '/'),
                           'bytes': c['bytes'], 'sha256': sha(dst),
                           'kind': kind, 'part': args.part,
                           'claimed_at': datetime.datetime.now().isoformat(timespec='seconds')})
        installed += 1

    if args.apply:
        os.makedirs(DATA, exist_ok=True)
        # write the whole ledger back, not just the part this run touches: a claim
        # run that rewrote `{'claims': …}` from scratch silently wiped every
        # `checked` verdict recorded before it (2 "no SI exists" DOIs were lost that
        # way on 2026-10-29 before this line existed)
        ledger['date'] = args.date
        ledger['out_dir'] = args.out_dir
        ledger['claims'] = claims
        json.dump(ledger, open(lp, 'w', encoding='utf-8'), indent=1,
                  ensure_ascii=False)
    lines.append(f'  {"installed" if args.apply else "planned"}: {installed} | '
                 f'refused/failed: {refused} | '
                 + (f'named files consumed: {len(args.name)}' if args.name
                    else f'unclaimed left in the window: {len(queue)}'))
    if not args.apply:
        lines.append('  nothing was written: add --apply, then extract with '
                     'extract_new.py --write and check identity with '
                     'verify_job_doi_identity.py')
    text = '\n'.join(lines)
    print(text)
    print(f'  verdict_intake: {"yes" if refused == 0 and installed > 0 else "no"}')
    sys.exit(0 if refused == 0 else 1)


if __name__ == '__main__':
    main()
