# -*- coding: utf-8 -*-
"""Land the local-only evidence into the repository, so a clone can check it.

`repo_lint.py` answers "what exists only on this machine?"; this is the repair step
for that answer, and it is a tool for the same reason the measurement is: the last
time this was done by hand, five Elsevier SI caches were produced, used by a written
row, and never committed - which is only visible after someone diffs two tables.

Rules it will not break:

  * **Never overwrite.** A name that is already tracked in the repo is skipped; the
    repo copy wins, because that is the copy a reviewer reads.
  * **The database is the one exception, and it is not a cache.** `--db` copies
    数据文件/cof_data_smiles_dois.json into the repo copy, because the machine's
    file is what the writer wrote and the repo's file is what a clone verifies;
    leaving them apart makes `clone_parity.sh` compare a clone against rows it
    does not have. The copy is refused unless both files hold the same number of
    rows (the diff is by row index - `cof_name`/`paper_doi` collide), and the
    report names the changed rows and which fields moved.
  * **Names are not invented here.** Everything lands under its own file name, so
    `cofnames.parse_name` keeps resolving DOI and kind exactly as it did locally,
    and a `paper_evidence.text_file` written against that name still points at it.
  * **Text lands as a plain git object, documents stay on the LFS side.** Caches go
    to `paper_text/` or `si_text/` under a dated backlog folder; PDFs and Word files
    are only touched with `--documents`, and they go to `papers/` or onto the flat
    `si/` shelf, whose slot `si_flatten.landing_target` picks - a landing must not
    rebuild the batch folders the flatten just removed.
  * **Bytes are compared, not assumed.** After a copy the tool re-reads both files
    and refuses to call it landed unless they are identical.

Usage:
  python 工作_si_main/repo_land.py [--date 20261029] [--documents] [--apply]
                                   [--manifests] [--artefacts] [--db]
                                   [--evidence 归档_分工B_1022/traces=work_1022/division_B/traces]
                                   [--show 20] [--out 数据文件/_repo_land_<date>.txt]

Dry run by default: it prints the plan and the byte totals and writes nothing.
"""
import argparse
import datetime
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.join(ROOT, '_repo')
PKG = os.path.join(REPO, 'cof-smiles-cleaner')
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))

import textindex as T                                              # noqa: E402
import cofnames as C                                               # noqa: E402
import si_flatten as F                                             # noqa: E402

DOC_EXT = ('.pdf', '.docx', '.doc', '.cif', '.fcf', '.zip')
DATA_PATH = os.path.join(ROOT, '数据文件')
DB_LOCAL = os.path.join(DATA_PATH, 'cof_data_smiles_dois.json')
DB_REPO = os.path.join(REPO, 'cof-smiles-cleaner', 'data', 'cof_data_smiles_dois.json')


def db_delta(local, repo):
    """Which rows moved, compared by index - never by (cof_name, paper_doi).

    Over a thousand rows carry an empty DOI and hundred more share a name, so a
    set comparison would report collisions as edits and hide the real ones.
    """
    a = json.load(open(local, encoding='utf-8'))
    b = json.load(open(repo, encoding='utf-8'))
    out = {'rows_local': len(a), 'rows_repo': len(b), 'same_shape': len(a) == len(b),
           'changed': [], 'fields': {}}
    if not out['same_shape']:
        return out
    for i in range(len(a)):
        if a[i] == b[i]:
            continue
        out['changed'].append(i)
        for k in set(a[i]) | set(b[i]):
            if a[i].get(k) != b[i].get(k):
                out['fields'][k] = out['fields'].get(k, 0) + 1
    return out


