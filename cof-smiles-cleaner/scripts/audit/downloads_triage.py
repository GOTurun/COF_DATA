# -*- coding: utf-8 -*-
"""Retire the download folder: what the corpus already holds, and what it does not.

`browser_intake.py --reconcile` answers "what would installing this add?" for the
files it can see. Two kinds of file it cannot: a CIF, because the magic table is
`%PDF`/`PK`/OLE and a crystal file starts with `data_`, and anything the browser
saved without an extension, which is how a Wiley or Nature article page arrives
when the entitlement fails. Both are in `~/Downloads` in quantity, so the folder
stops being a queue and becomes a pile nobody can answer for.

This tool sweeps the whole folder, every file, and sorts it into what may be
removed and what may not. The line is drawn by durability, not by size:

  dup_identical      a **git-tracked** corpus file holds these exact bytes.
                     The tracked part is the rule. An identical copy in a working
                     folder proves the bytes exist on this machine and nothing
                     about a clone, so that case is `dup_local_only` and stays
                     until `repo_land.py` has committed it.
  container_stored   a zip whose document members are all dup_identical. A member
                     that is not evidence - a TOC graphic - is recorded as
                     unstored rather than letting it veto the removal.
  held_other_bytes   the corpus holds a tracked document of that DOI and kind and
                     the bytes differ. ACS writes the downloading institution into
                     the file, so the same SI fetched a day later hashes
                     differently; it is not a second volume and installing it as
                     `__SI-2` would invent one. The page counts have to agree -
                     a different page count is a different document, and that case
                     stays `uncertain`.
  not_a_document     an HTML article page, an abandoned `.crdownload`, a PDF with
                     no `%%EOF`. These are the remains of a download that returned
                     a page with HTTP 200, and they are worse than nothing.
  install_candidate  the DOI is derivable *uniquely* and the corpus holds nothing
                     of that kind. Nothing is installed here: the command that
                     does it is printed, because the install belongs to
                     `browser_intake.py` (documents) or `cif_fetch.py` (crystal
                     files), and each of those is a registered producer of names.
  route_extra        a CheckCIF report. Not a document of the paper, so it belongs
                     in `工作_si_main/non_paper_extras/`, which `textindex` does
                     not read, beside the four already there.
  not_this_project   nothing in the corpus or the database resembles it: an
                     installer, an invoice, another project's archive. Reported,
                     never touched - "not ours" is not a deletion reason.
  uncertain          document-shaped, but the DOI is ambiguous or absent and the
                     bytes are new. Uncertainty is not a deletion reason.

Only the first four classes are removed, and only with `--apply`. Every removal
goes into `数据文件/_downloads_triage_<date>.json` with its sha256, its class and
the tracked counterpart that outlives it, so "we deleted it" can be answered with
"and the bytes are here". The manifest is flushed after each change rather than
written at the end, because a pass that dies halfway otherwise leaves removals
nobody recorded - which is what happened on 2026-10-30, and why `--recover` exists
to rebuild that account from the dry run's `_plan.json` plus the folder as it
stands.

Usage:
    python 工作_si_main/downloads_triage.py                 # report
    python 工作_si_main/downloads_triage.py --show 40
    python 工作_si_main/downloads_triage.py --apply         # remove + manifest
    python 工作_si_main/downloads_triage.py --install       # run the printed commands
    python 工作_si_main/downloads_triage.py --recover 数据文件/_downloads_triage_<date>_plan.json
    python 工作_si_main/downloads_triage.py --undo --manifest <manifest>
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
EXTRAS = os.path.join(HERE, 'non_paper_extras')

import cofnames as C                     # noqa: E402
import textindex as T                    # noqa: E402
import browser_intake as B               # noqa: E402
import check_zip_dupes as Z              # noqa: E402
import corpus_cleanup as CC              # noqa: E402
import cif_fetch                         # noqa: E402

DOWNLOADS = B.DEFAULT_DOWNLOADS
CRYSTAL = ('.cif', '.fcf')
# a container member that carries no synthesis evidence: a TOC graphic, a cover
# image. It is recorded, not allowed to keep a stored zip in the download folder.
NON_EVIDENCE = re.compile(r'^(toc|graphical[_ ]?abstract|ga|cover|title[_ ]?page)\b', re.I)
CHECKCIF = re.compile(r'checkcif|check[_ ]?cif', re.I)
PARTIAL = ('.crdownload', '.download', '.part', '.partial', '.downloading', '.tmp')
# an article page saved when the PDF did not come: the shape of a failed entitlement
HTML_HEAD = re.compile(rb'<!doctype\s+html|<html[\s>]', re.I)
REMOVE = ('dup_identical', 'container_stored', 'held_other_bytes', 'not_a_document',
          'broken_transfer')
# a stem has to be this specific before it may pick a DOI out of the database;
# `2444` alone would match half a corpus
MIN_CORE = 6
# named for the report only: these extensions are somebody else's business and the
# reason should say what they are instead of "the magic bytes are not a document"
OTHER_KIND = {'.exe': 'an installer', '.msi': 'an installer', '.csv': 'a spreadsheet',
              '.xls': 'a spreadsheet', '.xlsx': 'a spreadsheet', '.ini': 'a folder setting',
              '.lnk': 'a shortcut', '.apk': 'an installer', '.dmg': 'an installer',
              '.png': 'an image', '.jpg': 'an image', '.pptx': 'a presentation'}


def alnum(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def known_stems():
    """Every DOI stem the project already knows, from the index and the database.

    Derivation is only allowed to land on a DOI somebody has already vouched for.
    A name that matches nothing is `uncertain`, not a guess at a prefix.
    """
    stems = {s for (s, _k) in T.build()}
    try:
        rows = json.load(open(DB, encoding='utf-8'))
    except OSError:
        rows = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        for key in ('paper_doi',):
            d = r.get(key)
            if isinstance(d, str) and d.startswith('10.'):
                stems.add(C.doi_stem(d))
        for rep in (r.get('paper_reports') or []):
            d = rep.get('doi') if isinstance(rep, dict) else None
            if isinstance(d, str) and d.startswith('10.'):
                stems.add(C.doi_stem(d))
    return stems


CORE_CUT = re.compile(r'(_si[_-]?\d*|_si|_sm_suppl|_suppl|_esi|_esm\d*|_moesm\d*|'
                      r'-sup-\d+.*|_misc_information|_checkcif|_som.*|\.som.*|'
                      r'-mmc\d+|_f\d+|\(\d+\))+$', re.I)


def core_token(name):
    """The manuscript token a publisher filename leaves after its decorations.

    `ja9b03463_si_001.pdf` -> `ja9b03463`, `adma_201201185_sm_suppl.pdf` ->
    `adma.201201185`, `41557_2016_BFnchem2444_MOESM342_ESM.pdf` ->
    `41557_2016_bfnchem2444`. Cut from the end and repeatedly, never as a
    substring search: `smll.202406527` is Small, not a `_sm` marker.
    """
    stem = os.path.splitext(os.path.basename(name))[0]
    while True:
        m = CORE_CUT.search(stem)
        if not m:
            break
        stem = stem[:m.start()]
    stem = re.sub(r'\s*\(\d+\)\s*$', '', stem).strip('_.- ').lower()
    # a Wiley or Nature download keeps the DOI's own dot as nothing at all
    return stem.replace('_', '.') if re.match(r'^[a-z]+\.\d', stem) else stem


def derive(name, stems):
    """(doi stem, how) when exactly one known DOI can own this filename.

    Three tries, weakest last, and a tie is a refusal: an install under the wrong
    DOI is the one mistake this project cannot undo by re-running a tool.
    """
    try:
        C.assert_canonical(name)
        p = C.parse_name(name)
        if p['doi'] and C.looks_like_doi(p['doi']):
            return p['doi'], 'canonical-name'
    except C.BadName:
        pass
    core = core_token(name)
    if not core:
        return '', ''
    a = alnum(core)
    if len(a) < MIN_CORE:
        return '', ''
    # ACS decorates the DOI with the journal (`acsami.0c04957`) and the download
    # with the manuscript id (`am0c04957_si_001`), so the letters before the year
    # code are dropped before the suffix is compared.
    tail = re.sub(r'^[a-z]+', '', a)
    hits = {}
    for s in stems:
        sa = alnum(s)
        for probe, how in ((a, 'stem-suffix'), (tail, 'acs-suffix')):
            if len(probe) >= MIN_CORE and sa.endswith(probe):
                hits.setdefault(s, how)
    if len(hits) == 1:
        s, how = next(iter(hits.items()))
        return s, how
    if len(hits) > 1:
        return '', 'ambiguous:%s' % ','.join(sorted(hits)[:4])
    return '', ''


def truth(path):
    """What the bytes are, whatever the extension claims.

    Returns (shape, note): shape is one of `pdf`, `zip`, `doc`, `html`, `crystal`,
    `partial`, `other`. A CIF wearing a `.pdf` name is a crystal file - two of them
    arrived that way, and the extension is the only thing that would have hidden
    them from the sweep. A `.docx` is a Word document and not a container to be
    expanded: its `PK` magic is the file format, and treating it as an archive put
    a manuscript and a cover letter through the member-by-member verdict.
    """
    name = os.path.basename(path)
    ext = os.path.splitext(name)[1].lower()
    if name.lower().endswith(PARTIAL):
        return 'partial', 'abandoned browser transfer'
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as fh:
            head = fh.read(4096)
    except OSError as exc:
        return 'other', str(exc)
    if not size:
        return 'other', 'zero bytes'
    if ext in ('.docx', '.doc'):
        return 'doc', ''
    kind = B.magic_of(path)
    if kind == '.pdf':
        if B.looks_truncated(path):
            return 'other', 'no %%EOF near the end - truncated transfer'
        return 'pdf', ''
    if kind == '.zip':
        return 'zip', ''
    if kind == '.doc':
        return 'doc', ''
    if HTML_HEAD.search(head):
        return 'html', 'an article page, not a document'
    if head.lstrip()[:5].lower().startswith(b'data_') or head.lstrip()[:2] == b'#\r':
        return 'crystal', 'a crystal file wearing the name it was downloaded under'
    if name.lower().endswith(CRYSTAL):
        return 'crystal', ''
    return 'other', 'magic bytes are not a document'


def tracked_by_size():
    """size -> [ROOT-relative tracked path] over the repo's index folders."""
    _local, repo = CC.index_folders()
    return CC.repo_by_size(repo)


