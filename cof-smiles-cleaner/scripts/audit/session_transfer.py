# -*- coding: utf-8 -*-
"""Land a document through the signed-in browser session without a save dialog.

The entitled half of the corpus - Wiley, ACS, RSC, Science - is behind either a
Cloudflare challenge or an institutional session, so it can only come from the
browser the user is logged into. That used to mean a person: the webview raises a
native "where do I save this" prompt, which nobody answers at night, and the queue
sat until morning.

Measured on 2026-10-31, the prompt is not needed. The article page's own
`action/downloadSupplement?...&file=...` link answers a same-origin `fetch()` from
inside the logged-in page with `200` / `application/pdf` / 3 410 965 bytes starting
`%PDF-1.5`, while the *article HTML* fetch returns 403 - so the transfer works on
the file endpoints, and it works unattended. The bytes leave the page as base64
through the browser tool's `filePath` argument, which writes to disk instead of
into the conversation.

This tool is the local half of that route, and deliberately only that half:

  * `--plan` prints the worklist - which DOIs the manual sheet still owes a click
    for, the page to open, the JS to run, and the `.b64` path to write - so the
    browser leg never invents a URL or a filename of its own;
  * `--land` turns one `.b64` back into bytes, refuses anything that is not a
    document (magic byte + size floor, the same floor the fetchers use), refuses a
    part the corpus already holds, stages it in the downloads folder, and hands it
    to `browser_intake.py`, which owns the canonical name and the ledger.

What it never does: solve a challenge, type a credential, name a corpus file
itself, or skip the intake manifest. A file that arrives this way is claimed exactly
like one a person saved by hand.

Usage:
  python 工作_si_main/session_transfer.py --plan [--publisher Wiley] [--kind SI] [--limit 20]
  python 工作_si_main/session_transfer.py --land --doi 10.1002/smll.202003970 --kind SI \
      --b64 ~/Downloads/qoder_transfer.b64 [--name smll202003970-sup-0001-SuppMat.pdf] [--apply]
"""
import argparse
import base64
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
WORK = os.path.join(ROOT, '工作_si_main')
sys.path.insert(0, WORK)
sys.stdout.reconfigure(encoding='utf-8')

import textindex as T                                       # noqa: E402

MAGIC = (b'%PDF', b'PK\x03\x04', b'\xd0\xcf\x11\xe0')       # pdf, zip, OLE
MIN_BYTES = 10 * 1024
DOWNLOADS = os.path.join(os.path.expanduser('~'), 'Downloads')

# The browser tool caps one page-context call at 15 s. Measured on 2026-10-31: a
# single 12 268 560 B SI transfers inside that cap, an article's whole file set
# wrapped in one JSON return does not. So the page-context work is two calls -
# a link list, then one file each - and `--bundle` is only for a small set.
#
# The link list is not Wiley-only. Measured the same night on the ACS side,
# `pubs.acs.org/<journal>/article-supplement/<resourceId>/pdf/<file-stem>/` answers
# the same same-origin fetch with 200 / application/pdf / 7 921 145 B starting
# `%PDF-1.5` and a `content-disposition` naming `ja3c10691_si_001.pdf` - and the
# logged-in profile reaches it without a challenge. So both spellings of
# "this article's supplementary file" are listed, from either platform.
LIST_JS = ("() => { const seen = {}; "
           "for (const a of document.querySelectorAll('a')) { "
           "const h = a.href || ''; "
           "if (/downloadSupplement|article-supplement|\\/doi\\/suppl\\//.test(h)) "
           "seen[h] = (a.textContent || '').trim().slice(0, 70); } "
           "return {title: document.title.slice(0, 60), links: seen}; }")

FILE_JS = ("async () => { const r = await fetch(%s, {credentials: 'include'}); "
           "if (!r.ok) return 'HTTP ' + r.status + ' ' + "
           "(r.headers.get('content-type') || ''); "
           "const b = new Uint8Array(await r.arrayBuffer()); let s = ''; "
           "for (let i = 0; i < b.length; i += 0x8000) "
           "s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); "
           "return btoa(s); }")