# Manifests are what a later guard reads to explain "this name is gone": section B
# of naming_regression.py walks `_relabels_*` / `_reattribute_*` and accepts an
# absent retirement through `_cache_retirements_*`. A manifest that exists only on
# this machine therefore makes a clone report the rename as a deletion - which is
# exactly what happened on 2026-10-29 when the Science relabel wrote its manifest
# over a same-named file from an earlier batch that the repo already held.
MANIFEST_PATS = ('_relabels_*.json', '_reattribute_*.json',
                 '_cache_retirements_*.json', '_si_flatten_*.json',
                 '_corpus_cleanup_*.json', '_naming_regression_*.json',
                 '_evidence_verify_*.json', '_cif_queue_*.json',
                 '_skill_sync_*.json',
                 # the two sweeps: a deletion or an archive that is only recorded
                 # on the machine that did it cannot be checked by anyone else, and
                 # "we retired 72 downloads" is a claim about bytes that no longer
                 # exist here
                 '_downloads_triage_*.json', '_scratch_sweep_*.json',
                 # the hunt split: `hunt_triage.py` names rows whose citation and
                 # recipe come from different papers, and a list of rows a human
                 # has to decide is worth nothing if only one machine can read it
                 '_sv_mismatch_*.json', '_sv_mismatch_*.md')
# the reports REPRODUCING.md cites by name: a parity verdict that only exists on
# the machine that produced it is not a verdict a reviewer can read
REPORT_PATS = ('_parity_*.txt', '_repo_lint*.txt')
# the machine-side half of one comparison, and it changes on every run: landing it
# would fill the repo with snapshots nothing cites, while the parity text already
# names the numbers that carry the verdict
SKIP_PATS = ('*_local_parity.json',)
# the outside answers this machine collected, as opposed to the reports built from
# them: `_crossref_bibsearch.json`, `_epmc_lookup.json`, `_epmc_namesearch.json`.
# A tool that re-asks a question offline is only reproducible if the answer set is
# in the clone, and these files are **append-only stores with no date in their name**
# - so they never match `_*<date>*`, and `--artefacts` cannot see them. They are also
# not manifests: the newest copy is the union of every earlier one, so this family is
# landed by overwriting the repo copy at the same name (its history is the git log),
# while a manifest's older bytes must never be erased.
CACHE_PATS = ('_crossref_bibsearch.json', '_crossref_titles.json',
              '_epmc_lookup.json', '_epmc_namesearch.json', '_epmc_si_manifest.json')


def artefact_pats(date):
    """Everything this machine produced today that the pattern families miss.

    The two families above are the ones a later guard reads by name. A new tool
    writes a report the guard does not know yet - `_matcher_diff_`, `_gap_survey_`,
    `_gate2_`, `_rowdiff_` - and if landing stayed pattern-by-pattern, each new tool
    would need a new entry here before its report could be committed. That is the
    same hand-carrying `mirror_scripts.py` exists to stop, so `--artefacts` takes
    the date instead: one run's reports are one folder, `data/audit_<date>/`, and a
    clone reads that folder to see the whole day.
    """
    return (f'_*{date}*',)


def manifest_plan(pats=None):
    """Manifests and reports the repo lacks, and where each one goes.

    Never overwrites: a same-named manifest with *different* bytes lands under a
    `__<sha8>` suffix, because both are true accounts of different moves and the
    later one must not erase the earlier.
    """
    pats = MANIFEST_PATS + REPORT_PATS if pats is None else tuple(pats)
    have = {}
    for p in glob.glob(os.path.join(PKG, 'data', '**', '*'), recursive=True):
        b = os.path.basename(p)
        if os.path.isfile(p) and any(fnmatch.fnmatch(b, pat) for pat in pats):
            have.setdefault(b, []).append(p)

    def variants(b):
        """The repo's copies of this manifest, suffixed ones included.

        Without them a manifest whose plain name is held with older bytes is
        re-landed as `<stem>__<sha8><ext>` on every run: the copy is already there
        and identical, but nothing looks at it, so the plan never empties.
        """
        stem, ext = os.path.splitext(b)
        out = list(have.get(b, []))
        for k, ps in have.items():
            if k != b and k.startswith(stem + '__') and k.endswith(ext):
                out += ps
        return out

    plan = []
    for pat in pats:
        for src in sorted(glob.glob(os.path.join(DATA_PATH, pat))):
            b = os.path.basename(src)
            if not os.path.isfile(src):
                continue                  # `_noquote_cut_20261029` is a folder of jobs
            if b.endswith('.undone.json'):
                continue                  # a revert records the way back
            if any(fnmatch.fnmatch(b, s) for s in SKIP_PATS):
                continue
            h = sha(src)
            same_name = variants(b)
            if any(sha(p) == h for p in same_name):
                continue
            name = b
            if same_name:
                stem, ext = os.path.splitext(b)
                name = f'{stem}__{h[:8]}{ext}'
            m = re.search(r'(\d{8})', b)
            folder = os.path.join(PKG, 'data', 'audit_' + (m.group(1) if m else 'misc'))
            plan.append({'name': name, 'src': src,
                         'dst': os.path.join(folder, name),
                         'bytes': os.path.getsize(src)})
    return plan