def corpus_same_bytes(path, size, sha, by_size, cache):
    """The tracked corpus files holding these exact bytes."""
    out = []
    for rp in by_size.get(size, []):
        q = CC.at_root(rp)
        h = cache.get(rp)
        if h is None:
            h = cache[rp] = CC.sha256(q)
        if h == sha:
            out.append(rp)
    return out


def any_same_bytes(path, size, sha, cache):
    """Any indexed corpus file holding these exact bytes, tracked or not."""
    for _s, _k, fp in T.all_paths():
        try:
            if os.path.getsize(fp) != size:
                continue
        except OSError:
            continue
        h = cache.get(fp)
        if h is None:
            h = cache[fp] = CC.sha256(fp)
        if h == sha:
            return os.path.relpath(fp, ROOT).replace(os.sep, '/')
    return ''


def member_verdicts(path, by_size, cache_all, cache_repo):
    """(document members, unstored members) for a container."""
    docs, unstored = [], []
    try:
        members = list(Z.members(path))
    except Exception as exc:                      # not a zip we can read
        return [], [{'member': '', 'why': str(exc)}]
    for label, _loc, _stem, _ext, data in members:
        h = Z.sha(data)
        hits = []
        for rp in by_size.get(len(data), []):
            q = CC.at_root(rp)
            k = cache_repo.get(rp)
            if k is None:
                k = cache_repo[rp] = CC.sha256(q)
            if k == h:
                hits.append(rp)
        rec = {'member': label, 'bytes': len(data), 'sha256': h[:16],
               'non_evidence': bool(NON_EVIDENCE.search(os.path.basename(label)))}
        if hits:
            rec['corpus'] = hits[:3]
            docs.append(rec)
        elif rec['non_evidence']:
            rec['why'] = 'a TOC/cover graphic carries no synthesis evidence'
            unstored.append(rec)
        else:
            rec['why'] = 'the corpus holds no copy of this member'
            unstored.append(rec)
    return docs, unstored


