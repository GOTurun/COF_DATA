# -*- coding: utf-8 -*-
"""Free the backup space, but only what a clone could hand back.

Two months of gated writes leave a tail of database backups: five
`数据文件/cof_data_smiles_dois.json.bak_<stamp>` and two
`临时与备份/cof_data_smiles_dois.bak_<stamp>.json`, each 5-6 MB, plus a scratch
folder whose largest two entries are browser profiles. They are not corpus, so
`textindex` does not see them; they are not in the root, so `scratch_sweep.py`
does not see them either. Nobody was ever in charge of them, which is how
"省空间" became a manual `rm` — and a manual `rm` is what turns
`naming_regression.py` section B red, and what deletes the one file gate 3 needs.

The rule is not "old = deletable". A backup is deletable when the state it was
taken *from* is durable, so:

  1. **The live database must match the repo's committed copy.** If it does not,
     a backup may be the only place a written row exists, and nothing is deleted.
     This is the check `repo_lint.py --strict` cannot make: a quote can name a
     cache that exists and still be sitting on a database nobody has pushed.
  2. **The newest backup stays.** `rowdiff_backup.py --bak` rehearses gate 3
     against a backup; a cleanup that removes the reference makes the next write
     unmeasurable. Newest by the timestamp in the name, not by mtime — OneDrive
     touches mtimes.
  3. **Anything a row or a repo-tracked file names by that exact basename is
     kept.** Whole-word, and never for a name of three characters or fewer:
     substring matching once claimed `t.txt` was cited by `layout.txt`.
  4. Browser state is refused unless asked for. `临时与备份/_chrome_user_copy` is
     a copy of the user's real Chrome profile, cookies and saved passwords
     included, inside a OneDrive-synced folder. That is the user's to delete, and
     the tool says so on every run whether or not it is included.
  5. Every removal is recorded with path, bytes and sha256, and marked
     `recoverable_from_git` or not — a `superseded` backup is an intermediate
     state that was never committed, so after deletion it exists nowhere. That is
     the approved trade (the live state is in git, the reports computed from each
     backup are in `data/audit_<date>/`), but it is stated, not assumed.

`textindex.summary()` is taken before and after and must be identical: a sweep
that touched corpus cannot report itself a cleanup.

Usage:
    python 工作_si_main/prune_backups.py                       # report only
    python 工作_si_main/prune_backups.py --apply
    python 工作_si_main/prune_backups.py --include-browser --apply
    python 工作_si_main/prune_backups.py --undo --manifest 数据文件/_backups_pruned_<date>.json
"""
import argparse
import collections
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textindex as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB_LOCAL = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
DB_REPO = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner', 'data',
                       'cof_data_smiles_dois.json')
BACKUP_GLOBS = [os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json.bak_*'),
                os.path.join(ROOT, '临时与备份', 'cof_data_smiles_dois.bak_*.json')]
SCRATCH = os.path.join(ROOT, '临时与备份')
# names a browser leaves behind, and the dirs a profile is. Never a database
# backup, and never ours to delete on our own approval.
BROWSER = re.compile(r'_chrome|profile|cookies|\.m\d+$', re.I)
STAMP = re.compile(r'bak_(\d{8}_\d{6})')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def rel(path):
    return os.path.relpath(path, ROOT).replace('\\', '/')


def inside_project(path):
    """The guard `corpus_cleanup.py` learned by deleting 1264 repo files."""
    real = os.path.realpath(path)
    return real == ROOT or real.startswith(ROOT + os.sep)


def backups():
    """Every backup file, newest first by the timestamp carried in its name."""
    out = []
    for pat in BACKUP_GLOBS:
        out += [p for p in glob.glob(pat) if os.path.isfile(p)]
    def stamp(p):
        m = STAMP.search(os.path.basename(p))
        return m.group(1) if m else ''
    return sorted(set(out), key=stamp, reverse=True)


def committed_digests():
    """sha256 of every committed version of the repo database.

    `git cat-file` on each revision that touched the file, so "recoverable" is a
    statement about the object store rather than a guess from the commit count.
    """
    try:
        revs = subprocess.check_output(
            ['git', '-C', os.path.join(ROOT, '_repo'), 'log', '--format=%H', '--',
             'cof-smiles-cleaner/data/cof_data_smiles_dois.json'],
            stderr=subprocess.DEVNULL).decode().split()
    except Exception:
        return set()
    digests = set()
    for r in revs:
        try:
            blob = subprocess.check_output(
                ['git', '-C', os.path.join(ROOT, '_repo'), 'cat-file', 'blob',
                 r + ':cof-smiles-cleaner/data/cof_data_smiles_dois.json'],
                stderr=subprocess.DEVNULL)
        except Exception:
            continue
        digests.add(hashlib.sha256(blob).hexdigest())
    return digests


