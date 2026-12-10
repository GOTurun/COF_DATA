# -*- coding: utf-8 -*-
"""Is every piece of evidence on this machine also in the repository?

Clone parity compares two *reports*; it can only notice drift after the numbers
already differ. This tool asks the question one step earlier, in the form that a
reviewer would ask: the row says its quote came from cache X, so does a fresh
checkout contain X? Everything that answers that has to be a committed file, and
"committed" is not the same as "sitting in my folder" or "pushed".

Four states are measured separately, because they fail in different ways:

  * `untracked_in_repo`  - a file inside `_repo/cof-smiles-cleaner/` that git has
    never been told about. This is the shape of the five Elsevier SI caches that
    made a clone report 489 SI files while this machine reported 494: they were
    produced, used, and never added.
  * `cited_cache_not_committed` - a `paper_evidence.text_file` that some database
    row names as the source of its quote, but which no clone can open. **This is a
    hard failure**, because it breaks a claim that was already made.
  * `document_without_repo_copy` / `pushed_to` - how much of the corpus lives only
    here, and whether HEAD has reached both remotes. Reported, not gated: a paper
    PDF can be waiting for LFS, and unpushed commits are the normal state of a
    batch in progress.
  * `shared_bytes` - one file committed under several DOI names. Also a **hard
    failure** when the kind is `main`: two papers cannot have a byte-identical body,
    so the file is an impostor and the DOIs it sits under have no main text at all.
    This is the only census here that reads bytes rather than names, and it exists
    because the other three all passed while a WeChat promotional page was the
    committed `__main.pdf` of thirteen DOIs.

Usage:
  python 工作_si_main/repo_lint.py [--db 数据文件/cof_data_smiles_dois.json]
      [--show 12] [--strict] [--out 数据文件/_repo_lint_<date>.txt]

`--strict` also fails the run on untracked files in the repo tree, which is what
`clone_parity.sh` uses: a parity report computed from a dirty repo folder is not a
parity report.
"""
import argparse
import collections
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.join(ROOT, '_repo')
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import textindex as T                                              # noqa: E402
import cofnames as C                                               # noqa: E402


def git(*args):
    r = subprocess.run(['git', '-C', REPO] + list(args), capture_output=True,
                       text=True, encoding='utf-8', errors='replace')
    return (r.stdout or '').splitlines()


