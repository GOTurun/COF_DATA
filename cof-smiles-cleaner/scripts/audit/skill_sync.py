# -*- coding: utf-8 -*-
"""One skill, three copies: which one is stale, and let the committed one win.

A COF skill lives in three places at once, and only one of them is reviewed:

    _repo/cof-smiles-cleaner/skills/<name>/   committed, ships with a clone
    .claude/skills/<name>/                    what runs, holds scripts/ and references/
    .qoder/skills/<name>/                     what the agent loads

On 2026-10-30 all three disagreed about `cof-body-audit` (379 / 345 / 402 lines) and
about `cof-si-fetcher` (291 / 34 / 304): the shelf-and-cleanup round had been written
into one copy, so the agent that loaded the skill did not know what the repo said. The
drift is invisible while the pipeline works, which is why it is measured here rather
than noticed.

Direction is fixed: the repo copy wins. It is the one a reviewer reads and the one
`clone_parity.sh` ships, and it is the same rule the scripts follow - `clone_parity.sh`
copies `scripts/audit/*.py` out of the repo into `工作_si_main/`, never the other way.

Two exceptions, and neither is a lag. A copy whose `SKILL.md` sends the reader to
`.claude/skills/` for the code is not given an implementation of its own: two live
`scripts/audit_body.py` is the same drift this tool measures, only harder to see
because both run. Files such a copy already holds stay synced; new ones under
`scripts/` or `agents/` are held back and reported. And a copy that says "Canonical
implementation ... live in .claude/skills/" is a *stub* on purpose - the agent loads a
short pointer and reads the full document when it needs it - so its `SKILL.md` is left
alone and only its target is checked: a stub that points at a folder that no longer
exists counts as stale.

Files only in a target are reported, never deleted: `.claude/skills/<name>/scripts/`
is the implementation, and the repo does not carry every artefact a run leaves behind.

Usage:
    python 工作_si_main/skill_sync.py                 # the drift, per skill per copy
    python 工作_si_main/skill_sync.py --apply         # repo -> .claude and -> .qoder
    python 工作_si_main/skill_sync.py --only cof-body-audit
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
REPO_SKILLS = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner', 'skills')
TARGETS = {'claude': os.path.join(ROOT, '.claude', 'skills'),
           'qoder': os.path.join(ROOT, '.qoder', 'skills')}
STUB_MARK = 'Canonical implementation'
IMPL_DIRS = ('scripts/', 'agents/')
DOC_EXT = ('.md', '.py', '.json', '.txt', '.sh', '.yaml')


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(chunk), b''):
            h.update(block)
    return h.hexdigest()


def files_of(folder):
    """{skill-relative path: sha256}, documents only - a run leaves artefacts behind
    that are not part of the skill, and comparing them reports drift that is noise."""
    out = {}
    if not os.path.isdir(folder):
        return out
    for r, _ds, fs in os.walk(folder):
        for f in fs:
            fp = os.path.join(r, f)
            if not f.lower().endswith(DOC_EXT):
                continue
            out[os.path.relpath(fp, folder).replace(os.sep, '/')] = sha256(fp)
    return out


def read(path):
    try:
        with open(path, encoding='utf-8') as fh:
            return fh.read()
    except OSError:
        return ''


def is_stub(path):
    return STUB_MARK in read(path)


def points_elsewhere(path):
    """True when a copy sends the reader to `.claude/skills/` for the code.

    Such a copy must not be handed an implementation of its own: two live
    `scripts/audit_body.py` is exactly the drift this tool measures, only harder to
    see because both run. Files it already holds stay synced; new ones are held back
    and reported.
    """
    return '.claude/skills/' in read(path)


def compare(skill):
    """One skill across the three copies, per file."""
    src = os.path.join(REPO_SKILLS, skill)
    repo = files_of(src)
    rows = []
    for label, root in TARGETS.items():
        tgt_dir = os.path.join(root, skill)
        doc = os.path.join(tgt_dir, 'SKILL.md')
        tgt = files_of(tgt_dir)
        stub, pointer = is_stub(doc), points_elsewhere(doc)
        state = {'target': label, 'stub': stub, 'pointer': pointer,
                 'same': sorted(k for k in repo if tgt.get(k) == repo[k]),
                 'differs': sorted(k for k in repo if k in tgt and tgt[k] != repo[k]),
                 'missing': sorted(k for k in repo if k not in tgt),
                 'target_only': sorted(k for k in tgt if k not in repo)}
        if pointer:
            held = [k for k in state['missing'] if k.startswith(IMPL_DIRS)]
            state['held_back'] = held
            state['missing'] = [k for k in state['missing'] if k not in held]
        # a stub carries one file on purpose; everything it does not carry is not lag.
        # What a stub must still get right is where it points.
        if stub:
            state['differs'] = []
            state['missing'] = []
            state['points_at'] = rel(os.path.join(TARGETS['claude'], skill))
            state['points_at_exists'] = os.path.isdir(
                os.path.join(TARGETS['claude'], skill))
        rows.append(state)
    return {'skill': skill, 'repo_files': sorted(repo), 'targets': rows}


def plan(only):
    skills = sorted(d for d in os.listdir(REPO_SKILLS)
                    if os.path.isdir(os.path.join(REPO_SKILLS, d)))
    if only:
        skills = [s for s in skills if s in only]
    return [compare(s) for s in skills]


def apply_plan(p):
    """Copy the repo's file over a target that differs or lacks it. Nothing is deleted."""
    copied = []
    for row in p:
        src_dir = os.path.join(REPO_SKILLS, row['skill'])
        for st in row['targets']:
            if st['stub']:
                continue                       # the pointer is the design, not the lag
            for name in st['differs'] + st['missing']:
                s = os.path.join(src_dir, name.replace('/', os.sep))
                d = os.path.join(TARGETS[st['target']], row['skill'], name.replace('/', os.sep))
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copy2(s, d)
                copied.append({'skill': row['skill'], 'target': st['target'], 'file': name,
                               'bytes_identical': sha256(s) == sha256(d)})
    return copied