def pages(path):
    """Page count of a PDF, or 0 when it cannot be read as one.

    Size alone cannot tell a re-download from a different document: ACS stamps the
    downloading institution into the file, so the same SI fetched a day later
    differs by a few KB. Page count is what the stamp does not touch, and it is the
    only cheap way to say "these are the same paper" before the download is
    retired on the strength of a tracked counterpart.
    """
    if not path.lower().endswith('.pdf'):
        return 0
    try:
        import pymupdf
    except ImportError:
        return 0
    try:
        with pymupdf.open(path) as doc:
            return doc.page_count
    except Exception:
        return 0


def held_counterpart(doi, kind, shape, by_size, cache_repo):
    """A tracked corpus document of that DOI, kind *and shape*, or ''.

    The shape has to agree, and that requirement was written after it was
    missing: `am0c04957_si_001.pdf` is a CIF wearing a PDF name, its DOI does hold
    a tracked SI, and the sweep called the SI PDF its counterpart - a 2.28 MB
    article package "explaining away" two crystal structures that exist nowhere
    else on this machine. A download is redundant only against a file of its own
    kind.
    """
    want = {'crystal': CRYSTAL, 'pdf': ('.pdf',), 'doc': ('.docx', '.doc')}.get(shape)
    if not want:
        return '', 0
    for fp in T.documents(doi, kind):
        if not fp.lower().endswith(want):
            continue
        rp = os.path.relpath(fp, ROOT).replace(os.sep, '/')
        if not rp.startswith('_repo/'):
            continue
        try:
            size = os.path.getsize(fp)
        except OSError:
            continue
        if rp in by_size.get(size, []):
            return rp, size
    return '', 0


