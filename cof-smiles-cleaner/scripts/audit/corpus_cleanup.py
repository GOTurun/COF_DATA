# -*- coding: utf-8 -*-
"""Which files in the paper folders are already stored, which failed the
document check, and which must stay because nothing has verified them.

The corpus grew by download, so one article is on this machine two or three
times over: under the publisher's own filename in `论文文件/`, renamed into a
working folder, and committed to the repository. Only the committed copy is
durable - `repo_lint.py` is the tool that says so - and the others are why a
corpus of 1265 papers needs 9 GB of disk.

Three verdicts, split because they answer different questions:

  * `stored`  - byte-identical (sha256) to a copy that survives the cleanup:
    either a file git tracks *inside a folder textindex reads*, or another copy
    on this machine that ranks higher (in the index, canonically named, shorter
    path). Both halves matter. A twin under `_repo/cof-smiles-cleaner/data/`
    would prove the bytes are safe and still leave the index unable to resolve
    the DOI - a cleanup that only section G of `naming_regression.py` would catch.
  * `failed`  - not a document at all: the magic bytes contradict the extension,
    a PDF has no `%%EOF`, a text cache or a CIF holds nothing. These are the
    remains of a download that returned an HTML error page with HTTP 200.
  * `keep`    - never verified, or verified and still the only copy, or named by
    a database row as the source of its quote. Uncertainty is not a deletion
    reason; the user asked for the uncertain ones to stay.

Three refusals are built in, because each looks like a duplicate and is not:

  * a file whose basename appears in some row's `paper_evidence` is deleted only
    if the surviving copy carries that *same basename*. A renamed twin keeps the
    bytes and breaks the citation, since a row resolves its quote by name through
    `textindex.cache_file`.
  * a file that fails a check but is the sole resolvable copy for its DOI and
    kind is reported, not removed. "The download was broken" and "we hold nothing
    else" are both true, and only the user can say which one wins.
  * nothing inside `_repo/`, `数据文件/`, `临时与备份/` or `报告与日志/` is ever a
    candidate. The repository is the destination, the backups need their own
    approval, and a report is the evidence chain itself.

That last rule is enforced on the *resolved* path, and it was written after the
rule was broken. `论文文件/papers` and `代码_数据获取/papers` are links to
`_repo/cof-smiles-cleaner/papers`, and on Windows a link like that is a reparse
point that `os.path.islink` does not report, so `os.walk` descended into it and
the sweep saw 1264 repository files as "already stored" duplicates of themselves.
It deleted them, and `git status` inside `_repo` is what said so - 1264 `D`
entries - after which `git restore` brought every byte back, because HEAD was
committed and clean before the sweep and that is the whole point of committing
before cleaning. Two guards now stand where one was: a candidate whose realpath
leaves the project or lands inside `_repo/` is never a candidate, and a file that
`os.path.samefile` identifies as its own counterpart is refused outright -
deleting it would destroy the stored copy it was judged a duplicate of.

Usage:
    python 工作_si_main/corpus_cleanup.py                    # dry run, counts
    python 工作_si_main/corpus_cleanup.py --dirs 论文文件     # one folder
    python 工作_si_main/corpus_cleanup.py --show 20
    python 工作_si_main/corpus_cleanup.py --apply            # delete + manifest
    python 工作_si_main/corpus_cleanup.py --undo --manifest <manifest>
    python 工作_si_main/corpus_cleanup.py --correct --manifest <manifest>

`--apply` writes `数据文件/_corpus_cleanup_deleted_<date>.json` with path, size,
sha256, reason and surviving counterpart for every removal; section B of
`naming_regression.py` reads that manifest, so a cleaned corpus still accounts
for every file the bulk rename promised. A second `--apply` on the same day folds
into that file rather than replacing it - the day's first pass is part of the
account, including the deletions that had to be reverted. `--undo` cannot bring
bytes back - it re-reads the manifest and reports which deletions the surviving
copy still covers byte for byte.
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
REPO = os.path.join(ROOT, '_repo')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')

import cofnames as C          # noqa: E402
import textindex as T         # noqa: E402
from browser_intake import magic_of, looks_truncated, MIN_BYTES   # noqa: E402

# folders that hold papers outside the repository. Scratch (`_tmp*`, `tmp*`) and
# audit output folders are not swept: they hold no article.
DEFAULT_DIRS = ['论文文件', '代码_数据获取', '工作_si_main', '工作_1022_1',
                '归档_分工B_1022', '归档_分工B_1022_1']

# a text cache is swept too: it is regenerable from its document, and the repo
# holds the copy a clone reads.
SWEEP_EXT = T.DOC_EXT + ('.txt',)
SMALL_FLOOR_EXT = ('.pdf', '.docx', '.doc', '.zip')
CRYSTAL_EXT = ('.cif', '.fcf')
MAGIC_WANT = {'.pdf': '.pdf', '.zip': '.zip', '.docx': '.zip', '.doc': '.doc'}


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as fh:
            for block in iter(lambda: fh.read(chunk), b''):
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def at_root(rpath):
    return os.path.join(ROOT, rpath.replace('/', os.sep))


def index_folders():
    """The folders textindex reads, split into this machine's and the repo's."""
    local, repo = [], []
    for r, _kind in T.FOLDERS:
        (repo if r.startswith('_repo/') else local).append(r)
    return local, repo


def tracked(repo_dirs):
    """git-tracked files under the repo's index folders, as ROOT-relative paths.

    Tracked, not merely present: an untracked twin proves nothing about a clone,
    and `repo_lint.py --strict` fails the build on exactly that.
    """
    # FOLDERS spells paths from the project root; git runs inside `_repo`
    specs = [d[len('_repo/'):] for d in repo_dirs if d.startswith('_repo/')]
    out = subprocess.run(['git', '-C', REPO, 'ls-files', '-z', '--'] + specs,
                         capture_output=True).stdout.decode('utf-8', 'replace')
    return ['_repo/' + p for p in out.split('\0') if p.strip()]


def repo_by_size(repo_dirs):
    """size -> [ROOT-relative path] over tracked files in the index folders.

    Hashing 9 GB to find 2 GB of duplicates is the slow way round. A byte-identical
    file has an identical size, so size is a lossless first filter and only
    same-size pairs ever get hashed.
    """
    out = collections.defaultdict(list)
    for rp in tracked(repo_dirs):
        try:
            out[os.path.getsize(at_root(rp))].append(rp)
        except OSError:
            continue
    return out


def cited_names():
    """Every filename a database row points at as the source of its evidence."""
    out = collections.Counter()
    try:
        rows = json.load(open(DB, encoding='utf-8'))
    except (OSError, ValueError):
        return out

    def walk(node):
        if isinstance(node, str):
            if node.lower().endswith(SWEEP_EXT):
                out[os.path.basename(node.replace('\\', '/'))] += 1
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    for r in rows:
        walk(r)
    return out


REAL_ROOT = os.path.realpath(ROOT)
REAL_REPO = os.path.realpath(REPO)


def off_limits(path):
    """Why a folder is not a candidate, or '' when it is.

    Asked of the resolved path, never of the spelling the walk produced: that is
    the whole difference between a sweep that removes duplicates and one that
    removes the repository through a link that happens to be filed under
    `论文文件/`.
    """
    real = os.path.realpath(path)
    if os.path.commonpath([real, REAL_ROOT]) != REAL_ROOT:
        return 'realpath_leaves_the_project'
    if real == REAL_REPO or real.startswith(REAL_REPO + os.sep):
        return 'realpath_inside_repo'
    return ''


def candidates(dirs):
    """Every sweepable file, plus every folder skipped because of where it leads.

    `os.walk` prunes symlinked directories, but on Windows a junction - and a link
    made by MSYS `ln -s` is one - is a reparse point that `os.path.islink` does
    not report, so the walk descends as if it were an ordinary folder. Pruning is
    therefore done here, on the resolved path, which is the only spelling that
    says where a folder actually is.
    """
    files, skipped, seen_real = [], [], set()
    stack = [at_root(d) for d in dirs]
    while stack:
        cur = stack.pop()
        if not os.path.isdir(cur):
            continue
        why = off_limits(cur)
        if why:
            skipped.append({'path': cur, 'reason': why,
                            'realpath': os.path.realpath(cur)})
            continue
        real = os.path.realpath(cur)
        if real in seen_real:
            continue                      # reached twice through two spellings
        seen_real.add(real)
        try:
            entries = list(os.scandir(cur))
        except OSError:
            continue
        for e in entries:
            if e.is_dir():
                stack.append(e.path)
            elif os.path.splitext(e.name)[1].lower() in SWEEP_EXT:
                files.append(e.path)
    return files, skipped


def text_holds_nothing(path, floor=8):
    """`retire_caches.py`'s test restated: fewer than `floor` characters of
    content means the extraction produced a file, not a text."""
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            body = fh.read()
    except OSError:
        return True
    return len(''.join(body.split())) < floor


def crystal_holds_nothing(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            body = fh.read(4096)
    except OSError:
        return True
    return not any(k in body for k in ('data_', 'loop_', 'cell_', '_symmetry',
                                       '_audit', '_space_group'))


def check_document(path, size):
    """The download check the fetchers apply, run again on what is already here.

    Magic first: an HTML error page saved as `.pdf` is not a small PDF, it is not
    a PDF, and no size floor is needed to say so.
    """
    ext = os.path.splitext(path)[1].lower()
    if size == 0:
        return 'empty_file'
    if ext in CRYSTAL_EXT:
        return 'crystal_holds_no_structure' if crystal_holds_nothing(path) else ''
    if ext == '.txt':
        return 'cache_holds_no_text' if text_holds_nothing(path) else ''
    magic = magic_of(path)
    if magic is None:
        return 'no_document_magic'
    want = MAGIC_WANT.get(ext)
    if want and magic != want and not (ext == '.doc' and magic == '.zip'):
        return 'magic_is_%s_not_%s' % (magic.strip('.'), ext.strip('.'))
    if magic == '.pdf' and looks_truncated(path):
        return 'pdf_missing_eof'
    if ext in SMALL_FLOOR_EXT and size < MIN_BYTES:
        return 'below_%d_bytes' % MIN_BYTES
    return ''


def same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def sole_copy(path):
    """True when nothing else in the index answers for this DOI and kind.

    Asked of the index rather than of the folder: a file can be the only copy in
    its folder and still be a duplicate as far as the corpus is concerned.
    """
    p = C.parse_name(os.path.basename(path))
    if not (p['doi'] and p['kind']):
        return True              # an unparseable name cannot be re-found later
    mine = os.path.normcase(path)
    return not any(os.path.normcase(fp) != mine
                   for _rank, _prio, fp in T.entries(p['doi'], p['kind']))


def keep_rank(rpath, local_dirs):
    """Which of several identical local copies survives.

    In the index first (a copy no loader reads is the one to lose), then
    canonically named, then the shortest path - ordered so that the survivor is
    the copy a fresh audit would find on its own.
    """
    folder = os.path.dirname(rpath)
    return (0 if any(folder == d or folder.startswith(d + '/') for d in local_dirs) else 1,
            0 if C.is_canonical(os.path.basename(rpath)) else 1,
            len(rpath), rpath)


def plan(dirs):
    local_dirs, repo_dirs = index_folders()
    by_size = repo_by_size(repo_dirs)
    cited = cited_names()

    seen = []                                    # (ROOT-relative path, size)
    cand_sizes = collections.Counter()
    files, links = candidates(dirs)
    for fp in files:
        try:
            size = os.path.getsize(fp)
        except OSError:
            continue
        seen.append((rel(fp), size))
        cand_sizes[size] += 1

    # hash only what could match something: a repo file of the same size, or
    # another candidate of the same size
    want = {s for s in cand_sizes if s in by_size or cand_sizes[s] > 1}
    digests = {}
    repo_digests = collections.defaultdict(list)
    for rpath, size in seen:
        if size in want:
            digests[rpath] = sha256(at_root(rpath))
    for size in want:
        for rp in by_size.get(size, ()):
            d = sha256(at_root(rp))
            if d:
                repo_digests[d].append(rp)

    groups = collections.defaultdict(list)       # sha -> [candidate paths]
    for rpath, _size in seen:
        d = digests.get(rpath)
        if d:
            groups[d].append(rpath)

    rows = []
    for rpath, size in seen:
        name = os.path.basename(rpath)
        digest = digests.get(rpath)
        rec = {'path': rpath, 'name': name, 'bytes': size, 'sha256': digest,
               'verdict': 'keep', 'reason': '', 'counterpart': '',
               'counterpart_where': '', 'cited_by_rows': cited.get(name, 0),
               'sole_copy': None}

        # a twin that *is* the candidate is not a twin: this is the guard the
        # link incident was missing, and it is cheap enough to keep permanent
        twins = [t for t in (repo_digests.get(digest, []) if digest else [])
                 if not same_file(at_root(rpath), at_root(t))]
        same_name = [t for t in twins if os.path.basename(t) == name]
        if twins and (not rec['cited_by_rows'] or same_name):
            rec.update(verdict='delete', reason='stored_in_repo',
                       counterpart=(same_name or sorted(twins))[0],
                       counterpart_where='repo')
            rows.append(rec)
            continue
        if twins:
            rec.update(reason='cited_and_repo_twin_is_renamed',
                       counterpart=sorted(twins)[0], counterpart_where='repo')
            rows.append(rec)
            continue

        # identical bytes held twice on this machine: the lower-ranked copy goes
        peers = [p for p in groups.get(digest, []) if p != rpath] if digest else []
        if peers and not rec['cited_by_rows']:
            ordered = sorted([rpath] + peers, key=lambda p: keep_rank(p, local_dirs))
            if ordered[0] != rpath:
                rec.update(verdict='delete', reason='stored_in_another_local_copy',
                           counterpart=ordered[0], counterpart_where='local')
                rows.append(rec)
                continue
        if peers:
            rec.update(reason='cited_local_twin', counterpart=sorted(peers)[0],
                       counterpart_where='local')
            rows.append(rec)
            continue

        why = check_document(at_root(rpath), size)
        if why:
            rec['sole_copy'] = sole = sole_copy(at_root(rpath))
            rec.update(verdict='keep' if sole else 'delete',
                       reason=why + '__sole_copy' if sole else why)
            rows.append(rec)
            continue

        rec['reason'] = ('cited_no_stored_twin' if rec['cited_by_rows']
                         else 'not_stored_not_failed')
        rows.append(rec)

    dele = [r for r in rows if r['verdict'] == 'delete']
    keep = [r for r in rows if r['verdict'] == 'keep']
    per_folder, per_folder_bytes = collections.Counter(), collections.Counter()
    for r in dele:
        f = r['path'].split('/')[0]
        per_folder[f] += 1
        per_folder_bytes[f] += r['bytes']
    rep = {
        'at': datetime.date.today().isoformat(),
        'dirs': dirs,
        'index_folders_local': local_dirs,
        'index_folders_repo': repo_dirs,
        'repo_tracked_in_index_folders': sum(len(v) for v in by_size.values()),
        'files_scanned': len(seen),
        'hashed': len(digests),
        # every folder the walk refused to enter, with where it really leads: a
        # link into the repository looks exactly like a folder of duplicates
        'links_skipped': len(links),
        'links_skipped_detail': [{'path': rel(l['path']) if l['path'].startswith(ROOT)
                                  else l['path'], 'reason': l['reason'],
                                  'realpath': l['realpath']} for l in links],
        'delete': len(dele),
        'delete_bytes': sum(r['bytes'] for r in dele),
        'keep': len(keep),
        'keep_bytes': sum(r['bytes'] for r in keep),
        'by_reason': dict(collections.Counter(r['reason'] for r in rows).most_common()),
        'delete_by_folder': dict(per_folder.most_common()),
        'delete_bytes_by_folder': dict(per_folder_bytes.most_common()),
        'cited_names_in_db': len(cited),
        'rows': rows,
    }
    return rep, dele, keep


def print_report(rep, dele, keep, show):
    def mb(n):
        return '%.1f MB' % (n / 1e6)
    print('at %s  dirs=%d  repo tracked in index folders=%d'
          % (rep['at'], len(rep['dirs']), rep['repo_tracked_in_index_folders']))
    print('scanned %d files, hashed %d' % (rep['files_scanned'], rep['hashed']))
    print('  folders refused (link into the repo or out of the project): %d'
          % rep['links_skipped'])
    for l in rep['links_skipped_detail'][:6]:
        print('      %-30s %s' % (l['reason'], l['path']))
    print('  delete %5d  %s' % (rep['delete'], mb(rep['delete_bytes'])))
    print('  keep   %5d  %s' % (rep['keep'], mb(rep['keep_bytes'])))
    print('--- reasons')
    for k, v in rep['by_reason'].items():
        print('    %6d  %s' % (v, k))
    print('--- delete by folder')
    for k, v in rep['delete_by_folder'].items():
        print('    %6d  %10s  %s' % (v, mb(rep['delete_bytes_by_folder'][k]), k))
    print('--- delete examples (%d)' % show)
    for r in sorted(dele, key=lambda r: -r['bytes'])[:show]:
        print('    %10s  %-28s %s' % (mb(r['bytes']), r['reason'], r['path']))
    print('--- keep examples (%d)' % show)
    for r in sorted(keep, key=lambda r: -r['bytes'])[:show]:
        print('    %10s  %-34s %s' % (mb(r['bytes']), r['reason'], r['path']))


def apply_deletions(dele):
    gone, failed = [], []
    for r in dele:
        try:
            os.remove(at_root(r['path']))
        except OSError as exc:
            r['error'] = str(exc)
            failed.append(r)
            continue
        gone.append(r)
    # an emptied paper folder is noise; stop at the project root, and a folder
    # that still holds something the sweep does not touch is left alone
    for d in {os.path.dirname(r['path']) for r in gone}:
        p = at_root(d)
        while p != ROOT and os.path.isdir(p) and not os.listdir(p):
            os.rmdir(p)
            p = os.path.dirname(p)
    return {'at': datetime.datetime.now().isoformat(timespec='seconds'),
            'applied': True, 'tool': 'corpus_cleanup.py',
            'deleted': gone, 'failed': failed,
            'delete_bytes': sum(r['bytes'] for r in gone)}


def merge_day(out, man):
    """Fold this pass into the day's manifest instead of overwriting it.

    One file per day is what `naming_regression.cleanup_paths()` reads, and the
    first pass of 2026-10-30 is the account of 1894 deletions plus the 1264 that
    came back through the two links into `_repo`. A second `--apply` writing a
    fresh manifest would erase that, and section B would read the reverted files
    as losses nobody explained.
    """
    if not os.path.exists(out):
        man['passes'] = 1
        return man
    old = json.load(open(out, encoding='utf-8'))
    new_paths = {r['path'] for r in man['deleted']}
    by_path = {r['path']: r for r in old.get('deleted', [])}
    by_path.update((r['path'], r) for r in man['deleted'])
    merged = dict(old)
    merged.update({
        'at': man['at'], 'applied': True, 'tool': man['tool'],
        'deleted': [by_path[p] for p in sorted(by_path)],
        'failed': ([r for r in old.get('failed', []) if r['path'] not in new_paths]
                   + man['failed']),
        'not_deleted': [r for r in old.get('not_deleted', [])
                        if r['path'] not in new_paths],
        'delete_bytes': sum(r['bytes'] for r in by_path.values()),
        'passes': int(old.get('passes', 1)) + 1,
        'summary': man['summary'],
    })
    merged.setdefault('first_summary', old.get('summary'))
    return merged


def undo_report(manifest):
    """A deletion is not reversible, so `--undo` answers the only question left:
    does the copy we kept still cover, byte for byte, what we removed?"""
    m = json.load(open(manifest, encoding='utf-8'))
    covered, missing = [], []
    for e in m.get('deleted', []):
        cp = e.get('counterpart')
        fp = at_root(cp) if cp else ''
        if cp and os.path.exists(fp) and sha256(fp) == e.get('sha256'):
            covered.append(e)
        else:
            missing.append(e)
    print('manifest %s: deleted %d (%.1f MB)'
          % (os.path.basename(manifest), len(m.get('deleted', [])),
             m.get('delete_bytes', 0) / 1e6))
    print('  surviving copy still byte-identical : %d' % len(covered))
    print('  no byte-identical survivor          : %d' % len(missing))
    for e in missing[:20]:
        print('      %-28s %s  counterpart=%s'
              % (e['reason'], e['path'], e.get('counterpart') or '-'))
    return 0 if not missing else 1


def correct_manifest(manifest):
    """Re-check a deletion manifest against the disk and stop claiming what is here.

    A manifest is an account, and an account that lists a file as removed while
    the file is on the shelf is worse than no account: section B of
    `naming_regression.py` reads it to explain an absence. Entries are moved to
    `not_deleted` with the reason they are back, never silently dropped, so the
    incident stays readable in the file it happened in.
    """
    m = json.load(open(manifest, encoding='utf-8'))
    still, back = [], []
    for e in m.get('deleted', []):
        fp = at_root(e['path'])
        if not os.path.exists(fp):
            still.append(e)
            continue
        e['back_because'] = ('restored_from_git_head' if e['path'].startswith('_repo/')
                             else 'present_again')
        e['bytes_now'] = os.path.getsize(fp)
        e['sha256_now'] = sha256(fp)
        e['sha256_matches_record'] = e['sha256_now'] == e.get('sha256')
        back.append(e)
    m['deleted'] = still
    m['not_deleted'] = m.get('not_deleted', []) + back
    m['delete_bytes'] = sum(r['bytes'] for r in still)
    m['corrected_at'] = datetime.datetime.now().isoformat(timespec='seconds')
    m['correction'] = ('re-checked every recorded deletion against the disk; '
                       '%d entries are back and no longer claimed' % len(back))
    json.dump(m, open(manifest, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('manifest %s' % os.path.basename(manifest))
    print('  deletions that stand : %d  (%.1f MB)'
          % (len(still), m['delete_bytes'] / 1e6))
    print('  back on disk         : %d' % len(back))
    for e in back[:10]:
        print('      %-24s %s  sha_matches=%s'
              % (e['back_because'], e['path'], e['sha256_matches_record']))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dirs', nargs='*', default=DEFAULT_DIRS)
    ap.add_argument('--show', type=int, default=10)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--correct', action='store_true',
                    help='re-check a manifest against the disk and stop claiming '
                         'deletions that were reverted')
    ap.add_argument('--manifest', default='')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    if a.correct:
        if not a.manifest:
            print('--correct needs --manifest', file=sys.stderr)
            return 2
        return correct_manifest(a.manifest)

    if a.undo:
        if not a.manifest:
            print('--undo needs --manifest', file=sys.stderr)
            return 2
        return undo_report(a.manifest)

    rep, dele, keep = plan(a.dirs)
    print_report(rep, dele, keep, a.show)
    stamp = datetime.date.today().strftime('%Y%m%d')
    out = a.out or os.path.join(
        DATA, '_corpus_cleanup_%s_%s.json' % ('deleted' if a.apply else 'plan', stamp))
    if a.apply:
        man = apply_deletions(dele)
        man['summary'] = {k: v for k, v in rep.items() if k != 'rows'}
        passed = (len(man['deleted']), man['delete_bytes'], len(man['failed']))
        man = merge_day(out, man)
        json.dump(man, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('\nthis pass deleted %d files (%.1f MB), failed %d'
              % (passed[0], passed[1] / 1e6, passed[2]))
        print('the manifest stands at %d deletions (%.1f MB) over %d pass(es)'
              % (len(man['deleted']), man['delete_bytes'] / 1e6, man['passes']))
        print('wrote', rel(out))
        return 1 if passed[2] else 0
    # the plan keeps every row, not just the counts: "why was this one kept" is
    # the question a reviewer asks, and it cannot be answered from a summary
    json.dump(rep, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('\ndry run - nothing deleted; --apply to remove')
    print('wrote', rel(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
