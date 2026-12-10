# -*- coding: utf-8 -*-
"""Push the working-dir scripts into the repository mirror, or say which are stale.

`工作_si_main/*.py` is where a script gets edited and `_repo/cof-smiles-cleaner/
scripts/audit/*.py` is the copy a clone gets. The two are only ever synced in one
direction by a tool - `clone_parity.sh` copies the repo *into* the working dir, so
that a parity report is computed from committed code - and nothing copied the other
way. Every edit therefore had to be carried over by hand, and a hand-carried copy is
the same class of mistake `repo_lint.py` exists to catch: the measurement passes here
and fails for anyone else, and the only evidence is a diff nobody ran.

This is that missing direction, with the same discipline as `repo_land.py`:

  * default is a report, `--apply` writes;
  * bytes are compared after a copy and a file that does not match is not called
    landed;
  * a script that exists only in the repo is reported and never deleted - it may be
    committed on purpose and the working dir may simply not need it;
  * a script that exists only in the working dir is a new tool, and `--apply` is what
    commits it. `naming_regression.py` counts producers, so a new script that derives
    a DOI kind still has to be registered there; this tool does not do that for you.

Usage:
  python 工作_si_main/mirror_scripts.py
  python 工作_si_main/mirror_scripts.py --apply
  python 工作_si_main/mirror_scripts.py --only audit_body_candidates.py textindex.py
"""
import argparse
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, '工作_si_main')
MIRROR = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner', 'scripts', 'audit')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def lines(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            return sum(1 for _ in fh)
    except OSError:
        return -1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='copy the working-dir script over the repo mirror')
    ap.add_argument('--only', nargs='*', default=[],
                    help='restrict to these file names')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    work = {f for f in sorted(os.listdir(WORK))
            if f.endswith('.py') and os.path.isfile(os.path.join(WORK, f))}
    mirror = {f for f in sorted(os.listdir(MIRROR))
              if f.endswith('.py') and os.path.isfile(os.path.join(MIRROR, f))}
    if a.only:
        want = set(a.only)
        work, mirror = work & want, mirror & want

    same, stale, new, only_repo = [], [], [], sorted(mirror - work)
    for f in sorted(work):
        w, m = os.path.join(WORK, f), os.path.join(MIRROR, f)
        if f not in mirror:
            new.append(f)
        elif sha(w) != sha(m):
            stale.append((f, lines(m), lines(w)))
        else:
            same.append(f)

    copied, bad = [], []
    if a.apply:
        for f in new + [x[0] for x in stale]:
            w, m = os.path.join(WORK, f), os.path.join(MIRROR, f)
            shutil.copy2(w, m)
            # a copy that did not take is worse than no copy: the mirror would then
            # hold a file that looks committed and is not the code that ran
            (copied if sha(w) == sha(m) else bad).append(f)

    lines_out = [f'mirror scripts: 工作_si_main -> _repo/cof-smiles-cleaner/scripts/audit',
                 f'  identical : {len(same)}',
                 f'  stale     : {len(stale)}',
                 f'  new tools : {len(new)}',
                 f'  repo-only : {len(only_repo)} (reported, never deleted)']
    for f, lm, lw in stale:
        lines_out.append(f'    STALE {f}: repo {lm} lines -> working {lw} lines '
                         f'({lw - lm:+d})')
    for f in new:
        lines_out.append(f'    NEW   {f}: {lines(os.path.join(WORK, f))} lines, not in the repo')
    for f in only_repo:
        lines_out.append(f'    REPO-ONLY {f}')
    if a.apply:
        lines_out.append(f'  copied    : {len(copied)}')
        for f in copied:
            lines_out.append(f'    LANDED {f}')
    fail = []
    if bad:
        fail.append(f'{len(bad)} file(s) did not match after copying: {", ".join(bad)}')
    if not a.apply and (stale or new):
        fail.append(f'{len(stale)} stale + {len(new)} new: a clone would run different '
                    'code than this machine did - re-run with --apply')
    lines_out.append('  verdict_mirror_in_sync: ' + ('no' if fail else 'yes'))
    for f in fail:
        lines_out.append('    CHECK ' + f)

    text = '\n'.join(lines_out)
    print(text)
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', a.out)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
