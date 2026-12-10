# -*- coding: utf-8 -*-
"""Take the batch folders out of `si/`: one shelf of supporting information, and
a folder per paper only when that paper has more than the SI itself.

`si/` grew one batch per download run - `20261022/`, `20261027b/`,
`acs_20261028/` - because a batch is what the fetcher knows about at the time.
It is not what anyone asks later: the question is always "what do we hold for
this DOI", and a batch answer means six places to look. The name already carries
the DOI, so the folder was only ever holding the date we happened to download it.

Target layout, and `textindex._walk` reads a folder at any depth, so what decides
membership is the name plus the folder's kind, not the level:

    si/<doi>__SI.pdf                     one document, nothing else
    si/<doi>__SI-1.docx                  a paper with more than one item:
    si/<doi>__SI-2.cif                     its own folder, SI and extras together
    si/<doi>/harvest.json

Moves go through `git mv`, not `os.rename`: every path under `si/**` is an LFS
filter in `.gitattributes`, and a plain rename hands git a delete plus an add,
which re-uploads the blob and loses the rename in the history.

The manifest is the reason section B of `naming_regression.py` still passes
afterwards. B promises that every file the bulk rename named is on disk; a move
it does not know about reads as a deletion. `_si_flatten_*.json` is written in the
same `moves: [{old, new}]` shape as the relabel manifests, and `later_moves()`
walks it, so a flatten is an account rather than a loss.

Usage:
    python 工作_si_main/si_flatten.py                 # dry run: the whole plan
    python 工作_si_main/si_flatten.py --show 25
    python 工作_si_main/si_flatten.py --apply         # git mv + manifest
    python 工作_si_main/si_flatten.py --undo --manifest <manifest>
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
SI_REL = 'cof-smiles-cleaner/si'
SI = os.path.join(REPO, 'cof-smiles-cleaner', 'si')

import cofnames as C          # noqa: E402
import textindex as T         # noqa: E402


def rel_to_root(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def at_root(rpath):
    return os.path.join(ROOT, rpath.replace('/', os.sep))


def rel_to_repo(rpath):
    """ROOT-relative `_repo/...` -> repo-relative, which is what git wants."""
    return rpath[len('_repo/'):].replace('/', os.sep)


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(chunk), b''):
            h.update(block)
    return h.hexdigest()


def stem_of(path):
    """The DOI stem a file belongs to: from its name, else from its folder.

    The 2026-10-22 batch was filed one folder per DOI with the publisher's own
    filename inside, so for `harvest.json` the folder is the only place the DOI
    appears. The name is trusted only when it really carries a DOI: `parse_name`
    reads any stem, and `harvest.json` would otherwise invent a DOI called
    "harvest" and file 52 manifests under it.
    """
    p = C.parse_name(os.path.basename(path))
    if p['doi'] and C.looks_like_doi(p['doi']):
        return C.doi_stem(p['doi']), 'name'
    parent = os.path.basename(os.path.dirname(path))
    if C.looks_like_doi(parent):
        return parent, 'folder'
    return '', 'none'


def inventory():
    """Every file under si/, grouped by DOI stem, with the batch it sits in."""
    groups = collections.defaultdict(list)
    loose = []
    for r, _ds, fs in os.walk(SI):
        for f in fs:
            fp = os.path.join(r, f)
            below = os.path.relpath(r, SI).replace(os.sep, '/')
            batch = below.split('/')[0] if below != '.' else ''
            rec = {'path': fp, 'name': f, 'batch': batch,
                   'depth': 0 if below == '.' else below.count('/') + 1}
            if batch == '_intake_notes':
                # already on the notes shelf: re-planning it would take
                # `_intake_notes/20261027b/x` to `_intake_notes/_intake_notes/x`,
                # because `batch` is the first component below si/ and the real
                # batch name is the second. Keep it in the inventory - it is part
                # of the layout the report counts - but its target is itself.
                rec.update(stem='', stem_from='on_notes_shelf')
                rec['target'] = fp
                loose.append(rec)
                continue
            stem, how = stem_of(fp)
            if not stem:
                # a batch's own paperwork - the queue it was built from, the
                # intake report, the list of what a publisher would not serve.
                # It belongs to the download run, not to a DOI, and it is not a
                # document, so it goes on a shelf of its own instead of holding a
                # batch folder open after the SI has moved out.
                rec['target'] = os.path.join(SI, '_intake_notes', batch or '_', f)
                loose.append(rec)
                continue
            rec.update(stem=stem, stem_from=how)
            rec['target'] = None
            groups[stem].append(rec)
    return groups, loose


def target_for(rec, group):
    """Where one file goes: the flat shelf, or the DOI's own folder.

    A single canonical document needs no folder of its own. Anything else - a
    second SI part, a CIF, a `harvest.json` - means the paper has materials that
    belong together, and a folder is what keeps them together.
    """
    alone = len(group) == 1
    plain_doc = (rec['name'].lower().endswith(T.DOC_EXT)
                 and C.is_canonical(rec['name']))
    if alone and plain_doc:
        return os.path.join(SI, rec['name'])
    return os.path.join(SI, rec['stem'], rec['name'])


def landing_target(name):
    """Where a file that has not been downloaded yet belongs on the shelf.

    `repo_land.py` used to file SI documents under `si/<date>/`, which rebuilds
    exactly the batch folders this tool removes - a landing has to answer the same
    question a flatten does. The answer depends on what is already there, so this
    is asked at landing time, not planned in advance.
    """
    p = C.parse_name(name)
    stem = C.doi_stem(p['doi']) if p['doi'] and C.looks_like_doi(p['doi']) else ''
    if not stem:
        return os.path.join(SI, '_intake_notes', name)
    shelf = os.path.join(SI, name)
    own = os.path.join(SI, stem)
    single_doc = (name.lower().endswith(T.DOC_EXT) and C.is_canonical(name)
                  and not os.path.isdir(own) and not os.path.exists(shelf))
    return shelf if single_doc else os.path.join(own, name)


def plan():
    groups, loose = inventory()
    moves, dedupe, conflicts, already = [], [], [], 0
    taken = {}                                   # target path -> source
    todo = [rec for stem in sorted(groups)
            for rec in sorted(groups[stem], key=lambda r: r['name'])] + loose
    for rec in todo:
        grp = groups.get(rec.get('stem'), [rec])
        tgt = rec.get('target') or target_for(rec, grp)
        if os.path.normcase(tgt) == os.path.normcase(rec['path']):
            already += 1
            taken.setdefault(os.path.normcase(tgt), rec['path'])
            continue
        key = os.path.normcase(tgt)
        if key in taken or os.path.exists(tgt):
            other = taken.get(key, tgt)
            if sha256(other) == sha256(rec['path']):
                dedupe.append({'old': rel_to_root(rec['path']),
                               'kept': rel_to_root(other)})
            else:
                conflicts.append({'old': rel_to_root(rec['path']),
                                  'target': rel_to_root(tgt)})
            continue
        taken[key] = rec['path']
        moves.append({'old': rel_to_root(rec['path']), 'new': rel_to_root(tgt),
                      'stem': rec.get('stem', ''), 'kind_of': rec.get('stem_from', 'loose'),
                      'bytes': os.path.getsize(rec['path'])})

    # a batch folder is an immediate sub-folder that is not a DOI: after the
    # flatten the only folders left under si/ are DOIs, which is what makes the
    # layout readable without a manifest
    batches = sorted(d for d in os.listdir(SI)
                     if os.path.isdir(os.path.join(SI, d))
                     and not C.looks_like_doi(d))
    # where the shelf ends up, counted from the targets that survived the plan
    # rather than from the moves: a file already in place is part of the layout too
    shelf = os.path.normcase(SI)
    tops = [os.path.normpath(k) for k in taken]
    flat_after = sum(1 for t in tops if os.path.dirname(t) == shelf)
    folders_after = sorted({os.path.basename(os.path.dirname(t)) for t in tops
                            if os.path.dirname(t) != shelf})
    notes = [f for f in folders_after if f == '_intake_notes']
    dois_after = [f for f in folders_after if f != '_intake_notes']
    return {
        'at': datetime.date.today().isoformat(),
        'tool': 'si_flatten.py',
        'direction': 'flatten',
        'si_root': '_repo/' + SI_REL,
        'files': already + len(moves) + len(dedupe) + len(conflicts),
        'already_in_place': already,
        'moves': moves,
        'dedupe': dedupe,
        'conflicts': conflicts,
        'intake_notes_moved': sum(1 for m in moves if m['kind_of'] == 'loose'),
        'batch_folders': batches,
        'doi_folders_after': len(dois_after),
        'doi_folders_examples': dois_after[:10],
        'notes_folders_after': len(notes),
        'flat_files_after': flat_after,
        'move_bytes': sum(m['bytes'] for m in moves),
    }


def print_plan(p, show):
    print('at %s  si/ holds %d files' % (p['at'], p['files']))
    print('  already in place : %d' % p['already_in_place'])
    print('  to move          : %d  (%.1f MB, git mv)'
          % (len(p['moves']), p['move_bytes'] / 1e6))
    print('    of which batch paperwork -> si/_intake_notes/ : %d'
          % p['intake_notes_moved'])
    print('  identical twins  : %d  (one copy kept)' % len(p['dedupe']))
    print('  conflicts        : %d' % len(p['conflicts']))
    print('  batch folders now      : %d  %s'
          % (len(p['batch_folders']), ', '.join(p['batch_folders'])))
    print('  DOI folders afterwards : %d  %s'
          % (p['doi_folders_after'], ', '.join(p['doi_folders_examples'])))
    print('  flat files afterwards  : %d' % p['flat_files_after'])
    print('--- moves (%d)' % show)
    for m in p['moves'][:show]:
        print('    %s\n      -> %s' % (m['old'], m['new']))
    for label, key in (('dedupe', 'dedupe'), ('conflicts', 'conflicts')):
        if p[key]:
            print('--- %s (%d)' % (label, len(p[key])))
            for e in p[key][:show]:
                print('    %s' % json.dumps(e, ensure_ascii=False))


def git(*args):
    return subprocess.run(['git', '-C', REPO] + list(args), capture_output=True,
                          text=True, encoding='utf-8', errors='replace')


def apply_moves(p):
    done, failed = [], []
    for m in p['moves']:
        # git mv will not create the destination folder, and a DOI with more than
        # one item is exactly the case that needs one
        os.makedirs(os.path.dirname(at_root(m['new'])), exist_ok=True)
        r = git('mv', rel_to_repo(m['old']), rel_to_repo(m['new']))
        if r.returncode:
            m['error'] = (r.stderr or r.stdout).strip()
            failed.append(m)
        else:
            done.append(m)
    for d in p['dedupe']:
        r = git('rm', '-q', '--', rel_to_repo(d['old']))
        if r.returncode and 'staged in the index' in (r.stderr or r.stdout or ''):
            # a landing that has not been committed yet: git will not `rm` a file
            # whose only record is the index, and forcing it with -f is the wrong
            # answer for a document. Drop the index entry, then the file.
            os.remove(at_root(d['old']))
            r = git('rm', '-q', '--cached', '--', rel_to_repo(d['old']))
        if r.returncode:
            d['error'] = (r.stderr or r.stdout).strip()
            failed.append(d)
    # the batch folders are the point of the exercise: an empty one left behind
    # is a batch folder that still looks like a place to put things
    for r, ds, fs in os.walk(SI, topdown=False):
        if r != SI and not os.listdir(r):
            os.rmdir(r)
    p['applied'] = True
    p['failed'] = failed
    p['moves'] = done
    p['moved'] = len(done)
    p['passes'] = 1
    return p


def merge_day(out, p):
    """Fold this run's moves into the day's manifest instead of overwriting it.

    A flatten can take two passes - the first moves what it can, the second
    finishes after a fix - and section B of `naming_regression.py` accounts for a
    missing file by walking *the* manifest. Two same-day files where the second
    replaced the first would leave the first pass's moves unaccounted, which reads
    as a deletion of 426 files that were only moved.
    """
    if not os.path.exists(out):
        return p
    try:
        old = json.load(open(out, encoding='utf-8'))
    except (OSError, ValueError):
        return p
    if not old.get('applied'):
        return p
    have = {m['old'] for m in p['moves']}
    merged = [m for m in old.get('moves', []) if m['old'] not in have] + p['moves']
    p['moves'] = merged
    p['moved'] = len(merged)
    p['earlier_passes'] = old.get('passes', 1)
    p['passes'] = old.get('passes', 1) + 1
    p['move_bytes'] = sum(m.get('bytes', 0) for m in merged)
    return p


def undo(p_path):
    m = json.load(open(p_path, encoding='utf-8'))
    back, failed = 0, []
    for e in m.get('moves', []):
        r = git('mv', rel_to_repo(e['new']), rel_to_repo(e['old']))
        if r.returncode:
            failed.append({'new': e['new'], 'error': (r.stderr or r.stdout).strip()})
        else:
            back += 1
    print('reverted %d moves, failed %d' % (back, len(failed)))
    for f in failed[:10]:
        print('   ', f)
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show', type=int, default=10)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--manifest', default='')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    if a.undo:
        if not a.manifest:
            print('--undo needs --manifest', file=sys.stderr)
            return 2
        return undo(a.manifest)

    p = plan()
    print_plan(p, a.show)
    stamp = datetime.date.today().strftime('%Y%m%d')
    out = a.out or os.path.join(DATA, '_si_flatten_%s%s.json'
                                % (stamp, '' if a.apply else '_plan'))
    if a.apply:
        if p['conflicts']:
            # written aside, not over the day's manifest: an unapplied plan must
            # not replace the record of the moves that did happen
            blocked = out[:-len('.json')] + '_blocked.json'
            print('\n%d conflicts: refusing to move anything until they are '
                  'resolved' % len(p['conflicts']), file=sys.stderr)
            json.dump(p, open(blocked, 'w', encoding='utf-8'), indent=1,
                      ensure_ascii=False)
            print('wrote', rel_to_root(blocked))
            return 1
        p = merge_day(out, apply_moves(p))
        json.dump(p, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('\nmoved %d files (pass %d), deduped %d, failed %d'
              % (p['moved'], p['passes'], len(p['dedupe']), len(p['failed'])))
        print('wrote', rel_to_root(out))
        return 1 if p['failed'] else 0
    p['applied'] = False
    json.dump(p, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('\ndry run - nothing moved; --apply to git mv')
    print('wrote', rel_to_root(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
