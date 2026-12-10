# -*- coding: utf-8 -*-
"""Retire a file that must not be there, with a manifest that says why.

An empty parsed-text cache is worse than no cache: `textindex` counts it, a score
looks achievable, and a reviewer opening the repo finds a file named
`<doi>__main__mu` whose text cache contains nothing. The corpus had three of them
(a scanned Small paper whose extraction produced 0 bytes twice and 1 byte once),
found by `repo_lint.py`'s empty-cache census.

`--name` reaches further than an empty cache, because a *full* file can be the
wrong one. `wechat-wiley-chem.pdf` - a two-page Wiley promotional flyer - was
committed twice as `10.1002_asia.202400753__main.pdf` and
`10.1002_cctc.201500926__main.pdf`, 189,436 B of it, and each fake main text had
dragged two caches along with it. Ten database rows pointed at those DOIs. Nothing
about the bytes is empty; the file is simply not the paper it is named after, and
no other tool will touch it: `corpus_cleanup.py` refuses everything under `_repo/`
by design, since the repository is the destination and not a cleanup candidate. So
the retirement of a tracked document lives here, where the manifest and the `git
rm` already are.

Deleting them by hand is not allowed for the same reason renaming by hand is not:
`_renames_20261028.json` lists every file the naming pass produced, and
`naming_regression.py` section B proves none of them disappeared. A silent rm turns
that proof red for the wrong reason - the file is gone, but nothing records why. So
the deletion goes through here and writes `_cache_retirements_<date>.json`, which
section B reads the way it reads a successor rename manifest: absent **and
accounted for**.

What it refuses:

  * a cache any database row cites in `paper_evidence.text_file` - that file is
    someone's evidence, even if it is empty; retiring it needs the row corrected
    first, because the row would lose its pointer;
  * a file above `--empty-below` bytes, unless named explicitly with `--name`
    (and `--undo` can only recreate those as empty - the hash is kept, not the
    text - unless git still holds them, which is the normal case for a tracked
    document and the reason the flyer retirement is reversible);
  * a name the index does not know: `--name` is matched against `textindex`, so a
    typo retires nothing instead of something;
  * anything without `--apply`, which is the default state: it prints the plan.

Usage:
  python 工作_si_main/retire_caches.py [--empty-below 8] [--name <file>]...
                                       [--reason "..."] [--apply]
                                       [--undo --manifest <file>]
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import textindex as T                                              # noqa: E402
import cofnames as C                                               # noqa: E402


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def cited_names():
    """Names that a written row points at - the ones that may not just vanish."""
    rows = json.load(open(DB, encoding='utf-8'))
    out = set()
    for r in rows:
        ev = r.get('paper_evidence')
        if isinstance(ev, dict) and ev.get('text_file'):
            out.add(os.path.basename(ev['text_file']))
    return out


def repo_inner(rel):
    """A COF-relative path as the git repo sees it, or None when it is outside."""
    return rel[len('_repo/'):] if rel.startswith('_repo/') else None


def in_head(inner):
    """Is this path in the committed tree, or only staged in the index?

    The distinction matters for the removal, not for the record. A file that HEAD
    holds has to be deleted *as a change* (`git rm`), so the commit says so. A file
    that was restored from an older commit and sits in the index as an addition was
    never in the durable tree at all - `git rm` refuses it ("changes staged in the
    index"), and the right move is to un-stage it (`git rm --cached`) and drop it
    from disk, which leaves HEAD exactly as it was.
    """
    r = subprocess.run(['git', '-C', os.path.join(ROOT, '_repo'), 'cat-file', '-e',
                        f'HEAD:{inner}'], capture_output=True)
    return r.returncode == 0


def git_rm(path):
    """Delete, and stage the deletion when the file is tracked, so a commit can
    follow without a second pass over the folder."""
    rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
    inner = repo_inner(rel)
    if inner is not None:
        where = ['-C', os.path.join(ROOT, '_repo')]
        tracked = subprocess.run(['git'] + where + ['ls-files', '--error-unmatch',
                                                    inner],
                                 capture_output=True).returncode == 0
        if tracked:
            cmd = ['git'] + where + ['rm', '-q', '--cached', inner]
            if not in_head(inner):
                # index-only: un-stage, then remove from disk below
                r = subprocess.run(cmd, capture_output=True, text=True)
                if r.returncode != 0:
                    return False, r.stderr.strip()
                try:
                    os.remove(path)
                    return True, ''
                except OSError as exc:
                    return False, str(exc)
            r = subprocess.run(['git'] + where + ['rm', '-q', inner],
                               capture_output=True, text=True)
            return r.returncode == 0, r.stderr.strip()
    try:
        os.remove(path)
        return True, ''
    except OSError as exc:
        return False, str(exc)


def undo(manifest):
    m = json.load(open(manifest, encoding='utf-8'))
    back = failed = 0
    for e in m['retired']:
        dst = os.path.join(ROOT, e['path'].replace('/', os.sep))
        if os.path.exists(dst):
            print(f'  already back: {e["path"]}')
            back += 1
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        # the content is recorded by hash and size; an empty cache is recreated as
        # empty, and a repo-tracked one comes straight back out of git
        inner = repo_inner(e['path'])
        if inner is not None and in_head(inner):
            r = subprocess.run(['git', '-C', os.path.join(ROOT, '_repo'), 'checkout',
                                'HEAD', '--', inner], capture_output=True, text=True)
            if r.returncode == 0 and os.path.exists(dst):
                print(f'  restored from git: {e["path"]}')
                back += 1
                continue
            failed += 1
            print(f'  FAIL git checkout: {e["path"]} {r.stderr.strip()}')
            continue
        # never in the committed tree (or never in the repo at all): the manifest
        # has the size and hash, so an empty cache comes back empty and a reviewer
        # can check it against the recorded sha256
        open(dst, 'wb').close()
        print(f'  recreated empty file: {e["path"]}')
        back += 1
    print(f'undo: {back} back, {failed} failed (manifest {os.path.basename(manifest)})')
    sys.exit(1 if failed else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--empty-below', type=int, default=8)
    ap.add_argument('--name', action='append', default=[],
                    help='retire this file name even if it is not an empty cache '
                         '(a document too); matched against textindex, so it must '
                         'be a name the corpus actually holds')
    ap.add_argument('--reason', default='cache holds no extractable text')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    if args.undo:
        if not args.manifest:
            print('--undo requires --manifest: a blind undo is how 4012 files went back once')
            sys.exit(2)
        undo(args.manifest)
        return

    T.build(force=True)
    cited = cited_names()
    want = set(args.name)
    victims = {}
    for _stem, kind, path in T.all_paths():
        name = os.path.basename(path)
        try:
            size = os.path.getsize(path)
        except OSError:
            continue
        # either a cache that holds nothing worth its name, or a file a person
        # named - and a named one may be a document, which is how a tracked
        # `__main.pdf` that is not the paper gets retired with a manifest
        named = name in want
        if not named and not (name.endswith('.txt') and size < args.empty_below):
            continue
        v = victims.setdefault(name, {'name': name, 'kind': kind, 'bytes': size,
                                      'paths': [], 'doi': C.parse_name(name)['doi'],
                                      'sha256': sha(path), 'named': named})
        v['paths'].append(os.path.relpath(path, ROOT).replace(os.sep, '/'))
    for e in victims.values():
        e['cited_by_rows'] = e['name'] in cited
    unknown = sorted(want - set(victims))

    blocked = [e for e in victims.values() if e['cited_by_rows']]
    lines = [f'retire files: {len(victims)} name(s) - '
             f'{sum(1 for e in victims.values() if not e["named"])} cache(s) under '
             f'{args.empty_below} bytes, {sum(1 for e in victims.values() if e["named"])} named by hand',
             f'  mode            : {"APPLY" if args.apply else "dry run"}',
             f'  cited by a row  : {sum(1 for e in victims.values() if e["cited_by_rows"])}',
             f'  blocked         : {len(blocked)}'
             + (' (a written row points at them - they stay, or the row is corrected first)'
                if blocked else '')]
    for u in unknown:
        lines.append(f'    [NOT-IN-INDEX] {u}: textindex knows no such file, so nothing '
                     'was retired under that name')
    for e in sorted(victims.values(), key=lambda x: x['name']):
        tag = 'CITED-BY-ROW' if e['cited_by_rows'] else ('named' if e['named'] else 'empty')
        lines.append(f'    [{tag}] {e["name"]} ({e["bytes"]} B) sha256 {e["sha256"][:16]}')
        for p in sorted(set(e['paths'])):
            lines.append(f'        {p}')

    removed = []
    if args.apply:
        for e in sorted(victims.values(), key=lambda x: x['name']):
            if e['cited_by_rows']:
                continue
            for p in sorted(set(e['paths'])):
                full = os.path.join(ROOT, p.replace('/', os.sep))
                if not os.path.exists(full):
                    continue
                ok, err = git_rm(full)
                if not ok:
                    lines.append(f'    FAIL could not retire {p}: {err}')
                    continue
                removed.append({'path': p, 'name': e['name'], 'doi': e['doi'],
                                'kind': e['kind'], 'bytes': e['bytes'],
                                'sha256': e['sha256']})
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        man = os.path.join(DATA, f'_cache_retirements_{stamp}.json')
        json.dump({'removed_at': stamp, 'reason': args.reason,
                   'empty_below_bytes': args.empty_below, 'retired': removed},
                  open(man, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        lines.append(f'  retired {len(removed)} file(s); manifest {os.path.basename(man)}')
        lines.append('  undo: python 工作_si_main/retire_caches.py --undo --manifest '
                     + os.path.relpath(man, ROOT).replace(os.sep, '/'))

    text = '\n'.join(lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', args.out)
    sys.exit(0)


if __name__ == '__main__':
    main()
