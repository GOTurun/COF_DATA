# -*- coding: utf-8 -*-
"""Get the scratch out of the project root, without losing an audit trail.

The corpus root collected 273 loose files and seven scratch folders over two
months of audit rounds: `_tmp_audit120.txt`, `_idx48_pdf.txt`, `audit_jobs.json`,
`_tmp_state.py`, and - because a shell one-liner was typed wrong twice - two
zero-byte files called `cd` and `grep`. None of them is in `textindex.FOLDERS`,
so none of them is corpus; but "not corpus" is not the same as "safe to delete",
and three of the classes here are kept precisely because they are evidence.

The root is also where the reparse points live. `papers` and `论文文件/papers`
resolve into `_repo/cof-smiles-cleaner/papers`, and Windows does not report that
through `os.path.islink` - `corpus_cleanup.py` deleted 1264 repository files that
way. So every candidate is resolved first and refused if it leaves the project or
lands inside `_repo/`.

Six verdicts, and the split is about what the file *is*, not how big it is:

  keep_never    a dotfile, a directory the project owns, or a reparse point.
                Never a candidate, whatever it is named.
  cited         something a database row or a repo-tracked script names. A row
                resolves its quote by cache name through `textindex.cache_file`,
                so a file a row cites is part of the evidence chain even when it
                sits in the wrong folder. Matching is whole-word and skips names
                of three characters or fewer, because a substring test called
                `t.txt` cited by `layout.txt` and `cd` cited by prose.
  trace         a `verification_traces_*` folder: the per-COF transcripts and
                judge outputs `agents/verify_pipeline.md` tells a person to read
                by hand. Evidence is archived under `报告与日志/`, never deleted,
                and never left at the root where the next round trips over it.
  deliverable   a slide deck, a figure, a document - the thing a person made to
                show someone else. It belongs in `报告与日志/`, not at the root.
  accidental    a zero-byte file, an abandoned `.downloading`/`.crdownload`, or a
                bare shell word (`cd`, `grep`, `ls`). These are the remains of a
                mistyped command and hold nothing: deleted, with the deletion
                recorded.
  archive       every other loose file: an old text dump, a one-shot JSON, a
                `_tmp_*.py` that was superseded by a tool in `工作_si_main/`.
                Moved to `临时与备份/root_scratch_<date>/`, which is where the
                user's own backups live and which needs separate approval to
                empty. Nothing is deleted here.

The index has to be unchanged by all of it, so `textindex.summary()` is taken
before and after and compared: a sweep that moved a corpus file would change
those numbers, and that is the check which says it did not.

Usage:
    python 工作_si_main/scratch_sweep.py                    # report
    python 工作_si_main/scratch_sweep.py --show 40
    python 工作_si_main/scratch_sweep.py --apply            # archive + manifest
    python 工作_si_main/scratch_sweep.py --undo --manifest <manifest>
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')

import textindex as T            # noqa: E402

BACKUP = os.path.join(ROOT, '临时与备份')
REPORTS = os.path.join(ROOT, '报告与日志')
TRACE = re.compile(r'^verification_traces', re.I)
DELIVERABLE = ('.pptx', '.ppt', '.docx', '.doc', '.jpg', '.jpeg', '.png', '.md')
PARTIAL = ('.downloading', '.crdownload', '.part', '.partial', '.tmp')
# a shell word left behind by `cd > x` or a mistyped redirect: no extension, all
# lowercase, and a name nobody would give a file on purpose
SHELL_WORD = re.compile(r'^(cd|ls|grep|cat|rm|mv|cp|pwd|echo|sed|awk|head|tail|'
                        r'find|sort|wc|mkdir|touch|python|pip|git)$', re.I)
SCRATCH_DIRS = ('_tmp', 'tmp', 'scratch', '_scratch', 'temp')
CODE_EXT = ('.py', '.md', '.sh')

# the folders the project owns. A directory in this list is never a candidate,
# and neither is anything whose realpath lands inside `_repo/`.
OWNED_DIRS = {'.git', '.claude', '.qoder', '_repo', 'papers', '数据文件',
              '工作_si_main', '工作_1022_1', '工作_nodoi_resolve', '论文文件',
              '代码_数据获取', '代码_数据清理', '归档_分工B_1022',
              '归档_分工B_1022_1', '报告与日志', '临时与备份'}


def sha256(path, chunk=1 << 20):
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


def at_root(rpath):
    return os.path.join(ROOT, rpath.replace('/', os.sep))


def is_reparse(path):
    """A link, including the Windows kind `os.path.islink` does not report."""
    if os.path.islink(path):
        return True
    try:
        return os.stat(path, follow_symlinks=False).st_reparse_tag != 0
    except (OSError, AttributeError):
        return False


def escapes_project(path):
    """True when the resolved path is not this project's own file.

    The check that was missing when `corpus_cleanup.py` deleted 1264 repository
    files: `论文文件/papers` is a reparse point into `_repo/`, so a sweep that
    trusts the path it was handed walks straight into the destination it is
    supposed to protect.
    """
    try:
        real = os.path.realpath(path)
    except OSError:
        return True
    root_real = os.path.realpath(ROOT)
    if os.path.commonpath([real, root_real]) != root_real:
        return True
    return rel(real).startswith('_repo/')


def tracked_code():
    """The repo-tracked `.py`/`.md`/`.sh` text, as one string per file."""
    import subprocess
    out = {}
    try:
        names = subprocess.run(
            ['git', 'ls-files', '-z', '--', '*.py', '*.md', '*.sh'],
            cwd=os.path.join(ROOT, '_repo'), capture_output=True).stdout.decode(
                'utf-8', 'ignore').split('\0')
    except OSError:
        return out
    for n in names:
        if not n:
            continue
        p = os.path.join(ROOT, '_repo', n.replace('/', os.sep))
        try:
            out[n] = open(p, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
    return out


def cited_names():
    """Every file-ish name a database row points at.

    `paper_evidence` stores a cache *name*, never a path, and 16 rows store the
    whole field as a string rather than a dict - both shapes are read, because a
    sweep that only understood one would call the other's evidence uncited.
    """
    names = set()
    try:
        rows = json.load(open(DB, encoding='utf-8'))
    except (OSError, ValueError):
        return names
    if isinstance(rows, dict):
        rows = rows.get('rows') or rows.get('data') or []

    def take(v):
        if isinstance(v, str) and re.search(r'\.(txt|pdf|docx|json|cif|fcf)$', v, re.I):
            names.add(os.path.basename(v))
        elif isinstance(v, dict):
            for x in v.values():
                take(x)
        elif isinstance(v, list):
            for x in v:
                take(x)

    for r in rows:
        if not isinstance(r, dict):
            continue
        take(r.get('paper_evidence'))
        for k in ('text_file', 'pdf_file', 'si_file', 'source_file'):
            v = r.get(k)
            if isinstance(v, str) and v:
                names.add(os.path.basename(v))
    return {n for n in names if n}


def who_cites(name, code, cited):
    """Where this name is spoken for, or '' when nothing speaks for it.

    Whole-word, and never for a name of three characters or fewer: a substring
    test matched `t.txt` inside `layout.txt` and matched `cd` in prose, and a
    false "cited" is worse than a false "uncited" because it freezes a file in
    place forever.
    """
    if name in cited:
        return 'a database row names it as the source of its evidence'
    if len(name) <= 3:
        return ''
    pat = re.compile(r'(?<![\w./-])%s(?![\w])' % re.escape(name))
    for src, text in code.items():
        if pat.search(text):
            return 'repo-tracked %s names it' % src
    return ''


def classify(name, path, code, cited):
    """(class, why) for one loose root file."""
    if name.startswith('.'):
        return 'keep_never', 'a dotfile the project owns'
    if is_reparse(path) or escapes_project(path):
        return 'keep_never', 'a reparse point into the repository'
    try:
        size = os.path.getsize(path)
    except OSError:
        return 'keep_never', 'it cannot be stat-ed'
    stem, ext = os.path.splitext(name)
    low = ext.lower()
    if size == 0 or low in PARTIAL or SHELL_WORD.match(stem or name):
        if size == 0:
            return 'accidental', 'zero bytes - a redirect that never wrote'
        if low in PARTIAL:
            return 'accidental', 'an abandoned browser transfer'
        return 'accidental', 'a shell word, not a file name'
    why = who_cites(name, code, cited)
    if why:
        return 'cited', why
    # the scratch prefix outranks the extension: `_tmp_idx95_p0.png` is a page
    # render a script threw off, not a figure somebody made to show, and filing it
    # under 报告与日志 would put working debris beside the real reports
    if low in DELIVERABLE and not stem.lower().startswith(SCRATCH_DIRS):
        return 'deliverable', 'a thing made to be shown, not a working file'
    return 'archive', 'scratch from an earlier audit round'


def classify_dir(name, path):
    """(class, why) for a root folder that is not one the project owns."""
    if name in OWNED_DIRS or name.startswith('.'):
        return 'keep_never', 'a folder the project owns'
    if is_reparse(path) or escapes_project(path):
        return 'keep_never', 'a reparse point into the repository'
    if TRACE.match(name):
        return 'trace', 'per-COF verification transcripts: evidence, not scratch'
    if name.lower().startswith(SCRATCH_DIRS):
        return 'archive', 'a scratch folder from an earlier audit round'
    return 'keep_never', 'a folder this tool has no verdict for'


def folder_size(path):
    n = b = 0
    for dp, _ds, fs in os.walk(path):
        for f in fs:
            n += 1
            try:
                b += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return n, b


def sweep():
    """Every loose file and unowned folder at the root, classified. Nothing moves."""
    code = tracked_code()
    cited = cited_names()
    rows = []
    for e in sorted(os.scandir(ROOT), key=lambda x: x.name):
        if e.is_dir(follow_symlinks=False):
            cls, why = classify_dir(e.name, e.path)
            n, b = folder_size(e.path) if cls not in ('keep_never',) else (0, 0)
            rows.append({'name': e.name, 'dir': True, 'class': cls, 'why': why,
                         'bytes': b, 'files': n})
            continue
        cls, why = classify(e.name, e.path, code, cited)
        try:
            size = os.path.getsize(e.path)
            mtime = datetime.datetime.fromtimestamp(
                os.path.getmtime(e.path)).isoformat(timespec='seconds')
        except OSError:
            size, mtime = 0, ''
        rows.append({'name': e.name, 'dir': False, 'class': cls, 'why': why,
                     'bytes': size, 'files': 1, 'mtime': mtime})
    return rows


ARCHIVE = ('archive', 'trace', 'deliverable')
DELETE = ('accidental',)
KEEP = ('keep_never', 'cited')


def destination(row, date):
    """Where an archived thing goes, and the folder it is filed under."""
    if row['class'] == 'deliverable':
        return REPORTS, ''
    if row['class'] == 'trace':
        return REPORTS, ''
    return os.path.join(BACKUP, 'root_scratch_%s' % date), ''


def report(rows, show):
    counts = collections.Counter(r['class'] for r in rows)
    mb = collections.Counter()
    files = collections.Counter()
    for r in rows:
        mb[r['class']] += r['bytes']
        files[r['class']] += r['files']
    tag = {'keep_never': 'keep', 'cited': 'keep', 'trace': 'ARCHIVE',
           'deliverable': 'MOVE', 'accidental': 'DELETE', 'archive': 'ARCHIVE'}
    order = ['keep_never', 'cited', 'trace', 'deliverable', 'archive', 'accidental']
    lines = ['root scratch sweep: %d loose file(s) and folder(s) in %s'
             % (sum(1 for r in rows if not r['dir']), ROOT)]
    for c in order:
        if counts[c]:
            lines.append('  %-13s %5d  %8.1f MB  %s'
                         % (c, counts[c], mb[c] / 1e6, tag[c]))
    act = [r for r in rows if r['class'] in ARCHIVE + DELETE]
    lines.append('  to move out of the root: %d item(s), %.1f MB (%d file(s))'
                 % (len(act), sum(r['bytes'] for r in act) / 1e6,
                    sum(r['files'] for r in act)))
    lines.append('  left where it is       : %d item(s)'
                 % sum(1 for r in rows if r['class'] in KEEP))
    shown = sorted(act, key=lambda r: (r['class'], -r['bytes']))[:show] if show else []
    for r in shown:
        lines.append('  [%-11s] %-44s %9d B%s  %s'
                     % (r['class'], r['name'][:44], r['bytes'],
                        '  (%d files)' % r['files'] if r['dir'] else '', r['why']))
    if len(act) > len(shown):
        lines.append('  ... %d more (--show %d)' % (len(act) - len(shown), len(act)))
    for r in rows:
        if r['class'] == 'cited':
            lines.append('  cited, kept at the root: %s  (%s)' % (r['name'], r['why']))
    return lines, counts


def apply_changes(rows, date, out):
    """Archive, delete, and flush the manifest after every single change.

    Flushing per change is not tidiness: a sweep that dies halfway has already
    moved files, and a manifest assembled at the end would leave those moves
    unrecorded - which is what `downloads_triage.py --apply` did on 2026-10-30,
    and why `--recover` had to exist.
    """
    man = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
           'tool': 'scratch_sweep.py', 'root': ROOT,
           'moved': [], 'removed': [], 'failed': [], 'remove_bytes': 0}

    def flush():
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(man, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

    for r in rows:
        src = at_root(r['name'])
        if r['class'] in DELETE:
            try:
                if not os.path.exists(src) or r['bytes'] > 0:
                    man['failed'].append({'path': r['name'],
                                          'why': 'not the empty file the sweep saw'})
                    flush()
                    continue
                os.remove(src)
                man['removed'].append({'path': r['name'], 'class': r['class'],
                                       'bytes': 0, 'why': r['why']})
            except OSError as exc:
                man['failed'].append({'path': r['name'], 'why': str(exc)})
            flush()
        elif r['class'] in ARCHIVE:
            dest_dir, _ = destination(r, date)
            try:
                os.makedirs(dest_dir, exist_ok=True)
                dst = os.path.join(dest_dir, r['name'])
                if os.path.exists(dst):
                    man['failed'].append({'path': r['name'], 'why': 'already archived'})
                    flush()
                    continue
                digest = '' if r['dir'] else sha256(src)
                shutil.move(src, dst)
                man['moved'].append({
                    'from': r['name'], 'to': rel(dst), 'class': r['class'],
                    'bytes': r['bytes'], 'files': r['files'], 'sha256': digest,
                    'why': r['why']})
            except OSError as exc:
                man['failed'].append({'path': r['name'], 'why': str(exc)})
            flush()
    man['remove_bytes'] = sum(x['bytes'] for x in man['removed'])
    return man


def undo(manifest):
    """Put back everything this tool moved, and say what deletion cannot undo."""
    back = failed = 0
    for m in manifest.get('moved', []):
        src = at_root(m['to'])
        dst = at_root(m['from'])
        if not os.path.exists(src):
            print('  missing, cannot restore: %s' % m['to'])
            failed += 1
            continue
        if os.path.exists(dst):
            print('  something is already at %s - left alone' % m['from'])
            failed += 1
            continue
        shutil.move(src, dst)
        back += 1
    print('restored %d item(s), %d could not be' % (back, failed))
    for r in manifest.get('removed', []):
        print('  deleted, and deletion has no undo: %s (%s)' % (r['path'], r['why']))
    print('  verdict_undo: %s' % ('yes' if not failed else 'no'))
    return 0 if not failed else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show', type=int, default=15)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--out', default='')
    ap.add_argument('--date', default=datetime.datetime.now().strftime('%Y%m%d'))
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    a = ap.parse_args()

    if a.undo:
        if not a.manifest:
            print('scratch sweep: --undo needs --manifest')
            print('  verdict_root: no')
            return 2
        return undo(json.load(open(a.manifest, encoding='utf-8')))

    before = T.summary()
    rows = sweep()
    lines, counts = report(rows, a.show)
    print('\n'.join(lines))

    out = a.out or os.path.join(DATA, '_scratch_sweep_%s.json' % a.date)
    if not a.apply:
        todo = sum(1 for r in rows if r['class'] in ARCHIVE + DELETE)
        if todo:
            print('report only - pass --apply to move %d item(s) out of the root' % todo)
            print('  verdict_root: no (nothing applied)')
            return 0
        # a clean root is a pass, not a withheld one: "nothing was applied" and
        # "nothing needed applying" read the same to whoever checks this next
        print('nothing to move - the root holds only folders the project owns')
        print('  verdict_root: yes')
        return 0

    man = apply_changes(rows, a.date, out)
    after = T.summary()
    print('archived %d, deleted %d, failed %d'
          % (len(man['moved']), len(man['removed']), len(man['failed'])))
    print('manifest %s' % rel(out))
    print('index before %s' % before)
    print('index after  %s' % after)
    same = before == after
    if not same:
        print('  the corpus index changed - a file that was corpus got moved')
    left = sum(1 for r in sweep() if r['class'] in ARCHIVE + DELETE)
    ok = same and not man['failed'] and not left
    print('  verdict_root: %s' % ('yes' if ok else 'no'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