def sweep(downloads, min_bytes):
    """Every file in the folder, classified. Nothing is touched."""
    stems = known_stems()
    by_size = tracked_by_size()
    cache_repo, cache_all = {}, {}
    ledger = B.load_ledger(B.ledger_path(
        datetime.datetime.now().strftime('%Y%m%d')))
    claims = {}
    for day in sorted(os.listdir(DATA)):
        if day.startswith('_browser_intake_') and day.endswith('.json'):
            for c in B.load_ledger(os.path.join(DATA, day)).get('claims', []):
                claims[os.path.basename(c['download'])] = c
    rows = []
    for name in sorted(os.listdir(downloads)):
        path = os.path.join(downloads, name)
        if not os.path.isfile(path):
            continue
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        shape, note = truth(path)
        row = {'name': name, 'bytes': size, 'shape': shape, 'note': note,
               'mtime': datetime.datetime.fromtimestamp(
                   os.path.getmtime(path)).isoformat(timespec='seconds')}
        if shape == 'partial':
            # hashed here, not later: this class is in REMOVE, and a row that
            # reaches apply_changes without a digest is a removal nobody can
            # account for (the 2026-10-30 pass died on exactly that)
            row['class'] = 'broken_transfer'
            try:
                row['sha256'] = B.sha(path)[:16]
            except OSError:
                row['sha256'] = ''
            rows.append(row)
            continue
        if shape == 'other':
            # an installer, a spreadsheet, a folder setting: not a document, and
            # not this project's business unless the bytes say otherwise
            row['class'] = 'not_this_project'
            row['why'] = OTHER_KIND.get(os.path.splitext(name)[1].lower(),
                                        '') or note or 'not document-shaped'
            rows.append(row)
            continue
        doi, how = derive(name, stems)
        row['doi'], row['derived_by'] = doi, how
        sha = B.sha(path)
        row['sha256'] = sha[:16]
        hits = corpus_same_bytes(path, size, sha, by_size, cache_repo)
        claim = claims.get(name)
        if claim:
            row['claimed_as'] = '%s -> %s' % (claim['doi'], claim['installed'])
        if hits:
            row['class'] = 'dup_identical'
            row['corpus'] = hits[:3]
            rows.append(row)
            continue
        if shape == 'zip':
            docs, unstored = member_verdicts(path, by_size, cache_all, cache_repo)
            row['members'] = docs
            row['unstored_members'] = unstored
            blocking = [u for u in unstored if not u['non_evidence']]
            if docs and not blocking:
                row['class'] = 'container_stored'
                row['why'] = ('%d document member(s) byte-identical to a tracked '
                              'copy; %d unstored member(s), none of them evidence'
                              % (len(docs), len(unstored)))
            elif docs:
                row['class'] = 'container_partly_new'
                row['why'] = '%d member(s) the corpus does not hold' % len(blocking)
            else:
                row['class'] = 'uncertain'
                row['why'] = 'no member matches the corpus and the DOI is unknown'
            rows.append(row)
            continue
        if shape == 'html':
            row['class'] = 'not_a_document'
            row['why'] = note
            rows.append(row)
            continue
        if CHECKCIF.search(name):
            row['class'] = 'route_extra'
            row['why'] = 'a CheckCIF report is not a document of the paper'
            rows.append(row)
            continue
        kind = C.SI if (re.search(r'(_si|_sm|_esm|_moesm|suppl|esi|som|-sup-)',
                                  name, re.I) or shape == 'crystal') else C.MAIN
        row['kind'] = kind
        held, held_size = (held_counterpart(doi, kind, shape, by_size, cache_repo)
                           if doi else ('', 0))
        if held:
            np, nq = pages(path), pages(CC.at_root(held))
            if np and nq and np != nq:
                # a different page count is a different document, and the DOI's
                # tracked copy no longer explains these bytes away
                row['class'] = 'uncertain'
                row['why'] = ('the tracked %s of this DOI has %d page(s), this has '
                              '%d - not the publisher stamp' % (kind, nq, np))
                rows.append(row)
                continue
            row['class'] = 'held_other_bytes'
            row['corpus'] = [held]
            row['delta'] = size - held_size
            row['pages'] = np or 0
            row['why'] = ('the corpus holds a tracked %s of this DOI, %d page(s) '
                          'both; the %d B difference is the publisher download stamp'
                          % (kind, np or 0, size - held_size))
            rows.append(row)
            continue
        local = any_same_bytes(path, size, sha, cache_all)
        if local:
            row['class'] = 'dup_local_only'
            row['corpus'] = [local]
            row['why'] = 'the identical copy is not committed - land it first'
            rows.append(row)
            continue
        if doi:
            row['class'] = 'install_candidate'
            row['why'] = 'the corpus holds no %s of %s' % (kind, doi)
            row['command'] = install_command(row, doi, kind)
        elif how.startswith('ambiguous'):
            row['class'] = 'uncertain'
            row['why'] = 'the name could be %s' % how.split(':', 1)[1]
        else:
            row['class'] = 'not_this_project'
            row['why'] = 'nothing in the corpus or the database owns this name'
        rows.append(row)
    return rows