# one call that returns every file of an article as one JSON string - only safe for
# a set small enough to finish inside the 15 s cap
BUNDLE_JS = r"""async () => {
  const want = %s;
  const out = {page: location.href, title: document.title.slice(0, 120), files: []};
  const seen = {};
  for (const a of document.querySelectorAll('a')) {
    const h = a.href || '';
    const isSuppl = /downloadSupplement|article-supplement|\/doi\/suppl\//.test(h);
    const isPdf = /\\/doi\\/pdf\\//.test(h);
    if ((isSuppl && want.indexOf('SI') >= 0) || (isPdf && want.indexOf('main') >= 0)) {
      if (!seen[h]) { seen[h] = 1;
        out.files.push({kind: isPdf ? 'main' : 'SI',
                        url: h, name: (a.textContent || '').trim().slice(0, 80)}); }
    }
  }
  for (const f of out.files) {
    try {
      const r = await fetch(f.url, {credentials: 'include'});
      if (!r.ok) { f.err = 'HTTP ' + r.status + ' ' + (r.headers.get('content-type') || ''); continue; }
      const b = new Uint8Array(await r.arrayBuffer());
      f.bytes = b.length; f.ct = r.headers.get('content-type');
      let s = '';
      for (let i = 0; i < b.length; i += 0x8000)
        s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
      f.b64 = btoa(s);
    } catch (e) { f.err = '' + e; }
  }
  return JSON.stringify(out);
}"""


def js_for(kind, url=None):
    """The page-context code to run, printed rather than retyped, so the browser leg
    and the local leg can never drift apart on what a transfer looks like."""
    if url:
        return FILE_JS % json.dumps(url)
    if kind == 'links':
        return LIST_JS
    return BUNDLE_JS % json.dumps(['SI', 'main'] if kind == 'both' else [kind])



def sheet_rows(path):
    d = json.load(open(path, encoding='utf-8'))
    return d['rows'] if isinstance(d, dict) else d


def absent_si_ledger():
    """Every DOI the browser leg has already answered "this paper has no SI" for.

    The intake ledger's `checked` list is the only record that a click happened and
    nothing was there. A plan that reads the queue but not the ledger re-asks for the
    same dead DOIs forever - on 2026-10-31 the Wiley plan still showed 8 lines after
    all 8 had been measured si-absent at 01:23-01:37, because the answer was written
    to one file and the question read another.
    """
    out = {}
    for p in sorted(glob.glob(os.path.join(DATA, '_browser_intake_*.json'))):
        try:
            d = json.load(open(p, encoding='utf-8'))
        except (OSError, ValueError) as exc:
            print('  ledger unread: %s (%s)' % (os.path.basename(p), exc))
            continue
        for c in (d.get('checked') or []):
            if c.get('status') == 'si-absent' and c.get('doi'):
                out[c['doi']] = '%s %s' % (os.path.basename(p),
                                           (c.get('evidence') or '')[:70])
    return out


def held(doi, kind):
    """The cache the corpus already has for this DOI's SI (or article), if any.

    `--land` refuses to re-land a document whose text is already here, so a plan
    that does not ask the same question plans work that cannot be done: on
    2026-10-31, after the ACS and RSC legs had landed 47 files, `--plan` still
    listed 74 lines, several of them the DOIs that had just been transferred.

    Both spellings are checked, because a publisher writes an RSC DOI upper-case
    (`10.1039/C7CC05172G`) and the sheet carries it lower-case, and the stem is
    the DOI with `/` swapped - case is not normalised anywhere in the name.
    """
    for form in (doi, (doi or '').lower(), (doi or '').upper()):
        got = T.texts(form, T.SI if kind == 'SI' else T.MAIN)
        if got:
            return got
    return []