def shared_bytes(min_bytes=10000):
    """sha256 -> the DOI names that share it, for every document more than one holds.

    Two papers cannot have a byte-identical main text, so a collision there is a
    misfiling and not a coincidence. This is what the WileyChem WeChat flyer did:
    one 189,436 B promotional page was committed thirteen times as `__main.pdf`,
    making a QR code the "body" of thirteen DOIs and 36 database rows. Every other
    census in this file keys on *names*, and thirteen different names look like
    thirteen different papers - nothing was counting the corpus by bytes.

    Size first, then hash. The corpus is gigabytes of PDF, and hashing all of it to
    find duplicates would take minutes, while a duplicate has to agree on size
    before it can agree on anything. Paths are deduped by realpath because
    `papers/`, `论文文件/papers` and `代码_数据获取/papers` are three reparse points
    onto one folder, and counting a file three times would triple every collision.

    Returns (groups, hashed), where each group is a dict with sha256, bytes, the
    kinds and DOIs involved, and the names.
    """
    by_size = collections.defaultdict(set)
    for _stem, kind, path in T.all_paths():
        name = os.path.basename(path)
        if name.endswith('.txt'):
            continue                        # a cache is derived; the document is the root
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        if size >= min_bytes:
            by_size[size].add(os.path.realpath(path))
    groups, hashed = [], 0
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_sha = collections.defaultdict(list)
        for p in paths:
            h = hashlib.sha256()
            with open(p, 'rb') as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b''):
                    h.update(chunk)
            hashed += 1
            by_sha[h.hexdigest()].append(p)
        for sha, ps in by_sha.items():
            if len(ps) < 2:
                continue
            names = sorted({os.path.basename(p) for p in ps})
            parsed = [C.parse_name(n) for n in names]
            dois = sorted({p['doi'] for p in parsed if p['doi']})
            if len(dois) < 2:
                continue                    # one paper held twice is a duplicate, not a misfiling
            groups.append({'sha256': sha, 'bytes': size, 'dois': dois,
                           'kinds': sorted({p['kind'] for p in parsed if p['kind']}),
                           'names': names})
    return groups, hashed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--show', type=int, default=12)
    ap.add_argument('--strict', action='store_true',
                    help='also fail on files in the repo folder that git never saw')
    ap.add_argument('--empty-below', type=int, default=8,
                    help='a .txt cache smaller than this counts as no evidence at all')
    ap.add_argument('--dup-above', type=int, default=10000,
                    help='only documents at least this big are hashed when looking for '
                         'one file committed under several DOI names')
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    tracked = git('ls-files')
    tracked_names = {os.path.basename(l) for l in tracked}
    untracked = git('ls-files', '--others', '--exclude-standard')
    dirty = git('status', '--porcelain')
    # `git rev-list --count` prints ONE line holding the number; counting lines is
    # how this first reported "1 commit unpushed" when the answer was 2, so the
    # value is parsed rather than counted
    def ahead(remote):
        out = git('rev-list', '--count', f'{remote}/main..HEAD')
        return int(out[0]) if out and out[0].strip().isdigit() else -1
    unpushed = {r: ahead(r) for r in ('github', 'origin')}

    # every artefact the index can reach, split into "has a repo copy by name" and
    # "only exists in a working folder here". Counted by NAME: the same cache sits
    # in text_body/ and in the repo copy, and two working folders holding one
    # document is one missing artefact, not two.
    T.build(force=True)
    local_only = {'cache': {}, 'document': {}}
    for _stem, _kind, path in T.all_paths():
        rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
        if rel.startswith('_repo/'):
            continue                      # this *is* the repo copy
        name = os.path.basename(path)
        if name in tracked_names:
            continue
        kind_txt = 'cache' if name.endswith('.txt') else 'document'
        local_only[kind_txt].setdefault(name, rel)

    rows = json.load(open(args.db, encoding='utf-8'))
    cited_missing = []
    cited_total = 0
    for i, r in enumerate(rows):
        ev = r.get('paper_evidence')
        tf = (ev or {}).get('text_file') if isinstance(ev, dict) else None
        if not tf:
            continue
        cited_total += 1
        if os.path.basename(tf) not in tracked_names:
            cited_missing.append((i, r.get('cof_name'), r.get('paper_doi'), tf))

    # a cache the index reaches but that no row cites is still only half-durable:
    # the DB may be extended tomorrow from a file that exists only here
    lines = ['repo lint: is the evidence durable, not just present?',
             f'  tracked files in repo   : {len(tracked)} '
             f'({len(tracked_names)} unique names)',
             f'  untracked inside _repo  : {len(untracked)}',
             f'  dirty working tree      : {len(dirty)}',
             f'  rows storing text_file  : {cited_total}',
             f'  cited caches NOT in repo: {len(cited_missing)}',
             f'  local-only caches       : {len(local_only["cache"])}',
             f'  local-only documents    : {len(local_only["document"])}',
             '  commits not on remote    : ' + json.dumps(unpushed)
             + (' (-1 means that remote-tracking ref does not exist locally)'
                if -1 in unpushed.values() else '')]
    fail = []
    if cited_missing:
        fail.append(f'{len(cited_missing)} written quote(s) name a cache a clone cannot open')
    for t in cited_missing[:args.show]:
        lines.append(f'    FAIL [{t[0]}] {t[1]} | {t[2]} | {t[3]}')
    if untracked and args.strict:
        fail.append(f'{len(untracked)} file(s) in the repo folder were never `git add`-ed')
    for t in untracked[:args.show]:
        lines.append('    UNTRACKED ' + t)
    for label, items in (('cache', local_only['cache']),
                         ('document', local_only['document'])):
        for name, rel in sorted(items.items())[:args.show]:
            lines.append(f'    local-only {label}: {name}  ({rel})')
        if len(items) > args.show:
            lines.append(f'    ... {len(items) - args.show} more local-only {label}s')
    # 0-byte caches are not evidence; index_ls.py counts them per DOI, this counts
    # them across the corpus so a batch that "extracted" nothing cannot pass as landed.
    # A tiny-but-nonzero dump is the same lie in a different size, so the threshold
    # is named here rather than assumed.
    EMPTY_BELOW = args.empty_below
    zero = sorted({os.path.basename(p) for _s, _k, p in T.all_paths()
                   if p.endswith('.txt') and os.path.getsize(p) < EMPTY_BELOW})
    lines.append(f'  caches under {EMPTY_BELOW} bytes  : {len(zero)}'
                 + (' ' + ', '.join(zero[:args.show]) if zero else ''))
    if zero:
        fail.append(f'{len(zero)} cache file(s) are empty - delete them, they look like evidence')
    # the same bytes behind two DOI names: a misfiling no name-keyed census can see
    dupes, hashed = shared_bytes(min_bytes=args.dup_above)
    main_dupes = [g for g in dupes if 'main' in g['kinds']]
    lines.append(f'  documents hashed for dupes : {hashed}')
    lines.append(f'  same bytes under >1 DOI : {len(dupes)} group(s)'
                 + (f', {len(main_dupes)} of them a __main' if dupes else ''))
    for g in sorted(dupes, key=lambda x: -len(x['dois']))[:args.show]:
        lines.append(f'    DUPBYTES [{"/".join(g["kinds"])}] {g["bytes"]} B '
                     f'under {len(g["dois"])} DOIs, sha256 {g["sha256"][:16]}')
        for d in g['dois'][:args.show]:
            lines.append(f'        {d.replace("_", "/", 1)}')
        if len(g['dois']) > args.show:
            lines.append(f'        ... {len(g["dois"]) - args.show} more DOI(s)')
    if main_dupes:
        fail.append(f'{len(main_dupes)} byte-identical __main group(s) - two papers cannot '
                    'share a body; retire the impostor with retire_caches.py --name')
    lines.append('  verdict_durable: ' + ('no' if fail else 'yes'))
    for f in fail:
        lines.append('    FAIL ' + f)

    text = '\n'.join(lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', args.out)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
