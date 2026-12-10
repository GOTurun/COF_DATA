# -*- coding: utf-8 -*-
"""Drive an entitled browser session for the pile no open channel reaches.

Two halves, because one half runs in a page and the other on disk:

  --js      prints one JavaScript function for the connected browser, holding the
            DOIs the manual download sheet says are still missing, in the order
            that frees the most database rows first. It starts the loop and
            returns at once; `--js-poll` prints the function that reads the
            report back. Run both on a page of the publisher you are entitled to
            (navigate there first) and write the poll output into
            数据文件/_entitled_batch_<tag>.json.
  --harvest the same folder scan for a batch whose report was lost: every file
            whose header is a real document is copied aside under its own hash
            for `intake_identity.py` to attribute from what the document prints.
  --ingest  reads that report back, matches every claimed document against the
            files Chrome actually wrote by SHA-256, and lands the ones that are
            real PDFs under their canonical name in the drop folder. Nothing is
            accepted on the filename: the hash has to be in the report, and the
            bytes have to start with %PDF (or PK, for an SI document).
  --install with --ingest: hand every landed file to `browser_intake.py`, which
            is the gate that owns the shelf, so one command covers a whole batch
            instead of one command per DOI pasted by hand.

Why the endpoint is `pdfdirect`: on 2026-10-30, logged in through PolyU's SAML,
`/doi/pdf/<doi>` and `/doi/pdf/<doi>?download=true` answered the **viewer wrapper**
(51139 B of `text/html`), `fetch()` of them from inside the page answered the same
wrapper, and only the URL the viewer itself loads - `/doi/pdfdirect/<doi>` -
came back `application/pdf`, `%PDF-1.6`, 14012111 B. A fetcher that asks the
printed PDF link instead of the one the viewer uses gets HTML and, if it names
the file `.pdf`, a body that opens in no reader.

Chrome writes a blob download here as `<uuid>.tmp`, so the download name cannot
carry the DOI and the hash is the only bridge from a file on disk back to the DOI
it was fetched for. That is also why a batch has to be reported before it is
ingested, and why an unreported file in Downloads is left alone.

Nothing in this script lands a document in the corpus, renames one, or touches
the database: `browser_intake.py` / `normalize_names.py` / `extract_new.py` stay
the only doors, and --ingest prints the command for them.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
import cofnames as C  # noqa: E402

# what the publisher's own viewer loads, per publisher - only what has been
# measured from an entitled session is listed
ENDPOINTS = {
    'wiley': '/doi/pdfdirect/{doi}',
}
OK_HEADS = ('%PDF', 'PK')
MIN_BYTES = 10 * 1024


def open_lines(sheet, kind, publisher, limit):
    """The sheet's own click lines, biggest row-count first, that this route serves."""
    rows = json.load(open(sheet, encoding='utf-8'))['rows']
    want = [r for r in rows
            if not r.get('closed_by') and not r.get('check_first')
            and r['kind'] == kind and r['publisher'].lower() == publisher.lower()
            and publisher.lower() in ENDPOINTS]
    want.sort(key=lambda r: (-len(r['rows']), r['doi']))
    return want[:limit] if limit else want