def report(p, copied, label=None):
    mode = (label or ('APPLY' if copied is not None else 'dry run (nothing copied)'))
    lines = ['skill sync: the committed copy is the one that wins',
             f'  skills in the repo      : {len(p)}',
             '  mode                    : ' + mode]
    stale = 0
    for row in p:
        lines.append(f'  {row["skill"]}  ({len(row["repo_files"])} file(s) in the repo)')
        for st in row['targets']:
            bad = len(st['differs']) + len(st['missing'])
            if st['stub'] and not st['points_at_exists']:
                bad += 1
            stale += bad
            verdict = (f'stub -> {st["points_at"]}'
                       + ('' if st['points_at_exists'] else '  MISSING, the pointer is broken')
                       if st['stub'] else
                       'in sync' if not bad else f'{bad} stale')
            lines.append(f'    .{st["target"]:<7} same {len(st["same"])}  '
                         f'differs {len(st["differs"])}  missing {len(st["missing"])}  '
                         f'target-only {len(st["target_only"])}  -> {verdict}')
            if st.get('held_back'):
                lines.append(f'        held back, this copy points at .claude for the code: '
                             f'{len(st["held_back"])} file(s) under scripts/ or agents/')
            for name in st['differs']:
                lines.append(f'        differs: {name}')
            for name in st['missing']:
                lines.append(f'        missing: {name}')
    if copied is not None:
        lines.append(f'  copied {len(copied)} file(s), bytes identical: '
                     f'{all(c["bytes_identical"] for c in copied) if copied else True}')
    lines.append(f'  stale copies            : {stale}')
    lines.append('verdict_in_sync: ' + ('yes' if stale == 0 else 'no'))
    return '\n'.join(lines), stale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    if not os.path.isdir(REPO_SKILLS):
        print('no skills in the repo:', rel(REPO_SKILLS), file=sys.stderr)
        return 2
    p = plan(set(a.only) if a.only else None)
    copied = apply_plan(p) if a.apply else None
    text, stale = report(p, copied)
    print(text)

    stamp = datetime.date.today().strftime('%Y%m%d')
    out = a.out or os.path.join(DATA, f'_skill_sync_{stamp}.json')
    json.dump({'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'tool': 'skill_sync.py', 'applied': bool(a.apply),
               'copied': copied or [], 'plan': p,
               'stale_copies': stale,
               'verdict_in_sync': stale == 0},
              open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('wrote', rel(out))
    if a.apply:
        text2, stale2 = report(plan(set(a.only) if a.only else None), None,
                               label='re-checked after --apply (this pass copies nothing)')
        print('\nafter the copy:')
        print(text2)
        return 0 if stale2 == 0 else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