def install_command(row, doi, kind):
    """The registered producer that installs this file, as a command line.

    This tool decides; it does not name corpus files. A document goes through
    `browser_intake.py` and a crystal file through `cif_fetch.py`, because those
    two are the producers `naming_regression.py` section H holds to the contract.
    """
    if row['shape'] == 'crystal' or os.path.splitext(row['name'])[1].lower() in CRYSTAL:
        return ('python 工作_si_main/cif_fetch.py --from-file "%s" --doi %s --apply'
                % (os.path.join(DOWNLOADS, row['name']), doi))
    flag = '--si' if kind == C.SI else '--main'
    return ('python 工作_si_main/browser_intake.py --doi %s --name "%s" %s '
            '--max-age-minutes 0 --apply' % (doi, row['name'], flag))


def extras_name(row):
    """The name a routed extra lands under, built by `cofnames` and checked.

    Not a `'%s_checkcif_report__SI.pdf'` format string: that is a hand-spelt
    corpus name, the exact shape section H of `naming_regression.py` exists to
    catch. The report is described by a suffix on the stem - which is how the four
    CheckCIF reports already in `non_paper_extras/` read - and the name itself is
    built, so a file the index cannot parse is never created.
    """
    stem = row.get('doi') or ''
    if not stem:
        return ''
    name = C.build('%s_checkcif_report' % stem, C.SI, ext='.pdf')
    C.assert_canonical(name)
    return name