def js(items, publisher):
    """The page-side loop: fetch, check the header, hash, save, report.

    It runs in the background and returns at once, because the connector gives a
    call 15 s and twelve entitled PDFs take longer than that to fetch and hash; a
    function that awaits the whole loop comes back "timed out" and the report -
    the only thing that ties a `<uuid>.tmp` in Downloads to a DOI - is lost with
    it. The loop parks its records on `window.__entitled` and --js-poll reads them.
    """
    tpl = ENDPOINTS[publisher.lower()]
    payload = json.dumps([{'doi': r['doi'], 'name': r['target_name']}
                          for r in items], ensure_ascii=False)
    # __TOKENS__, not %-formatting or str.format: the body of this function is
    # JavaScript full of braces and of a literal `%PDF-` header test, and both
    # formatters read those as their own syntax.
    return (
        "async () => {\n"
        "  const items = __ITEMS__;\n"
        "  const tpl = __TPL__;\n"
        "  // Three states, not one: a batch can be running, finished and read,\n"
        "  // or finished and NOT read. The first version of this guard refused on\n"
        "  // `window.__entitled` alone, so after a batch completed the page kept\n"
        "  // saying `already_running` forever and the next --js looked like a dead\n"
        "  // route. Starting a batch while the last report has not been read would\n"
        "  // throw those (doi, sha256) pairs away, so that is the one thing still\n"
        "  // refused, and it says what to do instead.\n"
        "  if (window.__entitledRunning) {\n"
        "    return {already_running: true, done: window.__entitled.length,\n"
        "            of: window.__entitledOf};\n"
        "  }\n"
        "  if (window.__entitled && !window.__entitledRead) {\n"
        "    return {previous_batch_not_read: window.__entitled.length,\n"
        "            of: window.__entitledOf,\n"
        "            next: 'run the --js-poll function, save its output, ingest it, '\n"
        "                  + 'then start this batch'};\n"
        "  }\n"
        "  window.__entitled = []; window.__entitledOf = items.length;\n"
        "  window.__entitledRunning = true; window.__entitledRead = false;\n"
        "  (async () => {\n"
        "    for (const it of items) {\n"
        "      const rec = {doi: it.doi, name: it.name};\n"
        "      window.__entitled.push(rec);\n"
        "      try {\n"
        "        const r = await fetch(tpl.replace('{doi}', it.doi), {credentials:\n"
        "              'include', redirect: 'follow'});\n"
        "        const b = await r.arrayBuffer();\n"
        "        const head = String.fromCharCode(...new Uint8Array(b.slice(0, 5)));\n"
        "        if (head !== '%PDF-' && head.slice(0, 2) !== 'PK') {\n"
        "          rec.refused = head || 'empty'; rec.bytes = b.byteLength;\n"
        "          rec.type = r.headers.get('content-type'); rec.status = r.status;\n"
        "          continue;\n"
        "        }\n"
        "        const d = await crypto.subtle.digest('SHA-256', b);\n"
        "        rec.sha256 = [...new Uint8Array(d)].map(x => x.toString(16)\n"
        "                     .padStart(2, '0')).join('');\n"
        "        const url = URL.createObjectURL(new Blob([b], {type: r.headers.get(\n"
        "            'content-type') || 'application/pdf'}));\n"
        "        const a = document.createElement('a');\n"
        "        a.href = url; a.download = it.name; document.body.appendChild(a);\n"
        "        a.click(); a.remove();\n"
        "        rec.bytes = b.byteLength; rec.type = r.headers.get('content-type');\n"
        "        await new Promise(res => setTimeout(res, 800));\n"
        "      } catch (e) { rec.error = String(e); }\n"
        "    }\n"
        "    window.__entitledRunning = false;\n"
        "  })();\n"
        "  return {started: items.length};\n"
        "}"
    ).replace('__ITEMS__', payload).replace('__TPL__', json.dumps(tpl))