def cache_plan():
    """The standing answer caches, and whether the repo copy is behind.

    A same-name overwrite is the point here, but only forward: a cache that would
    leave the repo holding *fewer* answers than it does now is refused, because that
    means this machine lost entries somebody else still has.
    """
    plan = []
    for pat in CACHE_PATS:
        for src in sorted(glob.glob(os.path.join(DATA_PATH, pat))):
            b = os.path.basename(src)
            # one copy per cache name: `_epmc_lookup.json` was first committed under
            # `data/audit_20261027/`, and landing a second copy at `data/` would give a
            # clone two answer sets with no way to tell which one a run read
            where = [p for p in glob.glob(os.path.join(PKG, 'data', '**', b), recursive=True)
                     if os.path.isfile(p)]
            dst = where[0] if where else os.path.join(PKG, 'data', b)

            def entries(p):
                try:
                    return len(json.load(open(p, encoding='utf-8')))
                except (ValueError, OSError):
                    return -1

            n_src, n_dst = entries(src), entries(dst) if os.path.isfile(dst) else -1
            if n_dst >= 0 and sha(dst) == sha(src):
                continue
            item = {'name': b, 'src': src, 'dst': dst,
                    'bytes': os.path.getsize(src), 'entries': (max(n_dst, 0), n_src)}
            if n_dst > n_src:
                item['refused'] = True
            plan.append(item)
    return plan


def tracked_names():
    out = subprocess.run(['git', '-C', REPO, 'ls-files'], capture_output=True,
                         text=True, encoding='utf-8', errors='replace').stdout
    return {os.path.basename(l) for l in out.splitlines() if l.strip()}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def inside_project(path):
    """False for a link or reparse point that leaves the project.

    `papers/` and `论文文件/papers` resolve into `_repo/` without Windows
    admitting it through `os.path.islink`; a sweep that trusted the path it was
    handed once deleted 1264 repository files that way, so nothing here walks a
    path it has not resolved.
    """
    try:
        real = os.path.realpath(path)
        root = os.path.realpath(ROOT)
    except OSError:
        return False
    return os.path.commonpath([real, root]) == root