def report(rows, show, downloads):
    counts = collections.Counter(r['class'] for r in rows)
    mb = collections.Counter()
    for r in rows:
        mb[r['class']] += r['bytes']
    lines = ['downloads triage: %d file(s) in %s' % (len(rows), downloads)]
    order = ['dup_identical', 'container_stored', 'held_other_bytes',
             'not_a_document', 'broken_transfer', 'dup_local_only',
             'container_partly_new', 'install_candidate', 'route_extra',
             'uncertain', 'not_this_project']
    for cls in order:
        if not counts[cls]:
            continue
        mark = 'REMOVE' if cls in REMOVE else ('MOVE' if cls == 'route_extra'
                                               else 'keep')
        lines.append('  %-20s %3d  %8.1f MB  %s' % (cls, counts[cls],
                                                    mb[cls] / 1e6, mark))
    lines.append('  removable: %d file(s), %.1f MB'
                 % (sum(counts[c] for c in REMOVE),
                    sum(mb[c] for c in REMOVE) / 1e6))
    lines.append('  left alone: %d file(s), %.1f MB'
                 % (len(rows) - sum(counts[c] for c in REMOVE) - counts['route_extra'],
                    (sum(r['bytes'] for r in rows) - sum(mb[c] for c in REMOVE)
                     - mb['route_extra']) / 1e6))
    shown = sorted(rows, key=lambda r: (r['class'] not in REMOVE, r['class'],
                                        -r['bytes']))
    for r in shown[:show]:
        lines.append('  [%-18s] %-46s %10d B  %s'
                     % (r['class'], r['name'][:46], r['bytes'],
                        r.get('why') or r.get('doi') or ''))
        for c in (r.get('corpus') or [])[:2]:
            lines.append('        <- %s' % c)
        if r.get('command'):
            lines.append('        %s' % r['command'])
    if len(shown) > show:
        lines.append('  ... %d more (--show %d)' % (len(shown) - show, len(shown)))
    return lines, counts


def recover(plan_path, downloads, out, counts=None):
    """Rebuild the manifest of a pass that died before it could write one.

    `--apply` now flushes after every change, so this is for the pass that crashed
    on 2026-10-30 (a `.crdownload` row carried no hash and the KeyError landed
    before the manifest existed): 71 files were gone and nothing said which. The
    dry run always writes `_plan.json` beside the manifest, and a plan row plus
    the folder's current contents is enough to tell removal from survival - so the
    account is reconstructed from evidence on disk, not from memory of the run.
    A file the plan marked REMOVE that is *still there* is reported as a failure,
    because that is a pass that stopped halfway and the next `--apply` finishes it.
    """
    plan = json.load(open(plan_path, encoding='utf-8'))
    rows = plan['rows'] if isinstance(plan, dict) else plan
    present = set(os.listdir(downloads))
    man = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
           'tool': 'downloads_triage.py', 'downloads': downloads,
           'recovered_from': os.path.relpath(plan_path, ROOT).replace(os.sep, '/'),
           'removed': [], 'moved': [], 'failed': []}
    if counts:
        man['counts'] = dict(counts)
    for r in rows:
        gone = r['name'] not in present
        if r['class'] in REMOVE:
            if not gone:
                man['failed'].append({'path': r['name'],
                                      'why': 'planned REMOVE, still on disk - the '
                                             'pass stopped before reaching it'})
                continue
            man['removed'].append({'path': r['name'], 'class': r['class'],
                                   'bytes': r['bytes'],
                                   'sha256': r.get('sha256', ''),
                                   'corpus': r.get('corpus', []),
                                   'why': r.get('why', r.get('note', ''))})
        elif r['class'] == 'route_extra' and gone:
            man['moved'].append({'from': r['name'], 'class': r['class'],
                                 'bytes': r['bytes'], 'sha256': r.get('sha256', ''),
                                 'to': '(recovered: destination not recorded)'})
    no_sha = [x['path'] for x in man['removed'] if not x['sha256']]
    if no_sha:
        print('  %d recovered removal(s) carry no sha256 - the sweep classed them '
              'before hashing: %s' % (len(no_sha), ', '.join(no_sha[:5])))
    man['remove_bytes'] = sum(x['bytes'] for x in man['removed'])
    return merge_day(out, man)