POLL = (
    "() => { if (!window.__entitled) return {started: false};\n"
    "        window.__entitledRead = true;\n"
    "        return {running: !!window.__entitledRunning,\n"
    "                done: window.__entitled.length, of: window.__entitledOf,\n"
    "                out: window.__entitled}; }"
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _records(report):
    """The batch's per-DOI records, from a file saved however the poll printed it.

    `--js-poll` answers `{running, done, of, out: [...]}`. The first version of
    `--ingest` read only a bare list, so saving the poll output straight from the
    browser was an error and trimming it by hand is how a record gets dropped
    without anybody noticing. Both spellings are read now.
    """
    doc = json.load(open(report, encoding='utf-8'))
    if isinstance(doc, dict):
        doc = doc.get('out') or doc.get('report') or []
    return doc


def ingest(report, out_dir, downloads, apply, kind=C.MAIN):
    """Every claimed document whose bytes are on disk, under its canonical name."""
    doc = _records(report)
    claims = [c for c in doc if c.get('sha256')]
    refused = [c for c in doc if not c.get('sha256')]
    by_hash = {}
    for path in glob.glob(os.path.join(downloads, '*')):
        if not os.path.isfile(path):
            continue
        try:
            by_hash.setdefault(sha256(path), []).append(path)
        except OSError:
            continue
    os.makedirs(out_dir, exist_ok=True)
    landed, missing, bad = [], [], []
    for c in claims:
        hits = by_hash.get(c['sha256'], [])
        if not hits:
            missing.append(c['doi'])
            continue
        # Chrome renames `<uuid>.tmp` to the requested name the moment a
        # download finalises, so a path this loop hashed can be gone by the
        # time it is opened. Re-check and drop the vanished candidates rather
        # than letting one rename abort the whole batch.
        hits = [h for h in hits if os.path.exists(h)]
        if not hits:
            missing.append(c['doi'])
            continue
        src = max(hits, key=os.path.getsize)
        head = open(src, 'rb').read(5)
        if not any(head.startswith(h.encode()) for h in OK_HEADS) \
                or os.path.getsize(src) < MIN_BYTES:
            bad.append((c['doi'], head[:5].decode('latin1'), os.path.getsize(src)))
            continue
        name = c['name'] or C.name_for(c['doi'], kind, '.pdf')
        C.assert_canonical(name)
        dst = os.path.join(out_dir, name)
        # read the slot before writing it: after `copyfile` the file always
        # exists, so asking afterwards made every line say "already" and hid
        # the one case worth showing - a batch re-run over a drop folder.
        was_there = os.path.exists(dst)
        if apply:
            shutil.copyfile(src, dst)
        landed.append((c['doi'], name, os.path.getsize(src),
                       'already' if was_there else 'copy'))
    print('reported=%d refused_by_header=%d matched_on_disk=%d unmatched=%d '
          'bad_header=%d | out=%s%s'
          % (len(claims), len(refused), len(landed), len(missing), len(bad),
             os.path.relpath(out_dir, ROOT).replace(os.sep, '/'),
             '' if apply else ' (dry run - nothing copied)'))
    for r in refused:
        print('   NOT A DOCUMENT', r['doi'], r.get('type'), r.get('bytes'),
              repr(r.get('refused') or r.get('error'))[:60])
    for d, n, size, how in landed:
        print('  %s %s %d B -> %s' % ('LANDED ' if apply else 'would land', d, size, n))
    for d in missing:
        print('   NOT ON DISK', d, '(no file in Downloads carries that hash)')
    for d, head, size in bad:
        print('   BAD HEADER', d, repr(head), size)
    if landed and apply:
        # `--reconcile` only prints the NEW/HELD/DUP ledger; the install is the
        # same command without it. Saying otherwise sent a person to run a
        # command that copies nothing and then wonder why the shelf was empty.
        print('next: add --install to this command to hand every landed file to '
               'browser_intake.py, or run it per DOI: python 工作_si_main/'
               'browser_intake.py --downloads-dir %s --doi <doi> --name <name> '
               '--%s --apply, then extract_new.py --write'
               % (os.path.relpath(out_dir, ROOT).replace(os.sep, '/'),
                  'si' if kind == C.SI else 'main'))
    print('verdict_ingest: %s' % ('yes' if landed and not missing and not bad else
                                  'partial - see the lines above'))
    return landed


def install(landed, out_dir, kind):
    """Hand each landed file to `browser_intake.py`, the one gate that decides
    whether the corpus holds those bytes.

    Three batches in a row were run by copy-pasting the printed command per DOI,
    and a person repeating a command line is where a typo becomes a file in the
    wrong folder, so the loop lives here. `browser_intake` is still the only thing
    that writes into the shelf: this passes the file over and reports the verdict,
    it does not move anything itself.
    """
    import subprocess

    script = os.path.join(HERE, 'browser_intake.py')
    flags = ['--si'] if kind == C.SI else ['--main']
    ok, bad = 0, []
    for doi, name, _size, _how in landed:
        if not os.path.exists(os.path.join(out_dir, name)):
            bad.append((doi, 'not in the drop folder'))
            continue
        cmd = [sys.executable, script, '--downloads-dir',
               os.path.relpath(out_dir, ROOT), '--doi', doi, '--name', name]
        cmd += flags + ['--apply']
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        tail = [ln for ln in (r.stdout or '').splitlines() if 'installed:' in ln]
        if r.returncode == 0 and 'refused/failed: 0' in ' '.join(tail):
            ok += 1
        else:
            bad.append((doi, ' '.join(tail) or (r.stderr or '').strip()[:90]))
    print('install: %d/%d handed to browser_intake and accepted%s'
          % (ok, len(landed), '' if not bad else ' - see below'))
    for doi, why in bad:
        print('   NOT INSTALLED %s %s' % (doi, why))
    print('  verdict_install: %s' % ('yes' if ok and not bad else 'partial'))
    if ok:
        check_landed(out_dir, landed)
        print('next: python 工作_si_main/extract_new.py --write, then re-run '
              'manual_download_sheet.py --date <new> (the sheet is a snapshot of '
              'the corpus, and the corpus just changed)')
    return ok


def check_landed(out_dir, landed):
    """Ask each document the batch just installed what its own DOI is.

    `pdfdirect` answers the DOI it is given, and a Wiley DOI is not always an
    article: `10.1002/anie.202081161` returned a valid 1.2 MB `%PDF` that starts
    with the text of `10.1002/anie.201916450`, because it is that article's
    *frontispiece* - a real journal-article record in Crossref with no synthesis
    in it. Header, size and sha256 all pass on such a file; only the document's
    own printed DOI says what it is. So the batch re-reads the drop folder it
    just filled with `intake_identity.py`, which is the tool that already knows
    how to do that, and reports any name the document disagrees with.
    """
    import subprocess

    script = os.path.join(HERE, 'intake_identity.py')
    report = os.path.join(DATA, '_entitled_identity_%s.json'
                          % time.strftime('%Y%m%d'))
    r = subprocess.run([sys.executable, script, '--dir',
                        os.path.relpath(out_dir, ROOT), '--pages', '2',
                        '--offline', '--out', os.path.relpath(report, ROOT)],
                       cwd=ROOT, capture_output=True, text=True)
    try:
        rows = json.load(open(report, encoding='utf-8'))['rows']
    except (OSError, ValueError, KeyError):
        print('  identity: could not read %s (%s)'
              % (os.path.basename(report), (r.stderr or '').strip()[:80]))
        return
    mine = {os.path.basename(n) for _d, n, _s, _h in landed}
    dispute = [x for x in rows if os.path.basename(x.get('file') or '') in mine
               and x.get('verdict') not in ('self-agrees', 'unproven')]
    print('  identity: %d document(s) read, %d of this batch disagree with the '
          'name they were installed under' % (len(rows), len(dispute)))
    for x in dispute:
        print('     %s says %s -> prints %s' % (os.path.basename(x['file']),
                                                x['verdict'],
                                                ', '.join((x.get('printed') or [])[:3])))
    if dispute:
        print('     next: fix_cache_doi.py re-attributes on the printed DOI, and '
              'needs Crossref corroboration; a frontispiece or TOC item that no row '
              'cites is retire_caches.py business, not a body')
    print('  verdict_identity: %s' % ('yes' if not dispute else 'see above'))


def harvest(downloads, out_dir, apply, max_age_minutes=90):
    """Pick up the documents a lost page report left behind.

    The report of (doi, sha256) is what normally ties a file in Downloads to the
    DOI it was fetched for. When the browser call dies - a batch longer than the
    connector's 15 s, a closed tab - Chrome still has the bytes, under a name that
    says nothing. Those files are not thrown away and not trusted by name either:
    each fresh PDF is copied aside, and `intake_identity.py --identify` decides
    what it is from the DOI the document prints itself. `browser_intake.py
    --reconcile` then still has the last word on whether the corpus holds those
    bytes already.
    """
    os.makedirs(out_dir, exist_ok=True)
    out, skipped, seen = [], [], set()
    for path in sorted(glob.glob(os.path.join(downloads, '*'))):
        if not os.path.isfile(path):
            continue
        size = os.path.getsize(path)
        if size < MIN_BYTES:
            continue
        with open(path, 'rb') as fh:
            head = fh.read(5)
        # PDF only, and fresh only. On 2026-10-30 the first version of this scan
        # took every file whose header began `PK` and copied 1.26 GB of the
        # *person's own* documents - two 600 MB zips, a cover letter, a manuscript
        # - into a project folder. A download folder is somebody's desk; the only
        # thing this route is entitled to sweep up is what it put there, and the
        # batch it puts there is a PDF, minutes ago.
        if not head.startswith(b'%PDF'):
            continue
        age_min = (time.time() - os.path.getmtime(path)) / 60.0
        if age_min > max_age_minutes:
            skipped.append((os.path.relpath(path, downloads), size,
                            round(age_min)))
            continue
        digest = sha256(path)
        if digest in seen:
            continue
        seen.add(digest)
        stem = os.path.splitext(os.path.basename(path))[0]
        name = '%s_%s.pdf' % (stem[:16], digest[:8])
        if apply:
            shutil.copyfile(path, os.path.join(out_dir, name))
        out.append((os.path.relpath(path, downloads), name, size,
                    head[:5].decode('latin1')))
    print('harvest: %d PDF(s) in %s taken, %d older than %d min left where they are%s'
          % (len(out), downloads, len(skipped), max_age_minutes,
             '' if apply else ' (dry run - nothing copied)'))
    for src, size, age in skipped:
        print('   TOO OLD  %s %d B, %d min' % (src, size, age))
    for src, name, size, head in out:
        print('   %s %s %10d B  head=%r' % ('HARVEST' if apply else 'would take',
                                            src, size, head))
    if out:
        print('next: python 工作_si_main/intake_identity.py --dir %s --identify'
              % os.path.relpath(out_dir, ROOT).replace(os.sep, '/'))
    print('verdict_harvest: %s' % ('yes' if out else 'nothing to take'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sheet', default='')
    ap.add_argument('--kind', default='main', choices=['main', 'SI'])
    ap.add_argument('--publisher', default='Wiley')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--js', action='store_true', help='print the browser function')
    ap.add_argument('--js-poll', action='store_true',
                    help='print the function that reads the batch report back')
    ap.add_argument('--ingest', default='', metavar='REPORT.json')
    ap.add_argument('--install', action='store_true',
                    help='with --ingest: hand each landed file to browser_intake.py '
                         'for the shelf, instead of printing one command per DOI '
                         'for a person to paste twelve times')
    ap.add_argument('--harvest', action='store_true',
                    help='take the documents Downloads holds but no report claims')
    ap.add_argument('--max-age-minutes', type=int, default=90,
                    help='harvest only: a download folder is somebody else\'s '
                         'desk too; older files are not ours to take')
    ap.add_argument('--out', default='')
    ap.add_argument('--downloads', default=os.path.expanduser('~/Downloads'))
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--date', default='')
    a = ap.parse_args()
    date = a.date or max(glob.glob(os.path.join(DATA, '_manual_download_sheet_*.json')),
                         key=os.path.getmtime).rsplit('_', 1)[1].split('.')[0]
    sheet = a.sheet or os.path.join(DATA, '_manual_download_sheet_%s.json' % date)
    out_dir = a.out or os.path.join(ROOT, '工作_si_main', 'manual_intake_%s' % date)
    if a.ingest:
        landed = ingest(a.ingest, out_dir, a.downloads, a.apply,
                        kind=C.SI if a.kind == 'SI' else C.MAIN)
        if a.install and a.apply and landed:
            install(landed, out_dir, a.kind)
        return landed
    if a.harvest:
        return harvest(a.downloads, out_dir, a.apply, a.max_age_minutes)
    if a.js_poll:
        print(POLL)
        return
    items = open_lines(sheet, a.kind, a.publisher, a.limit)
    if not items:
        print('no open %s line for %s in %s - the route is %s'
              % (a.kind, a.publisher, os.path.basename(sheet),
                 ', '.join(sorted(ENDPOINTS))))
        print('verdict_batch: empty')
        return
    print('batch: %d %s line(s) for %s, %d row(s) waiting, endpoint %s'
          % (len(items), a.kind, a.publisher, sum(len(r['rows']) for r in items),
             ENDPOINTS[a.publisher.lower()]))
    for r in items[:8]:
        print('   %s  %d 行' % (r['doi'], len(r['rows'])))
    if len(items) > 8:
        print('   ... %d more' % (len(items) - 8))
    if not a.js:
        print('(pass --js for the browser function)')
        return
    print('\n```js\n%s\n```\n' % js(items, a.publisher))
    print('run it on a page of the publisher (it returns at once and keeps going),')
    print('then read the report back with --js-poll, and write that output to')
    print('  %s' % os.path.join(DATA, '_entitled_batch_%s_%s.json'
                                % (a.publisher.lower(), date)))
    print('  python 工作_si_main/entitled_pdf_batch.py --ingest <that file> --apply')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