def evidence_items(specs):
    """Plan `SRC=DEST` folder syncs: every local file the repo does not already hold.

    This is the half of landing that `--documents` and `--manifests` do not cover:
    an archived audit batch leaves behind per-COF transcripts, briefs and match
    reports that are not corpus (no DOI in the name, so `textindex` never reads
    them) and are not a run report (they belong to no `data/audit_<date>/`). They
    are still the evidence a written row rests on, and the rule for evidence is
    archive-then-clean: until the repo holds them, the archive folder on this
    machine is the only copy and cannot be tidied.

    Never overwrites. A name the repo already holds with different bytes is a
    conflict reported for a human, not something to copy over - the repo copy is
    what a reviewer reads.
    """
    items, conflicts = [], []
    for spec in specs:
        src_rel, _sep, dst_rel = spec.partition('=')
        src_rel = (src_rel or '').strip().replace('\\', '/').rstrip('/')
        dst_rel = (dst_rel or '').strip().replace('\\', '/').strip('/')
        if not src_rel or not dst_rel or src_rel.startswith('_repo/'):
            conflicts.append({'spec': spec, 'why': 'needs SRC=DEST under the package'})
            continue
        d = os.path.join(ROOT, src_rel.replace('/', os.sep))
        if not os.path.isdir(d) and not os.path.isfile(d):
            conflicts.append({'spec': spec, 'why': 'no such local folder or file'})
            continue
        # a single named file is a legal SRC: an archived batch keeps its
        # `jobs.json`, `condition_match.json` and write-up loose beside the
        # `brief/` and `traces/` folders, and one spec per file beats a folder spec
        # that would drag the 500 MB of PDFs in with it
        base = os.path.dirname(d) if os.path.isfile(d) else d
        files = [d] if os.path.isfile(d) else []
        if os.path.isdir(d):
            for dp, _ds, fs in os.walk(d):
                files.extend(os.path.join(dp, f) for f in sorted(fs))
        for p in files:
            if not inside_project(p):
                conflicts.append({'file': os.path.relpath(p, ROOT),
                                  'why': 'a link out of the project'})
                continue
            sub = os.path.relpath(p, base).replace(os.sep, '/')
            dst = os.path.join(PKG, dst_rel.replace('/', os.sep), sub)
            if os.path.exists(dst):
                if sha(p) != sha(dst):
                    conflicts.append({'file': sub,
                                      'why': 'repo holds different bytes under '
                                             'the same name - not overwritten'})
                continue
            items.append({'src': p, 'dst': dst, 'name': os.path.basename(p),
                          'bytes': os.path.getsize(p)})
    return items, conflicts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.datetime.now().strftime('%Y%m%d'),
                    help='the day whose 数据文件/_*<date>* reports --artefacts lands; '
                         'a fixed default would silently miss every later day')
    ap.add_argument('--documents', action='store_true',
                    help='also land PDFs/Word files (LFS-routed folders)')
    ap.add_argument('--db', action='store_true',
                    help='also sync the database into the repo copy (row-index diff first)')
    ap.add_argument('--manifests', action='store_true',
                    help='also land every manifest family in MANIFEST_PATS that the repo '
                         'lacks (a clone reads them to explain a renamed-away name, a '
                         'moved SI file or a deletion)')
    ap.add_argument('--artefacts', action='store_true',
                    help='also land every 数据文件/_*<date>* report this machine wrote '
                         'today, so a clone reads the whole day from data/audit_<date>/ '
                         'without each new tool needing an entry in MANIFEST_PATS')
    ap.add_argument('--caches', action='store_true',
                    help='also land the standing answer caches (Crossref / Europe PMC) '
                         'into data/, overwriting the repo copy only forward: a clone '
                         'that re-asks a question offline is only reproducible if the '
                         'answers travelled with it')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--evidence', action='append', default=[], metavar='SRC=DEST',
                    help='land a local evidence folder (per-COF traces, briefs, match '
                         'reports - anything with no DOI in its name) into the package '
                         'under DEST, which is relative to cof-smiles-cleaner/. '
                         'Repeatable.')
    ap.add_argument('--show', type=int, default=20)
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    db_lines, db_failed = [], False
    if args.db:
        d = db_delta(DB_LOCAL, DB_REPO)
        if not d['same_shape']:
            db_lines.append(f'db sync REFUSED: {d["rows_local"]} rows here vs '
                            f'{d["rows_repo"]} in the repo - row-index diff is meaningless')
            db_failed = True
        elif not d['changed']:
            db_lines.append(f'db sync: the repo copy already holds all {d["rows_local"]} rows')
        else:
            db_lines.append(f'db sync: {len(d["changed"])} of {d["rows_local"]} rows differ '
                            f'| fields {d["fields"]} | rows {d["changed"][:10]}')
            if args.apply:
                shutil.copy2(DB_LOCAL, DB_REPO)
                if sha(DB_LOCAL) == sha(DB_REPO):
                    db_lines.append('  copied, bytes identical')
                else:
                    db_lines.append('  FAIL bytes differ after copy')
                    db_failed = True
            else:
                db_lines.append('  dry run (nothing copied)')

    def sync_items(label, items, show, apply_):
        """Copy a prepared plan, re-read both sides, and report it."""
        if not items:
            return [f'{label}: the repo already holds every one of these'], False
        lines = [f'{label}: {len(items)} to land ({sum(x["bytes"] for x in items)} B)']
        for x in items[:show]:
            lines.append('    %s  ->  %s'
                         % (os.path.relpath(x['src'], ROOT).replace(os.sep, '/'),
                            os.path.relpath(x['dst'], ROOT).replace(os.sep, '/')))
        if len(items) > show:
            lines.append(f'    ... {len(items) - show} more')
        if not apply_:
            lines.append('  dry run (nothing copied)')
            return lines, False
        failed = False
        for x in items:
            os.makedirs(os.path.dirname(x['dst']), exist_ok=True)
            shutil.copy2(x['src'], x['dst'])
            if sha(x['src']) != sha(x['dst']):
                failed = True
                lines.append(f'    FAIL bytes differ after copy: {x["name"]}')
        lines.append('  copied' + (' - FAILED' if failed else ', bytes identical'))
        return lines, failed

    def sync_reports(label, pats, show, apply_):
        """Land a family of reports; returns (lines, failed)."""
        return sync_items(label, manifest_plan(pats), show, apply_)

    man_lines, man_failed = [], False
    if args.manifests:
        man_lines, man_failed = sync_reports('manifest sync', None, args.show, args.apply)

    art_lines, art_failed = [], False
    if args.artefacts:
        art_lines, art_failed = sync_reports(f'artefact sync ({args.date})',
                                             artefact_pats(args.date), args.show, args.apply)

    cache_lines, cache_failed = [], False
    if args.caches:
        items = cache_plan()
        refused = [x for x in items if x.get('refused')]
        items = [x for x in items if not x.get('refused')]
        cache_lines = ['cache sync: %d answer cache(s) the repo is behind on (%d B)'
                       % (len(items), sum(x['bytes'] for x in items))]
        for x in items[:args.show]:
            cache_lines.append('    %s  (%d -> %d entries)  ->  %s'
                               % (os.path.relpath(x['src'], ROOT).replace(os.sep, '/'),
                                  x['entries'][0], x['entries'][1],
                                  os.path.relpath(x['dst'], ROOT).replace(os.sep, '/')))
        for x in refused:
            cache_lines.append('    REFUSED %s: the repo holds %d answers, this machine %d'
                               % (x['name'], x['entries'][0], x['entries'][1]))
            cache_failed = True
        if not items and not refused:
            cache_lines = ['cache sync: the repo already holds every answer cache as it is here']
        elif args.apply:
            for x in items:
                shutil.copy2(x['src'], x['dst'])
                same = sha(x['src']) == sha(x['dst'])
                cache_lines.append('    copied %s, bytes identical: %s' % (x['name'], same))
                cache_failed = cache_failed or not same
        else:
            cache_lines.append('  dry run (nothing copied)')

    ev_lines, ev_failed = [], False
    if args.evidence:
        items, conflicts = evidence_items(args.evidence)
        ev_lines, ev_failed = sync_items('evidence sync', items, args.show, args.apply)
        for c in conflicts:
            ev_lines.append('    held: %s  (%s)'
                            % (c.get('file') or c.get('spec'), c['why']))
        if conflicts:
            ev_failed = True

    tracked = tracked_names()
    T.build(force=True)
    # one entry per missing NAME: the same cache can sit in text_body/ and in a
    # working batch folder, and it is still one artefact to land
    seen = {}
    for _stem, kind, path in T.all_paths():
        rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
        if rel.startswith('_repo/'):
            continue
        name = os.path.basename(path)
        if name in tracked or name in seen:
            continue
        seen[name] = (kind, path, rel)

    plan = []
    for name, (kind, path, rel) in sorted(seen.items()):
        p = C.parse_name(name)
        if not p['doi']:
            continue                        # not DOI-addressable: it cannot be landed
        is_txt = name.endswith('.txt')
        if is_txt:
            folder = 'si_text' if kind == C.SI else 'paper_text'
            dst = os.path.join(PKG, folder, f'working_backlog_{args.date}')
        elif args.documents:
            # LFS routes `papers/**` and `si/**`. SI has no batch folders any more
            # (`si_flatten.py` removed them), so the shelf decides the slot instead
            # of the date this happens to be landed on.
            dst = (os.path.join(PKG, 'papers') if kind == C.MAIN
                   else os.path.dirname(F.landing_target(name)))
        else:
            continue                        # documents stay a deliberate decision
        plan.append({'name': name, 'kind': kind, 'src': rel,
                     'dst': os.path.relpath(dst, ROOT).replace(os.sep, '/'),
                     'bytes': os.path.getsize(path), 'txt': is_txt})

    # two items for one paper make a folder, even when neither is on disk yet -
    # the shelf decision above only sees what has already landed
    si_groups = {}
    for x in plan:
        if not x['txt'] and x['kind'] == C.SI:
            si_groups.setdefault(C.doi_stem(C.parse_name(x['name'])['doi']), []).append(x)
    for stem, group in si_groups.items():
        if len(group) > 1:
            rel = os.path.relpath(os.path.join(F.SI, stem), ROOT).replace(os.sep, '/')
            for x in group:
                x['dst'] = rel

    n_txt = sum(1 for x in plan if x['txt'])
    n_doc = len(plan) - n_txt
    lines = [f'repo land: {len(plan)} artefact(s) planned - caches {n_txt}, documents {n_doc}',
             f'  documents               : '
             + ('included, they route to LFS' if args.documents
                else 'excluded by default - pass --documents to land them too'),
             f'  bytes to copy           : {sum(x["bytes"] for x in plan)}',
             f'  mode                    : {"APPLY" if args.apply else "dry run (nothing copied)"}']
    for x in plan[:args.show]:
        lines.append(f'    {x["src"]}  ->  {x["dst"]}/{x["name"]}  ({x["bytes"]} B)')
    if len(plan) > args.show:
        lines.append(f'    ... {len(plan) - args.show} more')
    deferred = sorted(n for n, (_k, _p, _r) in seen.items()
                      if not n.endswith('.txt') and n not in {x['name'] for x in plan})
    if deferred:
        doc_bytes = sum(os.path.getsize(seen[n][1]) for n in deferred)
        lines.append(f'  held back (not DOI-addressable or documents without --documents): '
                     f'{len(deferred)} ({doc_bytes} B) e.g. {deferred[:4]}')

    landed = skipped = failed = 0
    if args.apply:
        for x in plan:
            src = os.path.join(ROOT, x['src'].replace('/', os.sep))
            dst_dir = os.path.join(ROOT, x['dst'].replace('/', os.sep))
            dst = os.path.join(dst_dir, x['name'])
            if os.path.exists(dst):
                skipped += 1                # the repo copy wins: never overwrite
                continue
            os.makedirs(dst_dir, exist_ok=True)
            shutil.copy2(src, dst)
            if sha(src) == sha(dst):
                landed += 1
            else:
                os.remove(dst)
                failed += 1
                lines.append(f'    FAIL bytes differ after copy: {x["name"]}')
        lines.append(f'  landed {landed} | skipped (repo already had it) {skipped} | failed {failed}')
    lines.append('  verdict_landed: ' + ('nothing was copied, this was a plan'
                                        if not args.apply else
                                        ('yes' if failed == 0 and landed + skipped == len(plan)
                                         else 'no')))
    if args.apply and landed:
        lines.append('  next: git -C _repo add the new folders, then re-run repo_lint.py')

    text = '\n'.join(db_lines + man_lines + art_lines + cache_lines + ev_lines + lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', args.out)
    sys.exit(1 if (failed or db_failed or man_failed or art_failed
                   or cache_failed or ev_failed) else 0)


if __name__ == '__main__':
    main()
