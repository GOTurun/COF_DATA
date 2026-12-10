# -*- coding: utf-8 -*-
"""Empty the two working folders into the repository, or say why a file stays.

`工作_1022_1` and `工作_si_main` are where the audit runs, so over two months they
filled up with both halves of every round: the code that ran it and the traces the
code wrote. The code is mirrored into the repo by `mirror_scripts.py`; the traces
were not, and a folder that holds the only copy of 142 briefs and 175 transcripts
is not a working folder any more - it is an archive with a pipeline sitting on top
of it. The user's rule for this is exact: 工具性的文件整合到git里面，不要分别放置.

Five verdicts, and the split is about what the file is *for*:

  corpus      it lives in a folder `textindex.FOLDERS` reads. Not this tool's
              business: those files are the corpus, and `repo_land.py` is what
              mirrors them. Refusing to touch them is also the guard against a
              mapping typo deleting a paper.
  code        a `.py`/`.sh`. Lands if the repo does not hold it, and the local copy
              ALWAYS stays: `python 工作_si_main/normalize_names.py ...` is how
              every run-book in REPRODUCING.md is written, and a sweep that made
              the folders empty by deleting the tools would break the pipeline it
              was tidying.
  bytecodes   `.pyc` and `__pycache__`. Regenerable from the code above, so it
              goes - it is the one class here that is deleted without being stored.
  stored      the repo already holds these exact bytes, somewhere. The local copy
              is a second copy of committed evidence, which is what the rule says
              to remove.
  land        nothing in the repo has these bytes. Copied to
              `<work_1022|work_1027>/sweep_<date>/<relative path>`, re-read on
              both sides, and the local copy removed only when the two digests
              match. Never overwrites: a repo file with a different digest under
              the same name is reported, not replaced.

Matching is by size first, then by digest, because the repository holds 4.5 GB of
LFS PDFs and hashing all of them to compare 14 briefs would be absurd - the same
trick `corpus_cleanup.py` uses.

The index summary is taken before and after and must be identical. A sweep that
removed a corpus file would change those numbers, and that is the check that says
it did not. Every path is resolved before it is touched: `工作_1022_1` and its
neighbours sit next to reparse points into `_repo/`, and Windows does not report
those through `os.path.islink`.

Usage:
    python 工作_si_main/workdir_sweep.py                     # report
    python 工作_si_main/workdir_sweep.py --show 40
    python 工作_si_main/workdir_sweep.py --apply             # land + prune
    python 工作_si_main/workdir_sweep.py --undo --manifest 数据文件/_workdir_sweep_20261030.json
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
PKG = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner')
DATA = os.path.join(ROOT, '数据文件')

import textindex as T            # noqa: E402
import mirror_scripts as M       # noqa: E402  one spelling of where the code lives

# workdir -> (the repo folder its evidence lands under, the repo folder its code
# lives in). `scripts/audit` comes from mirror_scripts so the two tools cannot
# disagree about where a tool belongs. The two archived 分工B folders are listed
# because the same rule applies to them: once `repo_land.py --evidence` and the
# corpus pass have put their contents in git, the local copies are a second copy
# of committed evidence.
FOLDERS = [('工作_1022_1', 'work_1022', os.path.join(PKG, 'work_1022', 'scripts')),
           ('工作_si_main', 'work_1027', M.MIRROR),
           ('归档_分工B_1022', 'work_1022', os.path.join(PKG, 'work_1022', 'scripts')),
           ('归档_分工B_1022_1', 'work_1022', os.path.join(PKG, 'work_1022', 'scripts'))]
CODE_EXT = ('.py', '.sh')
BYTECODE_DIR = '__pycache__'


def sha(path, chunk=1 << 20):
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as fh:
            for block in iter(lambda: fh.read(chunk), b''):
                h.update(block)
    except OSError:
        return ''
    return h.hexdigest()


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def inside_project(path):
    """False for a link or reparse point that leaves the project."""
    try:
        real = os.path.realpath(path)
        root = os.path.realpath(ROOT)
    except OSError:
        return False
    return os.path.commonpath([real, root]) == root


def corpus_prefixes():
    """COF-relative folders the index reads, so the sweep can stay out of them."""
    out = []
    for rel_folder, _kind in T.FOLDERS:
        if rel_folder.startswith('_repo/'):
            continue
        out.append(rel_folder.rstrip('/') + '/')
    return tuple(out)


def repo_sizes():
    """Every repo file by size, so a digest is only spent on a plausible twin."""
    by_size = collections.defaultdict(list)
    for dp, ds, fs in os.walk(PKG):
        ds[:] = [d for d in ds if d != '.git']
        for f in fs:
            p = os.path.join(dp, f)
            try:
                by_size[os.path.getsize(p)].append(p)
            except OSError:
                continue
    return by_size


def classify(path, folder, in_corpus, keep):
    """(verdict, why) for one file in a working folder."""
    r = rel(path)
    if any(r.startswith(k) for k in keep):
        return 'kept', 'named on the command line as something this sweep must not touch'
    if in_corpus:
        return 'corpus', 'a folder the index reads: this is corpus, not scratch'
    if not inside_project(path):
        return 'corpus', 'a link into the repository - left alone'
    name = os.path.basename(path)
    ext = os.path.splitext(name)[1].lower()
    if BYTECODE_DIR in r or ext == '.pyc':
        return 'bytecodes', 'regenerable from the .py beside it'
    if ext in CODE_EXT:
        return 'code', 'a tool: lands in git, and the runnable copy stays here'
    return None, ''


def plan(date=None, keep=(), folders=None):
    """Every file in the swept folders, with its verdict and destination."""
    date = date or datetime.datetime.now().strftime('%Y%m%d')
    folders = list(folders or FOLDERS)
    keep = tuple((k or '').strip().replace('\\', '/').lstrip('./').rstrip('/') + '/'
                 for k in keep if (k or '').strip())
    prefixes = corpus_prefixes()
    by_size = repo_sizes()
    rows = []
    for folder, tag, code_dir in folders:
        d = os.path.join(ROOT, folder)
        if not os.path.isdir(d):
            continue
        for dp, ds, fs in os.walk(d):
            rdp = rel(dp)
            in_corpus = any((rdp + '/').startswith(p) or rdp == p.rstrip('/')
                            for p in prefixes)
            for f in sorted(fs):
                p = os.path.join(dp, f)
                r = rel(p)
                verdict, why = classify(p, folder, in_corpus, keep)
                rec = {'path': r, 'folder': folder, 'bytes': os.path.getsize(p),
                       'sha256': '', 'verdict': verdict or '?', 'why': why,
                       'counterpart': ''}
                if verdict:
                    rows.append(rec)
                    continue
                rec['bytes'] = os.path.getsize(p)
                digest = sha(p)
                rec['sha256'] = digest
                twin = next((c for c in by_size.get(rec['bytes'], ())
                             if digest and sha(c) == digest), '')
                if twin:
                    rec.update(verdict='stored', counterpart=rel(twin),
                               why='the repository already holds these bytes')
                else:
                    sub = os.path.relpath(p, os.path.join(ROOT, folder))
                    dst = os.path.join(PKG, tag, 'sweep_%s' % date, sub)
                    rec.update(verdict='land', dst=rel(dst),
                               why='nothing in the repo holds it: land, then prune')
                rows.append(rec)
        # the code destination is decided per folder: `工作_si_main` mirrors to
        # `scripts/audit` through mirror_scripts, `工作_1022_1` to `work_1022/scripts`.
        # A tool git has never seen still has to reach git - but git may already hold
        # it under another name, and a copy would be a second copy, not a landing.
        for rec in [x for x in rows if x['verdict'] == 'code' and x['folder'] == folder]:
            src = os.path.join(ROOT, rec['path'].replace('/', os.sep))
            digest = sha(src)
            rec['sha256'] = digest
            twin = next((c for c in by_size.get(rec['bytes'], ())
                         if sha(c) == digest), '')
            if twin:
                rec['counterpart'] = rel(twin)
                rec['why'] = 'git holds these bytes at %s' % rel(twin)
                continue
            dst = os.path.join(code_dir, os.path.relpath(src, os.path.join(ROOT, folder)))
            rec['dst'] = rel(dst)
            rec['why'] = 'not in git yet: copied, and the runnable copy stays here'
    return rows


ACT = ('bytecodes', 'stored', 'land')


def empty_dirs(keep=(), swept=()):
    """Folders the sweep emptied, deepest first - the shells left behind.

    `归档_分工B_1022/traces/CN-COF-1` is a directory whose every file is now in git.
    Leaving 17 such shells reads as "the folder still holds something", which is the
    same false signal an empty cache gives in the index. Only a folder with no files
    and no remaining subfolders goes, the swept folder itself is never touched, and a
    `--keep` prefix protects its whole subtree - a quarantine folder that is empty
    today is where tomorrow's resolve work goes. `--swept` narrows it to the folders
    named on the command line, because an empty working scaffold in `工作_si_main` is
    a folder a driver may still be about to write into.
    """
    keep = tuple((k or '').strip().replace('\\', '/').lstrip('./').rstrip('/')
                 for k in keep if (k or '').strip())
    swept = tuple(s.strip().replace('\\', '/').strip('/') for s in swept if s.strip())
    prefixes = corpus_prefixes()
    out = []
    for folder, _tag, _code in FOLDERS:
        if swept and folder.strip('/') not in swept:
            continue
        base = os.path.join(ROOT, folder)
        if not os.path.isdir(base):
            continue
        # deepest first, and a folder counts as empty when everything under it is
        # either nothing or itself already listed: `traces/CN-COF-1` goes, and then
        # the `traces` that held only shells like it goes with it.
        emptied = set()
        for dp, ds, fs in sorted(os.walk(base), key=lambda x: -x[0].count(os.sep)):
            r = rel(dp)
            if r == folder.strip('/') or not inside_project(dp):
                continue
            if fs:
                continue
            if any(rel(os.path.join(dp, c)) not in emptied for c in ds):
                continue
            if any(r == k or r.startswith(k + '/') for k in keep):
                continue
            if any((r + '/').startswith(p) for p in prefixes):
                continue
            emptied.add(r)
            out.append(r)
    return out


def report(rows, show):
    counts = collections.Counter(r['verdict'] for r in rows)
    mb = collections.Counter()
    for r in rows:
        mb[r['verdict']] += r['bytes']
    lines = ['working-folder sweep: %d file(s) in %s'
             % (len(rows), ', '.join(f for f, _t, _c in FOLDERS))]
    for v in ('corpus', 'kept', 'code', 'stored', 'land', 'bytecodes', '?'):
        if counts[v]:
            lines.append('  %-9s %5d  %9.1f MB' % (v, counts[v], mb[v] / 1e6))
    move = [r for r in rows if r['verdict'] in ACT]
    lines.append('  to remove from the working folders: %d file(s), %.1f MB'
                 % (len(move), sum(r['bytes'] for r in move) / 1e6))
    land = [r for r in rows if r['verdict'] == 'land']
    new_code = [r for r in rows if r['verdict'] == 'code' and r.get('dst')]
    lines.append('  to land first: %d evidence file(s), %.1f MB | %d tool(s) git lacks'
                 % (len(land), sum(r['bytes'] for r in land) / 1e6, len(new_code)))
    for r in sorted(move, key=lambda x: (x['verdict'], -x['bytes']))[:show]:
        lines.append('  [%-9s] %-58s %9d B  %s'
                     % (r['verdict'], r['path'][:58], r['bytes'],
                        r['counterpart'] or r.get('why', '')))
    if len(move) > show:
        lines.append('  ... %d more (--show %d)' % (len(move) - show, len(move)))
    unknown = [r for r in rows if r['verdict'] == '?']
    for r in unknown[:10]:
        lines.append('  no verdict: %s' % r['path'])
    return lines, counts


def apply_changes(rows, date, out, shells=()):
    """Land, verify, prune - and flush the manifest after every single change."""
    man = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
           'tool': 'workdir_sweep.py', 'root': ROOT,
           'landed': [], 'removed': [], 'kept': [], 'failed': [],
           'empty_dirs': []}

    def flush():
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(man, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

    for r in rows:
        src = os.path.join(ROOT, r['path'].replace('/', os.sep))
        if r['verdict'] == 'code':
            if not r.get('dst'):
                continue                    # git already holds this tool
            dst = os.path.join(ROOT, r['dst'].replace('/', os.sep))
            if os.path.exists(dst):
                continue
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                man['kept'].append({'path': r['path'], 'to': r['dst'],
                                    'why': 'code lands and stays where it runs'})
                flush()
            except OSError as exc:
                man['failed'].append({'path': r['path'], 'why': str(exc)})
                flush()
            continue
        if r['verdict'] not in ACT:
            continue
        try:
            if r['verdict'] == 'land':
                dst = os.path.join(ROOT, r['dst'].replace('/', os.sep))
                if os.path.exists(dst):
                    man['failed'].append({'path': r['path'],
                                          'why': 'repo holds a different file under '
                                                 'that name - not overwritten'})
                    flush()
                    continue
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                if sha(src) != sha(dst):
                    os.remove(dst)
                    man['failed'].append({'path': r['path'],
                                          'why': 'bytes differ after copy'})
                    flush()
                    continue
                man['landed'].append({'from': r['path'], 'to': r['dst'],
                                      'bytes': r['bytes'], 'sha256': r['sha256']})
            elif r['verdict'] == 'stored' and not r['counterpart']:
                man['failed'].append({'path': r['path'], 'why': 'no counterpart'})
                flush()
                continue
            os.remove(src)
            man['removed'].append({'path': r['path'], 'class': r['verdict'],
                                   'bytes': r['bytes'], 'sha256': r['sha256'],
                                   'counterpart': r['counterpart'] or r.get('dst', '')})
        except OSError as exc:
            man['failed'].append({'path': r['path'], 'why': str(exc)})
        flush()
    for d in shells:
        p = os.path.join(ROOT, d.replace('/', os.sep))
        try:
            os.rmdir(p)
            man['empty_dirs'].append(d)
        except OSError as exc:
            man['failed'].append({'path': d, 'why': str(exc)})
        flush()
    return man


def undo(manifest):
    """Put back everything the sweep removed; a landed file is copied, not moved."""
    back = failed = 0
    for m in manifest.get('removed', []):
        src = os.path.join(ROOT, (m.get('counterpart') or m.get('to') or '')
                           .replace('/', os.sep))
        dst = os.path.join(ROOT, m['path'].replace('/', os.sep))
        if m['class'] == 'bytecodes' or not os.path.exists(src):
            print('  not restorable: %s (%s)' % (m['path'], m['class']))
            failed += 1
            continue
        if os.path.exists(dst):
            print('  something is already at %s - left alone' % m['path'])
            failed += 1
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        back += 1
    for m in manifest.get('landed', []):
        dst = os.path.join(ROOT, m['to'].replace('/', os.sep))
        if os.path.exists(dst):
            os.remove(dst)
    print('restored %d file(s), %d could not be; landed copies removed from the repo'
          % (back, failed))
    print('  verdict_undo: %s' % ('yes' if not failed else 'no'))
    return 0 if not failed else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show', type=int, default=20)
    ap.add_argument('--keep', action='append', default=[], metavar='PREFIX',
                    help='a COF-relative folder this sweep must not touch, such as '
                         '归档_分工B_1022/unresolved - documents whose identity no '
                         'tool has confirmed yet stay where the resolve work can '
                         'reach them. Repeatable.')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--empty-dirs', action='store_true',
                    help='also remove the folders this sweep emptied (or that were '
                         'already empty) - pair it with --swept to say which folders '
                         'you mean, because an empty scaffold in 工作_si_main may be '
                         'one a driver is about to write into')
    ap.add_argument('--swept', action='append', default=[], metavar='FOLDER',
                    help='restrict the sweep to these FOLDERS entries; repeatable')
    ap.add_argument('--out', default='')
    ap.add_argument('--date', default=datetime.datetime.now().strftime('%Y%m%d'))
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    a = ap.parse_args()

    if a.undo:
        if not a.manifest:
            print('workdir sweep: --undo needs --manifest')
            return 2
        return undo(json.load(open(a.manifest, encoding='utf-8')))

    if a.swept:
        known = [f for f in FOLDERS if f[0].strip('/') in
                 [s.strip().replace('\\', '/').strip('/') for s in a.swept]]
        if not known:
            print('workdir sweep: --swept named no registered folder:', a.swept)
            return 2
    else:
        known = list(FOLDERS)
    before = T.summary()
    rows = plan(a.date, a.keep, known)
    lines, counts = report(rows, a.show)
    print('\n'.join(lines))
    out = a.out or os.path.join(DATA, '_workdir_sweep_%s.json' % a.date)
    shells = empty_dirs(a.keep, a.swept) if a.empty_dirs else []
    if not a.apply:
        todo = sum(1 for r in rows if r['verdict'] in ACT)
        print('report only - pass --apply to land %d and prune %d file(s)'
              % (counts['land'], todo))
        print('  empty folders to remove: %d%s'
              % (len(shells), '' if a.empty_dirs else ' (needs --empty-dirs)'))
        print('  verdict_workdir: no (nothing applied)')
        return 0
    man = apply_changes(rows, a.date, out, shells)
    after = T.summary()
    left = sum(1 for r in plan(a.date, a.keep, known) if r['verdict'] in ACT)
    print('landed %d, removed %d, empty folders removed %d, failed %d'
          % (len(man['landed']), len(man['removed']),
             len(man['empty_dirs']), len(man['failed'])))
    print('manifest %s' % rel(out))
    print('index before %s' % before)
    print('index after  %s' % after)
    if before != after:
        print('  the corpus index changed - a corpus file was touched')
    ok = before == after and not man['failed'] and not left
    print('  verdict_workdir: %s' % ('yes' if ok else 'no'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