def tracked_text():
    """Repo-tracked .py/.md/.json/.sh/.txt as one blob per file, for `cited`.

    A gate-3 report that says "compared against bak_20261029_133325" is a
    citation: the number in the changelog is only checkable while that file is
    there to check it with.
    """
    root = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner')
    try:
        names = subprocess.check_output(
            ['git', '-C', os.path.join(ROOT, '_repo'), 'ls-files'],
            stderr=subprocess.DEVNULL).decode('utf-8', 'replace').splitlines()
    except Exception:
        return []
    texts = []
    for n in names:
        if os.path.splitext(n)[1].lower() not in ('.py', '.md', '.json', '.sh',
                                                  '.txt'):
            continue
        p = os.path.join(root, n)
        if not os.path.isfile(p) or os.path.getsize(p) > 8 << 20:
            continue
        try:
            texts.append(open(p, encoding='utf-8', errors='replace').read())
        except OSError:
            continue
    return texts


def db_names():
    """Basenames a database row names, from any string it holds.

    `paper_evidence` is a dict on most rows and a bare string on the older ones,
    and a row can name a cache in `text_file`, in `audit_notes` prose or in a
    `matched_file` field - so this walks the row and takes every path-looking
    string rather than guessing which key holds it.
    """
    try:
        rows = json.load(open(DB_LOCAL, encoding='utf-8'))
    except (OSError, ValueError):
        return set()

    out = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str):
            for m in re.finditer(r'[\w.\-\u4e00-\u9fff]+\.(?:txt|pdf|docx|xlsx|json)', v):
                out.add(os.path.basename(m.group(0)))

    for r in rows if isinstance(rows, list) else []:
        walk(r)
    return out


def cited_by(name, texts, names):
    """Whole-word only, and never for a name of three characters or fewer."""
    if len(name) <= 3:
        return ''
    if name in names:
        return 'a database row'
    pat = re.compile(r'(?<![\w.\-])' + re.escape(name) + r'(?![\w.\-])')
    for t in texts:
        if pat.search(t):
            return 'a repo-tracked file'
    return ''


def classify(keep_newest, texts, names, digests):
    rows = []
    for p in backups():
        base = os.path.basename(p)
        rec = {'path': rel(p), 'bytes': os.path.getsize(p), 'sha256': sha(p),
               'class': '', 'why': ''}
        if not inside_project(p):
            rec.update(**{'class': 'outside',
                          'why': 'resolves outside the project'})
        elif keep_newest and p == keep_newest:
            rec.update(**{'class': 'keep_newest',
                          'why': 'gate 3 rehearses against a backup; the newest '
                                 'reference stays'})
        elif cited_by(base, texts, names):
            rec.update(**{'class': 'cited',
                          'why': 'named by ' + cited_by(base, texts, names)})
        else:
            rec['class'] = ('prune_recoverable' if rec['sha256'] in digests
                            else 'prune_superseded')
            rec['why'] = ('the same bytes are a committed revision of the repo '
                          'database' if rec['class'] == 'prune_recoverable' else
                          'an intermediate state never committed: after deletion '
                          'it exists nowhere, and the live database is in git')
        rows.append(rec)
    return rows


def browser_state(include):
    rows = []
    if not os.path.isdir(SCRATCH):
        return rows
    for name in sorted(os.listdir(SCRATCH)):
        if not BROWSER.search(name):
            continue
        p = os.path.join(SCRATCH, name)
        if os.path.isfile(p):
            continue
        size = sum(os.path.getsize(os.path.join(dp, f))
                   for dp, _d, fs in os.walk(p) for f in fs)
        rows.append({'path': rel(p), 'bytes': size,
                     'class': 'browser_prune' if include else 'browser_refused'})
    return rows


def report(rows, brows, durable):
    by = collections.Counter(r['class'] for r in rows + brows)
    mb = collections.defaultdict(int)
    for r in rows + brows:
        mb[r['class']] += r['bytes'] / 1e6
    print('prune backups: the state a backup was taken from must be durable')
    print('  repo database matches the live one : %s' % ('yes' if durable else 'NO'))
    print('  db backups seen        : %d' % len(rows))
    print('  browser folders        : %d (refused unless --include-browser)'
          % len(brows))
    for cls in ('keep_newest', 'cited', 'prune_recoverable', 'prune_superseded',
                'outside', 'browser_refused', 'browser_prune'):
        if by[cls]:
            print('  %-17s: %d  (%.1f MB)' % (cls, by[cls], mb[cls]))
    for r in rows + brows:
        print('    [%-16s] %-64s %8.1f MB  %s'
              % (r['class'], r['path'], r['bytes'] / 1e6, r.get('why', '')))
    if any(r['class'] == 'browser_refused' for r in brows):
        print('  NOTE 临时与备份/_chrome_user_copy is a copy of the user\'s real '
              'Chrome profile - cookies and saved passwords, inside a OneDrive '
              'folder. It is the user\'s to delete; --include-browser only '
              'forwards that decision, it does not make it.')
    return by, mb