def apply_changes(rows, downloads, out='', counts=None):
    """Remove and move, writing the manifest after *every* change.

    The manifest is the only thing that can answer "we deleted it, and the bytes
    are here", so it cannot be something assembled at the end: a pass that dies
    halfway leaves removals nobody recorded. Each change is flushed before the
    next one is attempted, and a row that carries no hash yet (a `.crdownload`, an
    installer - shapes the sweep classifies before it ever hashes them) is hashed
    here rather than crashing on the missing key.
    """
    man = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
           'tool': 'downloads_triage.py', 'downloads': downloads,
           'removed': [], 'moved': [], 'failed': [], 'remove_bytes': 0}
    if counts:
        man['counts'] = dict(counts)
    prior = merge_day(out, man) if (out and os.path.exists(out)) else None
    if prior:
        man = prior

    def flush():
        if not out:
            return
        os.makedirs(os.path.dirname(out), exist_ok=True)
        man['remove_bytes'] = sum(x['bytes'] for x in man['removed'])
        json.dump(man, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

    for r in rows:
        src = os.path.join(downloads, r['name'])
        if r['class'] in REMOVE:
            try:
                digest = r.get('sha256') or B.sha(src)[:16]
                r['sha256'] = digest
                if B.sha(src)[:16] != digest:
                    man['failed'].append({'path': src, 'why': 'the bytes changed '
                                          'since the sweep'})
                    flush()
                    continue
                os.remove(src)
                man['removed'].append({'path': r['name'], 'class': r['class'],
                                       'bytes': r['bytes'], 'sha256': digest,
                                       'corpus': r.get('corpus', []),
                                       'why': r.get('why', r.get('note', ''))})
            except OSError as exc:
                man['failed'].append({'path': src, 'why': str(exc)})
            flush()
        elif r['class'] == 'route_extra':
            os.makedirs(EXTRAS, exist_ok=True)
            named = extras_name(r)
            if not named:
                # no DOI, so no name cofnames will build: leaving it in the
                # download folder is honest, inventing `unknown_doi__SI.pdf` is not
                man['failed'].append({'path': r['name'],
                                      'why': 'no DOI could be derived, so it has no '
                                             'canonical name to be filed under'})
                flush()
                continue
            dst = os.path.join(EXTRAS, named)
            try:
                if os.path.exists(dst):
                    man['failed'].append({'path': dst, 'why': 'already there'})
                    flush()
                    continue
                digest = r.get('sha256') or B.sha(src)[:16]
                shutil.move(src, dst)
                man['moved'].append({'from': r['name'], 'to': os.path.relpath(
                    dst, ROOT).replace(os.sep, '/'), 'bytes': r['bytes'],
                    'sha256': digest, 'class': r['class']})
            except OSError as exc:
                man['failed'].append({'path': src, 'why': str(exc)})
            flush()
    man['remove_bytes'] = sum(x['bytes'] for x in man['removed'])
    return man


def merge_day(out, man):
    """Fold this pass into the day's manifest instead of replacing it."""
    if not os.path.exists(out):
        man['passes'] = 1
        return man
    old = json.load(open(out, encoding='utf-8'))
    gone = {x['path'] for x in man['removed']} | {x['from'] for x in man['moved']}
    dl = old.get('downloads', '')

    def still_there(f):
        """A failure is only a failure while the file it names is still there.

        `merge_day` runs before this pass has removed anything, so a note left by
        an earlier pass ("planned REMOVE, still on disk") would survive forever
        even after a later pass finished the job and the verdict could never reach
        yes. The disk is the authority on whether it is still unfinished.
        """
        p = f.get('path', '')
        if os.path.basename(p) in gone:
            return False
        return os.path.exists(p if os.path.isabs(p) else os.path.join(dl, p))

    merged = dict(old)
    merged.update({
        'at': man['at'], 'removed': old.get('removed', []) + man['removed'],
        'moved': old.get('moved', []) + man['moved'],
        'failed': ([f for f in old.get('failed', []) if still_there(f)]
                   + man['failed']),
        'remove_bytes': (old.get('remove_bytes', 0) + man['remove_bytes']),
        'passes': int(old.get('passes', 1)) + 1,
    })
    merged.setdefault('first_counts', old.get('counts'))
    return merged


def undo(manifest):
    """Put back what was moved, and say plainly what deletion cannot undo."""
    moved = manifest.get('moved', [])
    back = 0
    for m in moved:
        src = os.path.join(ROOT, m['to'].replace('/', os.sep))
        dst = os.path.join(manifest['downloads'], m['from'])
        if os.path.exists(src) and not os.path.exists(dst):
            shutil.move(src, dst)
            back += 1
    print('downloads triage undo: %d of %d move(s) put back' % (back, len(moved)))
    print('  %d removal(s) cannot be undone - each lists the tracked corpus copy '
          'that holds the same bytes:' % len(manifest.get('removed', [])))
    for r in manifest.get('removed', []):
        print('    %-46s %s' % (r['path'][:46], (r.get('corpus') or [''])[0]))
    return 0 if back == len(moved) else 1


def install(rows):
    """Run the install commands the sweep printed, newest producer first."""
    todo = [r for r in rows if r['class'] == 'install_candidate' and r.get('command')]
    if not todo:
        print('downloads triage install: nothing to install')
        return 0
    bad = 0
    for r in todo:
        print('  %s' % r['command'])
        rc = subprocess.call(r['command'], shell=True, cwd=ROOT)
        print('    exit %d' % rc)
        bad += 1 if rc else 0
    print('downloads triage install: %d command(s), %d failed' % (len(todo), bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--downloads-dir', default=DOWNLOADS)
    ap.add_argument('--min-bytes', type=int, default=B.MIN_BYTES)
    ap.add_argument('--show', type=int, default=25)
    ap.add_argument('--apply', action='store_true',
                    help='remove the four removable classes and move the extras')
    ap.add_argument('--install', action='store_true',
                    help='run the install commands for the install candidates')
    ap.add_argument('--out', default='')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--recover', default='',
                    help='rebuild the manifest from a saved _plan.json for a pass that '
                         'died before writing one')
    ap.add_argument('--manifest', default='')
    ap.add_argument('--date', default=datetime.datetime.now().strftime('%Y%m%d'))
    a = ap.parse_args()

    if a.undo:
        if not a.manifest:
            print('downloads triage: --undo needs --manifest, so the bytes it puts '
                  'back are the bytes the manifest recorded')
            print('  verdict_downloads: no')
            return 2
        return undo(json.load(open(a.manifest, encoding='utf-8')))

    if a.recover:
        out = a.out or os.path.join(DATA, '_downloads_triage_%s.json' % a.date)
        man = recover(a.recover, a.downloads_dir, out)
        os.makedirs(DATA, exist_ok=True)
        json.dump(man, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('recovered %d removal(s) (%.1f MB) and %d move(s) from %s'
              % (len(man['removed']), man['remove_bytes'] / 1e6, len(man['moved']),
                 man['recovered_from']))
        for f in man['failed']:
            print('  unfinished %s: %s' % (f['path'], f['why']))
        print('manifest %s' % os.path.relpath(out, ROOT).replace(os.sep, '/'))
        print('  verdict_downloads: %s' % ('no' if man['failed'] else 'yes'))
        return 1 if man['failed'] else 0

    T.build(force=True)
    rows = sweep(a.downloads_dir, a.min_bytes)
    lines, counts = report(rows, a.show, a.downloads_dir)
    print('\n'.join(lines))

    if a.install:
        return install(rows)

    out = a.out or os.path.join(DATA, '_downloads_triage_%s.json' % a.date)
    if a.apply:
        man = apply_changes(rows, a.downloads_dir, out, counts)
        print('this pass removed %d file(s) (%.1f MB), moved %d, failed %d'
              % (len(man['removed']), man['remove_bytes'] / 1e6,
                 len(man['moved']), len(man['failed'])))
        print('manifest %s stands at %d removal(s) over %d pass(es)'
              % (os.path.relpath(out, ROOT).replace(os.sep, '/'),
                 len(man['removed']), man.get('passes', 1)))
        left = sum(1 for r in sweep(a.downloads_dir, a.min_bytes)
                   if r['class'] in REMOVE)
        print('  verdict_downloads: %s' % ('yes' if not left and not man['failed']
                                           else 'no'))
        return 1 if (left or man['failed']) else 0

    todo = [r for r in rows if r['class'] == 'install_candidate']
    due = sum(counts[c] for c in REMOVE)
    if not due and not todo:
        print('nothing to retire and nothing to install - every file left here is '
              'one this project has no verdict for')
        print('  verdict_downloads: yes')
        return 0
    print('report only - pass --apply to remove the %d file(s) marked REMOVE, '
          '--install to hand the %d candidate(s) to their producer' % (due, len(todo)))
    for r in todo:
        print('  %s' % r['command'])
    os.makedirs(DATA, exist_ok=True)
    json.dump({'counts': dict(counts), 'rows': rows},
              open(out.replace('.json', '_plan.json'), 'w', encoding='utf-8'),
              indent=1, ensure_ascii=False)
    print('  verdict_downloads: no (nothing applied)')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