def plan(a):
    path = a.sheet or sorted(glob.glob(os.path.join(
        DATA, '_manual_download_sheet_*.json')))[-1]
    rows = sheet_rows(path)
    absent = absent_si_ledger()
    need = [r for r in rows if not r.get('closed_by') and not r.get('check_first')
            and (not a.publisher or r.get('publisher') == a.publisher)
            and (a.kind in ('', 'both', 'links') or r.get('kind') == a.kind)]
    answered = [r for r in need if r.get('kind') == 'SI' and r['doi'] in absent
                and not a.show_absent]
    need = [r for r in need if r not in answered]
    onhand = [r for r in need if held(r['doi'], r.get('kind') or 'SI')
              and not a.show_held]
    need = [r for r in need if r not in onhand]
    need.sort(key=lambda r: -len(r.get('rows') or []))
    print('plan from %s: %d line(s) still needing a browser click' % (path, len(need)))
    print('  %d open line(s) are already answered by the intake ledger '
          '(%d DOI(s) recorded si-absent)%s'
          % (len(answered), len(absent),
             ' - pass --show-absent to list them' if answered else ''))
    print('  %d open line(s) are already in the corpus - the text is on disk, '
          'so --land would refuse them%s'
          % (len(onhand), ' - pass --show-held to list them' if onhand else ''))
    for r in need[:a.limit]:
        print('\n%s  %s  %d row(s)' % (r['doi'], r.get('kind'), len(r.get('rows') or [])))
        print('  page    https://doi.org/%s' % r['doi'])
        print('  name    %s' % r.get('target_name'))
        for u in (r.get('urls') or [])[:3]:
            print('  link    %s' % u)
    if a.show_absent:
        for r in answered:
            print('\n%s  %s  %d row(s)  [answered]'
                  % (r['doi'], r.get('kind'), len(r.get('rows') or [])))
            print('  ledger  %s' % absent.get(r['doi'], 'no evidence recorded'))
    if a.show_held:
        for r in onhand:
            print('\n%s  %s  %d row(s)  [held]'
                  % (r['doi'], r.get('kind'), len(r.get('rows') or [])))
            print('  cache   %s' % ', '.join(os.path.basename(p) for p in held(
                r['doi'], r.get('kind') or 'SI')))
    print('\n  verdict_plan_lines: %d' % len(need))
    print('  verdict_ledger_answered: %d' % len(answered))
    print('  verdict_held_on_disk: %d' % len(onhand))


def _land_one(doi, kind, raw, a, part=0, src=''):
    head = raw[:4]
    if not any(raw.startswith(m) for m in MAGIC):
        print('  refused: %s %s does not start with a document magic byte (%r) - '
              'an error page is not evidence' % (doi, kind, head))
        return 'refused-magic'
    if len(raw) < a.min_bytes:
        print('  refused: %s bytes < --min-bytes %d' % (len(raw), a.min_bytes))
        return 'refused-small'
    have = T.texts(doi, T.SI if kind == 'SI' else T.MAIN)
    if have and not a.force:
        print('  already held: %s %s text is in the corpus (%s) - not re-landing'
              % (doi, kind, os.path.basename(have[0])))
        return 'already-held'
    os.makedirs(a.staging, exist_ok=True)
    stem = doi.replace('/', '_').replace('\\', '_')
    staged = os.path.join(a.staging, 'COF_transfer_%s_%s%s' % (stem, kind, a.ext))
    with open(staged, 'wb') as f:
        f.write(raw)
    cmd = [sys.executable or 'python', os.path.join(WORK, 'browser_intake.py'),
           '--doi', doi, '--name', os.path.basename(staged),
           '--downloads-dir', a.staging, '--out-dir', a.out_dir,
           '--main' if kind != 'SI' else '--si']
    if part:
        cmd += ['--part', str(part)]
    if a.apply:
        cmd.append('--apply')
    print('  staged -> %s (%d bytes, magic %s)' % (staged, len(raw), head))
    rc = subprocess.call(cmd, cwd=ROOT)
    if a.apply and rc == 0:
        for p in (staged, src):
            if p and os.path.exists(p):
                os.remove(p)
        return 'landed'
    return 'staged'