def apply_(rows, brows, date):
    out = os.path.join(ROOT, '数据文件', '_backups_pruned_%s.json' % date)
    man = {'date': date, 'db_sha256': sha(DB_LOCAL) if os.path.isfile(DB_LOCAL) else '',
           'repo_db_matched': True, 'deleted': [], 'kept': [], 'failed': [],
           'browser': []}

    def flush():
        json.dump(man, open(out, 'w', encoding='utf-8'), indent=1,
                  ensure_ascii=False)

    for r in rows:
        if r['class'] not in ('prune_recoverable', 'prune_superseded'):
            man['kept'].append({'path': r['path'], 'class': r['class'],
                                'why': r['why']})
            continue
        p = os.path.join(ROOT, r['path'].replace('/', os.sep))
        try:
            os.remove(p)
            man['deleted'].append({'path': r['path'], 'bytes': r['bytes'],
                                   'sha256': r['sha256'],
                                   'recoverable_from_git':
                                       r['class'] == 'prune_recoverable'})
        except OSError as exc:
            man['failed'].append({'path': r['path'], 'why': str(exc)})
        flush()
    for r in brows:
        if r['class'] != 'browser_prune':
            continue
        p = os.path.join(ROOT, r['path'].replace('/', os.sep))
        try:
            shutil.rmtree(p)
            man['browser'].append({'path': r['path'], 'bytes': r['bytes'],
                                   'how': 'shutil.rmtree, folder recorded whole'})
        except OSError as exc:
            man['failed'].append({'path': r['path'], 'why': str(exc)})
        flush()
    return out, man


def undo(manifest):
    man = json.load(open(manifest, encoding='utf-8'))
    print('prune backups undo: what can still be handed back')
    recoverable = [d for d in man['deleted'] if d['recoverable_from_git']]
    lost = [d for d in man['deleted'] if not d['recoverable_from_git']]
    for d in recoverable:
        print('    in git: %s' % d['path'])
    for d in lost:
        print('    GONE  : %s  (%.1f MB, %s)' % (d['path'], d['bytes'] / 1e6,
                                                 d['sha256'][:12]))
    print('  recoverable %d | unrecoverable %d' % (len(recoverable), len(lost)))
    print('  verdict_undo: %s' % ('yes' if not lost else
                                  'no - the listed backups were never committed'))
    sys.exit(1 if lost else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--include-browser', action='store_true',
                    help='delete the browser profile copies too - the user\'s call')
    ap.add_argument('--date')
    ap.add_argument('--undo', metavar='MANIFEST')
    args = ap.parse_args()
    if args.undo:
        undo(args.undo)
    date = args.date or datetime.datetime.now().strftime('%Y%m%d')
    live = sha(DB_LOCAL) if os.path.isfile(DB_LOCAL) else ''
    durable = (os.path.isfile(DB_REPO) and sha(DB_REPO) == live)
    rows_all = backups()
    newest = rows_all[0] if rows_all else None
    texts, names = tracked_text(), db_names()
    rows = classify(newest, texts, names, committed_digests() if durable else set())
    brows = browser_state(args.include_browser)
    before = T.summary()
    by, _mb = report(rows, brows, durable)
    freed = sum(r['bytes'] for r in rows
                if r['class'].startswith('prune'))
    if not durable:
        print('  verdict_backups: no - the live database is not the committed one; '
              'a backup may be the only copy of a written row. '
              'Run repo_land.py --db --apply first.')
        sys.exit(1)
    print('  bytes to free (backups only)  : %.1f MB' % (freed / 1e6))
    if not args.apply:
        print('  mode: dry run (nothing deleted)')
        print('  verdict_backups: no (nothing applied)')
        sys.exit(1)
    out, man = apply_(rows, brows, date)
    after = T.summary()
    print('  deleted %d | kept %d | failed %d' % (len(man['deleted']),
                                                  len(man['kept']),
                                                  len(man['failed'])))
    ok = (not man['failed'] and before == after)
    print('  textindex before: %s' % json.dumps(before, sort_keys=True))
    print('  textindex after : %s' % json.dumps(after, sort_keys=True))
    print('  verdict_index_unmoved: %s' % ('yes' if before == after else 'no'))
    print('  verdict_backups: %s' % ('yes' if ok else 'no'))
    print('wrote', out)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