def land(a):
    if not (a.doi and a.b64):
        sys.exit('--land needs --doi and --b64')
    src = os.path.abspath(os.path.expanduser(a.b64))
    blob = open(src, 'rb').read()
    try:
        raw = base64.b64decode(blob)
    except Exception as exc:
        # The page-context function returns bare base64 on success and a status
        # string on failure, and `filePath` saves whichever it got. Measured on
        # 2026-10-31 against ACS: a run of back-to-back supplement fetches raises a
        # 403 that answers 200 again seconds later, so "Incorrect padding" here is a
        # re-fetch instruction, not a dead DOI.
        sys.exit('--b64 %s is not base64 (%s). Its bytes are %r - the page returned '
                 'a status string, not file bytes. Re-run the same fetch and land '
                 'again; a 403 in this position was measured as transient.'
                 % (src, exc, blob[:80]))
    print('land %s %s' % (a.doi, a.kind))
    print('  verdict_transfer: %s' % _land_one(a.doi, a.kind, raw, a,
                                               part=a.part, src=src))


def bundle(a):
    """One article page -> every file it offered, landed in part order."""
    if not (a.doi and a.b64):
        sys.exit('--bundle needs --doi and --b64 (the JSON the page wrote)')
    src = os.path.abspath(os.path.expanduser(a.b64))
    d = json.load(open(src, encoding='utf-8'))
    files = d.get('files') or []
    print('bundle %s\n  page  %s\n  title %s\n  files %d'
          % (a.doi, d.get('page'), d.get('title'), len(files)))
    tally, part = {}, 0
    for f in files:
        kind = f.get('kind') or 'SI'
        if not f.get('b64'):
            print(' [%d] %s %s -> %s' % (part + 1, kind, f.get('name'),
                                         f.get('err') or 'no bytes returned'))
            tally['fetch-failed'] = tally.get('fetch-failed', 0) + 1
            continue
        part += 1
        print(' [%d] %s %s (%s B)' % (part, kind, f.get('name'), f.get('bytes')))
        v = _land_one(a.doi, kind, base64.b64decode(f['b64']), a,
                      part=part if (kind == 'SI' and len(files) > 1) else 0)
        tally[v] = tally.get(v, 0) + 1
    print('  verdict_bundle: %s' % (tally or {'no files on page': 1}))
    if a.apply and os.path.exists(src):
        os.remove(src)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--land', action='store_true')
    ap.add_argument('--bundle', action='store_true',
                    help='the --b64 path holds the JSON one article page returned '
                         '(its own file list plus every file as base64); land each')
    ap.add_argument('--js', action='store_true',
                    help='print the page-context function to run for one article')
    ap.add_argument('--sheet', default='')
    ap.add_argument('--publisher', default='')
    ap.add_argument('--kind', default='SI',
                    choices=['SI', 'main', 'both', 'links', ''])
    ap.add_argument('--url', default='',
                    help='with --js: the file link to transfer, so the printed '
                         'function is the one this DOI needs and not an example')
    ap.add_argument('--limit', type=int, default=40)
    ap.add_argument('--show-absent', action='store_true',
                    help='with --plan: also print the lines the intake ledger '
                         'already answered si-absent, with the recorded evidence')
    ap.add_argument('--show-held', action='store_true',
                    help='with --plan: also print the lines whose document text is '
                         'already in the corpus, naming the cache that holds it')
    ap.add_argument('--doi', default='')
    ap.add_argument('--b64', default='')
    ap.add_argument('--part', type=int, default=0)
    ap.add_argument('--ext', default='.pdf', help='suffix of the staged file')
    ap.add_argument('--min-bytes', type=int, default=MIN_BYTES)
    ap.add_argument('--staging', default=DOWNLOADS)
    ap.add_argument('--out-dir', default=os.path.join('工作_si_main', 'pdf'))
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    if a.js:
        print(js_for(a.kind or 'SI', a.url or None))
    elif a.plan:
        plan(a)
    elif a.bundle:
        bundle(a)
    elif a.land:
        land(a)
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
