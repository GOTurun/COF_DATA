"""Naming-contract regression: prove the 20261028 rename changed names, not numbers.

Read-only. Writes one report JSON. Every check is re-runnable on a fresh clone,
so a reviewer can confirm the same thing the working tree did:

  A  corpus audit   - every file parses; names are canonical or a known legacy
                      spelling; no DOI has two `__main` in one folder; no two
                      files want the same target name.
  B  rename manifest- each `moved.new` exists and each `moved.old` is gone, so
                      the manifest describes the disk, not an intention.
  C  round-trip     - build() of what parse_name() read gives the same
                      (doi, kind, part, tool); a name that does not survive its
                      own parse is a loader bug waiting to happen.
  D  legacy parse   - the pre-rename spellings still resolve to the right kind,
                      which is what lets old caches keep being read.
  E  pre/post score - the two scored artefacts (si_probe, audit_body_candidates)
                      compared row by row against their pre-rename baselines.
                      A status may only change where the DB itself settled in
                      round si_audit_20261028; anything else is a regression.
  F  counters         - the evidence verifier's totals, pulled from its report.
  G  index            - both spellings of one DOI resolve through textindex.
  H  writer contract  - the scheme is not only a description of the corpus but a
                        rule for writing it: every producer names its outputs
                        through cofnames, nothing writes a Ghostscript dump any
                        more, and for every document on disk cache_name() gives
                        back a name that parses to the same document.
  I  kind vs content  - an honesty check on the names themselves: a `__main`
                        cache whose text is the SI is a naming failure no loader
                        can undo, so it is counted and listed here rather than
                        hidden. Reported, not gated - it is a finding about the
                        corpus, not about the rename.

Usage:  python 工作_si_main/naming_regression.py [--out PATH]
"""
import argparse
import ast
import collections
import glob
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

# a hand-parsed script that can put bytes on disk: the class `--help` must not trigger
WRITE_RE = re.compile(r"open\([^)\n]*['\"][wa]b?['\"]|json\.dump\(|shutil\.(copy|move)|"
                      r"os\.(replace|remove|rename)|\.unlink\(|to_csv\(|requests\.|"
                      r"urlopen\(|urllib\.request")
ENTRY_RE = re.compile(r"^if __name__ == ['\"]__main__['\"]:$", re.M)
# the three spellings of "this script answers --help before it does anything"
HELP_RE = re.compile(r"answer_if_help|['\"]--help['\"][^\n]*\bin sys\.argv\b|"
                     r"sys\.argv[^\n]*['\"]--help['\"]")

import cofnames as C          # noqa: E402
import textindex as T         # noqa: E402

DATA = os.path.join(ROOT, '数据文件')
REPO_DATA = os.path.join(ROOT, '_repo', 'cof-smiles-cleaner', 'data', 'audit_20261028')
REPO_DATA_ALL = sorted(glob.glob(os.path.join(ROOT, '_repo', 'cof-smiles-cleaner',
                                              'data', 'audit_*')))


def repo_artifact(name):
    """The committed copy of a dated report, whichever batch folder it is in.

    `REPO_DATA` names one day; the audits now span several, and a hard-coded day
    means a later report is only ever found on the machine that wrote it - which
    is exactly the "reproducible here, missing in the clone" failure this script
    exists to catch. `artifact()` below still prefers the working copy.
    """
    for folder in REPO_DATA_ALL:
        p = os.path.join(folder, name)
        if os.path.exists(p):
            return p
    return os.path.join(REPO_DATA, name)
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
ROUND = 'si_audit_20261028'


def walk_scan_dirs():
    """Every file the index is allowed to read, as (abs_path, rel_path).

    Walked from textindex.FOLDERS so this audit covers exactly the corpus the
    loaders see - the same 4000-odd paths, no more.
    """
    out = []
    for rel, _dir_kind in T.FOLDERS:
        d = os.path.join(ROOT, rel.replace('/', os.sep))
        if not os.path.isdir(d):
            continue
        for fp in T._walk(d):
            out.append((fp, os.path.relpath(fp, ROOT).replace(os.sep, '/')))
    return out


def check_corpus():
    """A: parse every file; flag unparseable, non-canonical, and collisions.

    "Two __main in one folder" is only a problem for documents - one article is
    allowed `__main.pdf` next to `__main__mu.txt` and `__main__layout.txt`,
    because those are three extractions of the same file, not two articles.
    """
    files = walk_scan_dirs()
    parsed = unparseable = canonical = legacy = skipped = 0
    doc_slot = collections.Counter()      # (folder, doi, kind, part) -> documents
    # the same document asked of the *shelf* instead of the folder: a name that
    # exists flat under si/ and again inside si/<doi>/ is one paper in two places,
    # which is what si_flatten exists to prevent and what `doc_slot` cannot see
    # because a folder is part of its key.
    doc_place = collections.Counter()     # (root, doi, kind, part, ext) -> paths
    doc_place_paths = collections.defaultdict(list)
    txt_slot = collections.Counter()      # (folder, target name) -> caches
    by_kind = collections.Counter()
    legacy_samples = []
    magic_checked = magic_mismatch = 0
    magic_examples = []
    seen = set()
    for fp, rel in files:
        if rel in seen:
            continue
        seen.add(rel)
        fn = os.path.basename(fp)
        p = C.parse_name(fn)
        if not p['doi']:
            unparseable += 1
            continue
        parsed += 1
        kind = p['kind']
        by_kind[kind or 'name says nothing (folder decides)'] += 1
        if p['canonical']:
            canonical += 1
        else:
            legacy += 1
            if len(legacy_samples) < 12:
                legacy_samples.append(rel)
        folder = os.path.dirname(fp)
        if p['ext'] in T.DOC_EXT and kind:
            doc_slot[(folder, p['doi'], kind, p['part'])] += 1
            parts = rel.replace(os.sep, '/').split('/')
            # the shelf, not the folder: `papers/...` and `si/...` are two answers
            # to the same question, and `si/x__SI.pdf` beside `si/x/x__SI.pdf` is
            # the same answer written twice.
            shelf = (parts[parts.index('cof-smiles-cleaner') + 1]
                     if 'cof-smiles-cleaner' in parts and
                     len(parts) > parts.index('cof-smiles-cleaner') + 1
                     else parts[0])
            place = (shelf, p['doi'], kind, p['part'], p['ext'])
            doc_place[place] += 1
            if len(doc_place_paths[place]) < 3:
                doc_place_paths[place].append(rel)
            got = C.magic_class(fp)
            want = C.MAGIC_BY_EXT.get(p['ext'])
            if want and got:
                magic_checked += 1
                if got != want:
                    magic_mismatch += 1
                    if len(magic_examples) < 10:
                        magic_examples.append({'file': rel, 'name_says': p['ext'],
                                               'bytes_are': got})
        elif p['ext'] == '.txt' and kind:
            txt_slot[(folder, C.build(p['doi'], kind, part=p['part'],
                                      tool=p['tool'], ext='.txt'))] += 1
        else:
            skipped += 1
    return {
        'files_scanned': len(seen),
        'with_doi': parsed,
        'no_doi_in_name': unparseable,
        'canonical': canonical,
        'legacy_spelling': legacy,
        'legacy_examples': legacy_samples,
        'by_kind': dict(by_kind),
        'other_exts': skipped,
        'folders_with_2_plus_mains_of_one_doi': sum(1 for v in doc_slot.values() if v > 1),
        'duplicate_document_slots': sum(1 for v in doc_slot.values() if v > 1),
        'document_in_two_places': sum(1 for v in doc_place.values() if v > 1),
        'two_places_examples': [doc_place_paths[k] for k in doc_place
                                if doc_place[k] > 1][:6],
        # same document, two shelves: reported, not yet gated. `papers/x__SI.pdf`
        # and `si/x__SI.pdf` are a pre-existing pile the flatten rules did not
        # create; retiring a side needs a manifest and a byte comparison, not a
        # verdict flipped in a guard run.
        'document_on_two_shelves': len([
            k for k in {(d[1], d[2], d[3], d[4]) for d in doc_place}
            if len({d[0] for d in doc_place
                    if (d[1], d[2], d[3], d[4]) == (k[0], k[1], k[2], k[3])}) > 1]),
        'duplicate_cache_names': sum(1 for v in txt_slot.values() if v > 1),
        # the name promises a container; the first bytes either keep that promise
        # or the extractor reads nothing and the row looks like it has no text
        'document_magic_checked': magic_checked,
        'document_magic_mismatch': magic_mismatch,
        'magic_examples': magic_examples,
    }


def later_moves():
    """old -> new for every rename manifest written after the bulk one.

    B is the "nothing disappeared" guard, and it is supposed to be strict: an
    unaccounted file is a broken evidence chain. But the corpus does move on -
    the 2026-10-28 relabel took 390 files whose `__main` name was wrong and put
    them under `__SI`, so the bulk manifest's `new` name is no longer on disk for
    them. The account is the manifest, so the manifest is what this reads: an
    entry that has a recorded successor, present on disk under that successor's
    name, is not a deletion.
    """
    out, files, seen = {}, [], set()
    for folder in (DATA, *REPO_DATA_ALL):
        # `_si_flatten_` is the same kind of account as a relabel: the bytes are
        # still here, under another path, because si/ stopped being organised by
        # download batch. Without it, flattening 600 files reads as deleting them.
        for pat in ('_relabels_*.json', '_reattribute_*.json', '_si_flatten_*.json'):
            for p in sorted(glob.glob(os.path.join(folder, pat))):
                if p.endswith('.undone.json'):
                    continue          # a revert records the way back, not a move
                if p.endswith('_plan.json') or p.endswith('_blocked.json'):
                    continue          # a plan is not an account of anything
                try:
                    m = json.load(open(p, encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if m.get('direction') not in (None, 'relabel', 'reattribute',
                                              'flatten'):
                    continue
                if m.get('applied') is False:
                    # fix_cache_doi.py writes a plan even in a dry run; an
                    # un-applied plan must not excuse a missing file, or B would
                    # bless a move that never happened
                    continue

                if os.path.basename(p) not in seen:
                    # the same manifest is normally read twice: once from the
                    # working 数据文件/, once from the repo copy that documents it
                    seen.add(os.path.basename(p))
                    files.append(os.path.basename(p))
                for mv in m.get('moves', m.get('renames', [])):
                    if mv.get('old') and mv.get('new'):
                        out[mv['old']] = mv['new']
    return out, files


def retired_paths():
    """Paths that a `retire_caches.py` manifest says were deliberately removed.

    B is the "nothing disappeared" guard, and an empty cache is still a file the
    bulk manifest promised. Deleting one by hand would turn that promise red for
    the right reason (the file is gone) and the wrong story (nothing recorded why).
    A retirement manifest is the recorded story: B accepts an absent file whose
    absence is listed, with its size and hash, and counts it apart from a move.
    """
    paths, files, seen = set(), [], set()
    for folder in (DATA, *REPO_DATA_ALL):
        for p in sorted(glob.glob(os.path.join(folder, '_cache_retirements_*.json'))):
            if p.endswith('.undone.json'):
                continue
            base = os.path.basename(p)
            try:
                m = json.load(open(p, encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if m.get('applied') is False or not m.get('retired'):
                continue
            if base not in seen:
                seen.add(base)
                files.append(base)
            for e in m.get('retired', []):
                if e.get('path'):
                    paths.add(e['path'])
    return paths, files


def cleanup_paths():
    """Paths that `corpus_cleanup.py` recorded removing as an exact duplicate.

    The working-tree half of B is a count, not a gate, and it is supposed to mean
    "this machine holds scratch the repo does not". A cleanup removes 4000-odd
    files whose bytes are committed, which would push that count into the
    thousands and make it useless as a signal. The manifest is the account: each
    entry carries the sha256 and the surviving copy, so an absence listed there is
    counted apart from an absence nobody explained.
    """
    paths, files, seen = set(), [], set()
    for folder in (DATA, *REPO_DATA_ALL):
        for p in sorted(glob.glob(os.path.join(folder, '_corpus_cleanup_deleted_*.json'))):
            base = os.path.basename(p)
            try:
                m = json.load(open(p, encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if not m.get('applied') or not m.get('deleted'):
                continue
            if base not in seen:
                seen.add(base)
                files.append(base)
            for e in m['deleted']:
                if e.get('path'):
                    paths.add(e['path'])
    return paths, files


def check_manifest():
    """B: the manifest agrees with the disk.

    The manifest covers the whole working tree; only entries under
    `_repo/cof-smiles-cleaner/` exist in a fresh clone, so the two sets are
    counted apart - otherwise a clone "fails" for not holding this machine's
    scratch folders.
    """
    m = json.load(open(artifact('_renames_20261028.json'), encoding='utf-8'))
    lm, lm_files = later_moves()
    retired, ret_files = retired_paths()
    cleaned, clean_files = cleanup_paths()
    in_repo = lambda e: e['new'].startswith('_repo/')
    repo_e = [e for e in m['moved'] if in_repo(e)]
    work_e = [e for e in m['moved'] if not in_repo(e)]

    def gone(p):
        """absent, but accounted for by a later manifest - any number of hops.

        One hop used to be enough because a file was renamed at most once after
        the bulk pass. On 2026-10-29 a cache moved twice: the kind fix took
        `<bulk new>` to `...__SI__layout.txt`, and the re-attribution then moved
        that to another DOI's name. Walking the chain is what the account means;
        a fixed one-hop read reported a two-hop move as a deletion.
        """
        seen = {p}
        while p in lm:
            p = lm[p]
            if p in seen:
                return False                  # a cycle is not an account of anything
            seen.add(p)
            if os.path.exists(os.path.join(ROOT, p)):
                return True
        return False

    def retired_instead(p):
        """absent because `retire_caches.py` recorded removing it.

        Same chain walk as gone(): a cache can be renamed by a later manifest and
        retired under its new name, and the retirement is still the account for
        the name this manifest promised.
        """
        seen = {p}
        if p in retired:
            return True
        while p in lm:
            p = lm[p]
            if p in seen:
                return False
            seen.add(p)
            if p in retired:
                return True
        return False

    missing, not_gone, work_absent, moved_on, retired_here = [], [], 0, 0, 0
    cleaned_here = 0

    def cleaned_instead(p):
        """absent because `corpus_cleanup.py` proved the bytes are committed.

        Same chain walk as gone(): a cache can be renamed by a later manifest and
        cleaned under its new name, and the cleanup is still the account for the
        name this manifest promised.
        """
        seen = {p}
        if p in cleaned:
            return True
        while p in lm:
            p = lm[p]
            if p in seen:
                return False
            seen.add(p)
            if p in cleaned:
                return True
        return False
    for e in repo_e:
        new, old = os.path.join(ROOT, e['new']), os.path.join(ROOT, e['old'])
        if not os.path.exists(new):
            if gone(e['new']):
                moved_on += 1
            elif retired_instead(e['new']):
                retired_here += 1
            else:
                missing.append(e['new'])
        elif os.path.exists(old) and os.path.normcase(old) != os.path.normcase(new):
            not_gone.append((e['old'], e['new']))
    for e in work_e:
        if not os.path.exists(os.path.join(ROOT, e['new'])):
            if gone(e['new']):
                moved_on += 1
            elif retired_instead(e['new']):
                retired_here += 1
            elif cleaned_instead(e['new']):
                cleaned_here += 1
            else:
                work_absent += 1
    # a collision entry stores the bare new name; it lives where the old one did
    coll = [e for e in m.get('collisions', [])
            if os.path.isdir(os.path.dirname(os.path.join(ROOT, e['old'])))]
    names = None

    def collision_where(e):
        """'working_tree', 'repo_after_cleanup', or '': where the promised name is.

        A collision entry stores the bare new name, and it used to be enough to
        look in the folder the old one lived in. `corpus_cleanup.py` removed that
        assumption along with 1894 duplicate files: the working copy of a name can
        be gone precisely because the committed copy is the same bytes. The rename
        is still on disk, so the account is the cleanup manifest naming that exact
        path plus a corpus index that still resolves the name - two witnesses,
        because either one alone would bless a file that was simply deleted.
        """
        nonlocal names
        folder = os.path.dirname(os.path.join(ROOT, e['old']))
        if os.path.exists(os.path.join(folder, e['new'])):
            return 'working_tree'
        here = os.path.relpath(os.path.join(folder, e['new']), ROOT).replace(os.sep, '/')
        if names is None:
            names = {os.path.basename(p) for _s, _k, p in T.all_paths()}
        if here in cleaned and e['new'] in names:
            return 'repo_after_cleanup'
        return 'nowhere'

    where = collections.Counter(collision_where(e) for e in coll)
    coll_present = where['working_tree']
    coll_in_repo = where['repo_after_cleanup']
    return {
        'scheme': m['scheme'],
        'renamed': m['renamed'],
        'moved_entries': len(m['moved']),
        'moved_in_repo': len(repo_e),
        'moved_in_working_tree': len(work_e),
        'working_entries_absent_here': work_absent,
        'moved_on_by_a_later_manifest': moved_on,
        'later_manifests': lm_files,
        # a retirement is the other way an entry can be absent on purpose: the
        # file is gone and a `retire_caches.py` manifest says it held nothing.
        # Counted apart from a move because the corpus lost a file, not renamed one.
        'retired_by_a_manifest': retired_here,
        'retirement_manifests': ret_files,
        # the fourth way a promised file can be absent on purpose: proven to be
        # an exact duplicate of a committed copy, and removed to reclaim the disk
        'deleted_by_cleanup': cleaned_here,
        'cleanup_manifests': clean_files,
        'repo_new_targets_present': len(repo_e) - len(missing),
        'repo_old_names_absent': len(repo_e) - len(not_gone),
        'missing_new': missing[:10],
        'still_present_old': [list(x) for x in not_gone[:10]],
        'collisions': len(coll),
        'collision_renames_on_disk': coll_present,
        'collision_renames_in_repo_after_cleanup': coll_in_repo,
        'collision_renames_nowhere': where['nowhere'],
        'kept_as_is': len(m.get('kept_as_is', [])),
        'nothing_deleted': not missing and not not_gone,
    }


def check_round_trip():
    """C: parse -> build -> parse is stable for every file that has a kind."""
    bad, n = [], 0
    for fp, rel in walk_scan_dirs():
        fn = os.path.basename(fp)
        p = C.parse_name(fn)
        if not (p['doi'] and p['kind']):
            continue
        n += 1
        q = C.parse_name(C.build(p['doi'], p['kind'], part=p['part'],
                                 tool=p['tool'], ext=p['ext']))
        if (q['doi'], q['kind'], q['part'], q['tool']) != (
                p['doi'], p['kind'], p['part'], p['tool']):
            bad.append({'file': rel,
                        'read': [p['doi'], p['kind'], p['part'], p['tool']],
                        'rebuilt': [q['doi'], q['kind'], q['part'], q['tool']]})
    return {'checked': n, 'mismatches': len(bad), 'examples': bad[:10]}


LEGACY_SPELLINGS = [
    # filename, doi, kind, part, tool - what the pre-rename caches were called.
    # A bare `<doi>.txt` / `<doi>.pdf` has no kind token and parse_name does not
    # invent one: the folder decides (normalize_names rule 3). That is the
    # contract, so it is asserted here rather than papered over.
    ('10.1039_c3ce41091a_mu.txt', '10.1039_c3ce41091a', None, None, 'mu'),
    ('10.1039_c3ce41091a.txt', '10.1039_c3ce41091a', None, None, None),
    ('10.1038_nchem.2444_SI.txt', '10.1038_nchem.2444', C.SI, None, None),
    ('10.1038_nchem.2444_SI_mu.txt', '10.1038_nchem.2444', C.SI, None, 'mu'),
    ('10.1002_adma.202207245_SI-2.pdf', '10.1002_adma.202207245', C.SI, '2', None),
    ('10.1002_adma.202207245_SM.pdf', '10.1002_adma.202207245', C.SI, None, None),
    ('10.1002_anie.201801128.pdf', '10.1002_anie.201801128', None, None, None),
    ('10.1039_c3ce41091a__main__mu.txt', '10.1039_c3ce41091a', C.MAIN, None, 'mu'),
    ('10.1002_adma.202413002__SI.pdf', '10.1002_adma.202413002', C.SI, None, None),
    ('10.1002_adma.202413002__SI-2__docx.txt', '10.1002_adma.202413002', C.SI, '2', 'docx'),
    ('10.1002_adma.202413002__SI.zip', '10.1002_adma.202413002', C.SI, None, None),
]


def check_legacy_parse():
    """D: the old spellings still mean what they meant before the rename."""
    rows = []
    for fn, doi, kind, part, tool in LEGACY_SPELLINGS:
        p = C.parse_name(fn)
        got = (p['doi'], p['kind'], p['part'], p['tool'])
        rows.append({'name': fn, 'got': list(got),
                     'want': [doi, kind, part, tool],
                     'match': got == (doi, kind, part, tool)})
    ok = sum(r['match'] for r in rows)
    return {'spellings': len(rows), 'resolve_as_expected': ok, 'detail': rows}


def settled_rows():
    """Rows the DB itself moved since the baselines were taken."""
    db = json.load(open(DB, encoding='utf-8'))
    out = set()
    for i, row in enumerate(db):
        ev = row.get('paper_evidence')
        if isinstance(ev, dict) and ev.get('round') == ROUND:
            out.add(str(i))
    return out


def _scored(path):
    return json.load(open(path, encoding='utf-8'))


def artifact(local_name):
    """A stored artefact: the working copy if it is there, else the repo's.

    Everything section E needs is committed under
    `data/audit_20261028/` - the scored lists and their pre-rename baselines -
    so a fresh clone reproduces the comparison without this machine ever
    having held the working copies.
    """
    repo = {'_audit_body_candidates.json': '_audit_body_candidates_20261028.json',
            '_si_probe_baseline_prename.json': '_si_probe_prename_baseline.json',
            '_audit_body_candidates_baseline_prename.json':
                '_audit_body_candidates_prename_baseline.json'}
    for cand in (os.path.join(DATA, local_name),
                 repo_artifact(repo.get(local_name, local_name))):
        if os.path.exists(cand):
            return cand
    return os.path.join(DATA, local_name)



def check_scored(baseline_path, current_path, ignore=(), explain=True):
    """E: row-level comparison of one scored artefact.

    `ignore` names fields the rename is *supposed* to change - the stored file
    name of the SI that was read, for instance. Everything else, status and
    quote text alike, has to come out identical.
    """
    base = _scored(baseline_path)
    cur = _scored(current_path)
    settled = settled_rows() if explain else set()
    same = explained = verdict_changed = 0
    offenders = []
    for k in sorted(set(base) | set(cur), key=str):
        if k not in base or k not in cur:
            offenders.append({'idx': k, 'issue': 'present in only one run'})
            continue
        b, c = {f: v for f, v in base[k].items() if f not in ignore}, \
               {f: v for f, v in cur[k].items() if f not in ignore}
        if b == c:
            same += 1
            continue
        bs, cs = b.get('status') or b.get('si_status'), c.get('status') or c.get('si_status')
        if bs != cs and k in settled and cs == 'skip':
            explained += 1                     # the DB settled: skip is correct now
            continue
        offenders.append({'idx': k, 'baseline': b, 'current': c,
                          'settled_this_round': k in settled})
    return {'rows': len(cur), 'identical': same,
            'settled_in_round_' + ROUND: explained,
            'unexplained_differences': len(offenders), 'examples': offenders[:5]}


def check_counters():
    """F: the verifier's own totals, read back from its report."""
    v = json.load(open(artifact('_evidence_verify_20261028.json'), encoding='utf-8'))
    return {k: v[k] for k in ('verified_rows', 'verbatim_found', 'partial_match',
                              'found_in', 'no_quote_dois', 'caches')
            if k in v}


# H - the writers. The scheme only holds if the code that creates files is
# bound to it, so the binding is checked from the source, in a clone, with no
# side effects: a producer that stops importing cofnames, or starts spelling a
# cache name by hand, or brings Ghostscript txtwrite back, fails here.
PRODUCERS = {
    # script: the call that must appear in it
    'extract_body_text.py': 'C.name_for',
    'extract_all_pdfs.py': 'C.build',
    # the extractor names a cache from the stem + kind the *index* resolved for the
    # document, then puts the result through the guard: `si/<doi>/<publisher>.pdf`
    # has no usable name, so deriving the target from the file name is not possible
    'extract_new.py': ('C.name_for', 'C.assert_canonical'),
    'retext.py': 'C.build',
    'si_probe.py': 'C.build',
    # a reader, but it still asks the index for a cache instead of spelling the
    # path, so it belongs in the same list: the contract binds whoever names a file
    'check_kind_guard.py': 'C.cache_name',
    'apply_body_audit.py': 'load_body_file',
    'verify_evidence.py': 'T.cache_file',
    'recheck_queued.py': 'G.load_body_file',
    'recipe_alias_case.py': ('G.load_body_file', 'T.texts'),
    # also a reader: it cuts quotes out of the SI cache the index hands it, and
    # the cut is what a written row rests on, so it may not name a file either
    'cut_si_jobs.py': 'T.texts',
    # the reverse corpus scan and its packer both read caches through the index;
    # the packer additionally prints the cache name into the review table, so a
    # renamed file has to reach it the same way or the table would cite a path
    # that does not exist
    'scan_nodoi_corpus.py': 'T.texts',
    'build_nodoi_jobs.py': 'T.texts',
    # the mention-queue builder reads caches through the index and reports what is
    # on disk for every DOI the trail points at, so "do we already have it" is
    # answered by the index and not by a hand-written path
    'build_nodoi_mention_queue.py': 'T.texts',
    # the body half of the mention trail: it asks the index whether a body is
    # already held before offering any download, and names every landed PDF
    # through cofnames, so the fetch list cannot grow a second spelling either
    'nodoi_body_intake.py': 'C.build',
    # the read-back tools. `index_ls.py` answers "what does the index hold for
    # this DOI" and `spotcheck_rows.py` re-opens the cache a written row names -
    # both used to be throwaway snippets, and a number that came from a snippet
    # cannot be re-measured by anyone, so they are registered like any writer
    'index_ls.py': 'T.texts',
    'spotcheck_rows.py': 'named_text',
    # the fourth question, after "is the quote verbatim", "is the document the
    # article it claims" and "does the sentence make this row's material":
    # "does this document PRINT this row's numbers?" Rows 105/638 passed the first
    # three for one reader and their stored recipe belongs to another paper's SI,
    # so the test cannot be a reader's memory - it reads caches through the index.
    'condition_mismatch.py': 'T.read_texts',
    # the entitled leg's landing half: it never names a corpus file itself - it
    # refuses non-document bytes, then hands the staged copy to `browser_intake.py`,
    # and it asks the index whether that DOI already holds this kind before staging
    # a second part. Both of those calls are the contract, so a batch that arrives
    # without a person is claimed exactly like one a person saved by hand.
    'session_transfer.py': ('T.texts', 'browser_intake.py'),
    # the shortlist reads the corpus through the index to decide which candidates a
    # fine pass can already open, so it belongs to the same guard as the scanner
    'nodoi_shortlist.py': 'T.texts',
    # the batches an independent reader is handed print the cache name beside every
    # quote, so a reader's verdict cites a file that exists; if this globbed for a
    # cache itself, a rename would silently point the reader at nothing
    'reader_batches.py': 'T.texts',
    # the residue of the shortlist becomes a fetch queue, and the corpus is asked
    # first: a download list is one past run's snapshot of what it did not have, so
    # a line the index already answers is reported, not fetched again
    'sl_download_queue.py': ('T.texts', 'C.doi_stem'),
    # the coverage survey reads a DOI's kind the same way, and it has to: a gap
    # reported for the wrong kind sends a fetcher after a file the corpus already
    # holds, and `gap_survey.py` derives every DOI stem with `C.doi_stem` so the
    # queue it writes can be consumed by a fetcher without a second guessing pass
    'gap_survey.py': 'C.doi_stem',
    # the human half of acquisition: a PDF the user clicks down by hand still has to
    # arrive under the name the pipeline reads, so the sheet prints `C.name_for`'s
    # answer beside every link instead of leaving the naming to whoever saves the file.
    # It also asks the index whether a body landed by hand still owes an SI, which is
    # the only way that gap reaches a person at all - the gap survey never saw the DOI.
    'manual_download_sheet.py': ('C.name_for', 'T.texts', 'holding('),
    # durability, from the same census the index gives: `repo_lint.py` asks which
    # artefacts exist only on this machine, `repo_land.py` is the repair step for
    # that answer. Both go through all_paths() rather than walking folders, so
    # what they count is exactly what a reader of the index could read.
    'repo_lint.py': 'T.all_paths',
    'repo_land.py': 'T.all_paths',
    # removal is the third thing a file name can do, after being written and being
    # read. A cache that holds nothing is retired here rather than with `rm`, so
    # the deletion has a manifest and section B can tell "gone" from "gone on
    # purpose"; the name it removes still comes from the index, never typed.
    'retire_caches.py': 'T.all_paths',
    # the browser half of acquisition: a file from ~/Downloads has no name of its
    # own, so its corpus name is built here and `assert_canonical` is what decides
    # whether that name may exist. It also asks the index - not the folder - whether
    # the DOI is already held, which is why it must read through textindex too.
    'browser_intake.py': 'C.build',
    # the entitled-session driver: the page fetches the PDF and the script decides
    # what to do with a file that has arrived in someone's Downloads folder. The
    # corpus name it copies under is built with `C.name_for` and put through
    # `assert_canonical`, and it reads the sheet, which reads the index, so a DOI
    # the corpus already holds never costs a click.
    'entitled_pdf_batch.py': ('C.name_for', 'C.assert_canonical'),
    # crystallographic files are named as the SI they ship with, part number and
    # all, so the CIF pass builds through cofnames and reads the index to find the
    # next free part instead of counting files in one folder.
    'cif_fetch.py': 'C.build',
    # the three headless fetchers name every file they download, and until
    # 2026-10-30 none of them were registered: H proved the pipeline's writers
    # while the scripts that actually put SI on disk sat outside it. The one that
    # was found the same day is the extension - `si_filename(doi, i, 'pdf')` was
    # hardcoded while Nature served a docx, so a document landed under a name its
    # extractor cannot read.
    'fetch_elsevier.py': 'C.si_filename',
    'fetch_epmc_si.py': 'C.si_filename',
    'fetch_springer_nature.py': 'C.si_filename',
    # intake and repair: a rename is the most direct way to write a name, so the
    # canonicaliser, the relabel pass, the DOI-fix pass and the zip dedupe all
    # build through cofnames rather than formatting the shape themselves.
    'normalize_names.py': 'C.build',
    'fix_cache_doi.py': 'C.build',
    'relabel_si.py': 'C.build',
    'check_zip_dupes.py': 'C.si_filename',
    # the repair for the check above: when a document's bytes disagree with the
    # extension its name promises, this renames it - through C.build, so the new
    # name is the same shape the corpus already reads, and into a `_relabels_*`
    # manifest, so section B still accounts for the old one.
    'fix_doc_ext.py': 'C.build',
    # the no-quote pass: it lists the rows that store no quote, then re-scores
    # them against the caches the index hands over. `noquote_rows.py` only asks
    # "is there text for this DOI", `noquote_evidence.py` is the reader that
    # scores; neither may spell a cache path of its own, or a renamed file would
    # make a row look textless.
    'noquote_rows.py': 'T.texts',
    'noquote_evidence.py': 'T.texts',
    # the two sweeps, registered because both decide a file's fate from its name
    # and neither may invent one. `downloads_triage.py` retires a download only
    # against a counterpart `textindex` can resolve, and the one name it does
    # create - a CheckCIF report filed under non_paper_extras - is built and
    # asserted rather than formatted, which is what caught the hand-spelt
    # `'%s_checkcif_report__SI.pdf'` it started with.
    'downloads_triage.py': 'C.build',
    # `scratch_sweep.py` moves root debris and proves it touched no corpus file by
    # taking the index summary before and after, so it is bound to textindex from
    # the reading side: a sweep that walked the folders itself could archive a
    # document the index reads and report the root clean.
    'scratch_sweep.py': 'T.summary',
    # the intake gate that runs before a folder is landed: a document has to print
    # its own DOI. It parses the name through cofnames and refuses a stem that is
    # DOI-shaped but is not a DOI, which is the same predicate `normalize_names`
    # now applies in `decide()` - one rule, in the module that writes names.
    'intake_identity.py': ('C.plausible_doi', 'T.texts'),
    # the working-folder sweep decides what is corpus by asking the index which
    # folders it reads, and proves it touched none of them by comparing
    # `textindex.summary()` before and after - the same contract `scratch_sweep.py`
    # is registered under, for the same reason.
    'workdir_sweep.py': 'T.summary',
    # `prune_backups.py` deletes the oldest database backups. It touches no corpus
    # file by construction - the candidates are `数据文件/*.bak_*` and nothing else -
    # and it says so the same way the two sweeps do, by comparing
    # `textindex.summary()` before and after. It also refuses to run at all unless
    # the live database matches the committed one, because a backup is the only
    # place a written row exists until the state it came from has been pushed.
    'prune_backups.py': 'T.summary',
    # the independent reader's table becomes a job file here, and to do that it
    # has to re-open the cache each PASS rests on - through the index, so a
    # renamed document cannot turn a verified quote into a silent `held`.
    'audit_verdict_filter.py': 'T.texts',
    # the new front door to an outside corpus. It writes nothing into the corpus - it
    # answers one question through the index, "do we already hold this DOI", and that
    # answer has to be the same answer every other tool gives, or a document we own gets
    # downloaded a second time (4 MB, and a name the intake refuses to overwrite).
    'epmc_name_candidates.py': 'T.texts',
}
FORBIDDEN = {'txtwrite': ('sDEVICE=txtwrite', 'gswin64c'),
             # a report stamped with a literal date is a report that never ran:
             # `scan_nodoi_corpus.py` carried 'at': '2026-10-29' for a day it was
             # re-measured on, and nothing but reading the JSON caught it.
             'frozen_run_stamp': ("'at': '20", '"at": "20')}
PRODUCER_FILES = tuple(sorted(PRODUCERS))
# `import <module> [as <alias>]`, indented or not, an optional trailing comment.
# Only this line binds an alias: a call spelled in a comment proves nothing.
IMPORT_ALIAS_RE = re.compile(
    r'^[ \t]*import[ \t]+([A-Za-z_]\w*)(?:[ \t]+as[ \t]+([A-Za-z_]\w*))?[ \t]*(?:#.*)?$',
    re.M)


def loader_route(src, wants, read_src):
    """The one indirect route H accepts: a registered call into a registered loader.

    `recheck_queued.py` never names a cache itself - it asks
    `apply_body_audit.load_body_file`, which reads through textindex and returns
    the cache's own basename. The contract is the whole chain, so the loader's
    side is re-checked from source on every run: the alias must come from a real
    import line, the module must itself be a PRODUCERS entry passing its own
    *direct* import+call contract (one hop only, so a chain of indirect calls
    cannot launder an unbound writer), and the function the call names must
    actually be defined there. An unregistered module, a loader that dropped
    cofnames/textindex, or a call to a function it does not define is no route.
    """
    aliases = {m.group(2) or m.group(1): m.group(1)
               for m in IMPORT_ALIAS_RE.finditer(src)}
    for w in wants:
        m = re.fullmatch(r'([A-Za-z_]\w*)\.([A-Za-z_]\w*)', w)
        if not m:
            continue
        module, attr = aliases.get(m.group(1)), m.group(2)
        fn = (module or '') + '.py'
        if not module or fn not in PRODUCERS:
            continue
        lsrc = read_src(fn)
        lwant = PRODUCERS[fn]
        lwants = (lwant,) if isinstance(lwant, str) else tuple(lwant)
        if (('import cofnames' in lsrc or 'import textindex' in lsrc)
                and all(x in lsrc for x in lwants)
                and re.search(r'^def %s\(' % re.escape(attr), lsrc, re.M)):
            return '%s.%s' % (module, attr)
    return None


def producer_row(fn, want, read_src):
    """One producer's H row, decided from source alone.

    `read_src(name)` returns a script's text ('' when absent), so the decision
    runs on synthetic sources in a test exactly as it runs on the real ones.
    """
    src = read_src(fn)
    # a script that both names a file and asks the index for one has to do both
    # through the module: one call per contract, or a reader could answer
    # "do we hold this?" from a folder it walked itself
    wants = (want,) if isinstance(want, str) else tuple(want)
    # a writer needs cofnames; a reader can be satisfied by textindex, which is
    # the same contract seen from the other side - neither is allowed to spell a
    # path of its own. A producer that imports neither may still route through
    # a registered loader (loader_route); every other producer keeps the strict
    # direct-import rule.
    direct = 'import cofnames' in src or 'import textindex' in src
    via = None if direct else loader_route(src, wants, read_src)
    return {'script': fn, 'present': bool(src),
            'imports_naming_module': direct,
            'naming_route': ('direct' if direct else
                             'loader:' + via if via else None),
            'names_via': '+'.join(wants), 'uses_it': all(w in src for w in wants),
            # the historical bug shape: stem + '_mu.txt' or an f-string
            # that spells a cache out. A docstring that *mentions* the
            # old name is fine; code that writes it is not.
            'hand_spelt_cache': bool(re.search(
                r"\+\s*f?['\"][^'\"]*_mu\.txt|f['\"][^'\"]*_mu\.txt", src))}


def check_writer_contract():
    """H: every producer routes its file names through cofnames.py."""
    def read_src(fn):
        path = os.path.join(HERE, fn)
        if not os.path.exists(path):
            return ''
        with open(path, encoding='utf-8') as f:
            return f.read()
    rows = [producer_row(fn, want, read_src) for fn, want in sorted(PRODUCERS.items())]
    hand = [r['script'] for r in rows if r['hand_spelt_cache']]
    forbid = []
    for label, markers in FORBIDDEN.items():
        for fn in PRODUCER_FILES:
            path = os.path.join(HERE, fn)
            if not os.path.exists(path):
                continue
            src = open(path, encoding='utf-8').read()
            for marker in markers:
                if marker in src:
                    forbid.append({'check': label, 'marker': marker, 'script': fn})
    # cache_name() over the real corpus: the derived cache name must parse back
    # to the same DOI / kind / part as the document it was taken from
    T.build(force=True)
    checked = mismatched = 0
    examples = []
    for fp, rel in walk_scan_dirs():
        p = C.parse_name(os.path.basename(fp))
        if not (p['doi'] and p['kind']) or p['ext'] not in T.DOC_EXT:
            continue
        tool = 'docx' if p['ext'] in ('.docx', '.doc') else 'mu'
        try:
            q = C.parse_name(C.cache_name(os.path.basename(fp), tool))
        except C.BadName as exc:
            mismatched += 1
            if len(examples) < 5:
                examples.append({'file': rel, 'error': str(exc)})
            continue
        checked += 1
        if (q['doi'], q['kind'], q['part']) != (p['doi'], p['kind'], p['part']):
            mismatched += 1
            if len(examples) < 5:
                examples.append({'file': rel, 'derived': C.cache_name(
                    os.path.basename(fp), tool), 'read': [p['doi'], p['kind'], p['part']]})
    # and the guard really refuses the four mistakes that used to happen
    rejects = []
    for bad in ('10.1039_c3ce41091a_mu.txt', '10.1039_c3ce41091a.pdf',
                '10.1039_c3ce41091a__main.txt', '10.1039_c3ce41091a__SI_2.pdf'):
        try:
            C.assert_canonical(bad)
            rejects.append({'name': bad, 'rejected': False})
        except C.BadName:
            rejects.append({'name': bad, 'rejected': True})
    # and the same claim about the mention trail's resolver: a field a Crossref record
    # does not carry is not agreement, it is silence. These are the hits that reached a
    # download list before the rule said so - `10.2139/ssrn.4437970` standing in for a
    # `J. Colloid Interf. Sci. 2023, 629, 750-762` citation (no volume, no journal), and
    # `10.1021/acsaem.3c02484.s001`, which is that article's SI, not the article.
    import build_nodoi_mention_queue as MQ
    good = {'doi': '10.1016/j.jcis.2023.01.043', 'title': 'Phenolic wastewater',
            'year': 2023, 'volume': '629', 'authors': ['Hu', 'Tao']}
    # (what the predicate should return, what it is called, what it returned)
    checks = [
        (True, 'control: a hit that agrees on year, volume and first author',
         MQ.accept_hit(dict(good), '2023', '629', 'hu')),
        (False, 'volume printed by the citation, absent from the hit (a preprint)',
         MQ.accept_hit({**good, 'volume': ''}, '2023', '629', 'hu')),
        (False, 'author list printed by the citation, absent from the hit (an SI object)',
         MQ.accept_hit({**good, 'authors': []}, '2023', '629', 'hu')),
        (False, 'wrong first author, right volume (the self-driving-car "Wang")',
         MQ.accept_hit({**good, 'authors': ['Li', 'Wang']}, '2023', '629', 'hu')),
        (False, 'a DOI cut where the capture regex stopped',
         MQ.plausible_doi('10.1002/anie.202')),
        (True, 'an SI-object DOI folded onto the article it belongs to',
         MQ.canonical_doi('10.1021/acsaem.3c02484.s001') == '10.1021/acsaem.3c02484'),
    ]
    resolver_checks = [{'case': c, 'expect': e, 'got': bool(v)} for e, c, v in checks]
    return {'scripts': len(rows), 'routed_through_cofnames': sum(
        1 for r in rows if r['present'] and r['uses_it'] and r['naming_route']),
        'detail': rows,
        'hand_spelt_cache_in': hand,
        'forbidden_tokens_found': forbid,
        'cache_name_derives': checked, 'cache_name_mismatches': mismatched,
        'examples': examples,
        'assert_canonical_rejects': rejects,
        'resolver_checks': resolver_checks}


def check_kind_vs_content():
    """I: does a `__main` cache actually hold the article?

    Two independent signals, because neither alone is enough:

    * header - a dump that *opens* with "SUPPORTING/SUPPLEMENTARY INFORMATION"
      is the SI, whatever folder it was written into;
    * containment - a `__main` cache whose 6-grams are >=0.90 inside the same
      DOI's `__SI` cache is the same document twice. Measured the other way in
      normalize_names.py: an article against its own SI sits at 0.01-0.06, so
      anything near 1.0 means the two files are one text.

    A mislabel here is not a rename bug: it says a PDF in papers/ (or a cache in
    text_body/) is the SI wearing the article's name, which is what the whole
    scheme exists to make visible. Each hit also reports how many DB rows quote
    it as pdf-body, because that is the number the audit has to look at.
    """
    T.build(force=True)
    head_re = re.compile(r'^\s*(SUPPORTING|SUPPLEMENTARY)\s+INFORMATION', re.I)
    main_txt = collections.defaultdict(list)
    si_txt = collections.defaultdict(list)
    seen = set()
    for fp, rel in walk_scan_dirs():
        if fp in seen:
            continue
        seen.add(fp)
        p = C.parse_name(os.path.basename(fp))
        # only names that SAY what they are: a legacy name in a mixed folder is
        # the folder's business, and folder-decided labels are what this check
        # is meant to interrogate, not use as its reference
        if not (p['doi'] and p['ext'] == '.txt' and '__' in os.path.basename(fp)):
            continue
        if p['kind'] == C.MAIN:
            main_txt[p['doi']].append(fp)
        elif p['kind'] == C.SI:
            si_txt[p['doi']].append(fp)
    header_hits = []
    loose_hits = []
    # Nature and ACS put a page marker on the first line of an SI - "S1
    # Supporting Information for ...", "1 Supporting Information" - which the
    # anchored rule above cannot see. Measured over the corpus, exactly one
    # `__main` cache opens that way (10.1038/s41467-020-15918-1's layout dump,
    # whose whole text is pages S1-S20 with no abstract anywhere), so the looser
    # pattern is reported beside the strict one rather than replacing it: the
    # numbers the relabel was argued from stay the numbers on the page, and a
    # hit here is a lead to check, not a verdict.
    loose_re = re.compile(
        r'^\s*(?:[0-9]+|[SP]?[0-9]{1,3}\s*[.)]?)?\s*'
        r'(SUPPORTING|SUPPLEMENTARY)\s+INFORMATION', re.I)
    for stem, paths in main_txt.items():
        for fp in paths:
            try:
                head = open(fp, encoding='utf-8', errors='ignore').read(80)
            except OSError:
                continue
            if head_re.match(head):
                header_hits.append({'doi': stem, 'file': os.path.relpath(
                    fp, ROOT).replace(os.sep, '/')})
            elif loose_re.match(head):
                loose_hits.append({'doi': stem, 'file': os.path.relpath(
                    fp, ROOT).replace(os.sep, '/'),
                    'head': ' '.join(head.split())[:70]})
    contain_hits = []
    for stem, paths in main_txt.items():
        if not si_txt.get(stem):
            continue
        for fp in paths:
            ov = max(C.overlap(fp, s) for s in si_txt[stem])
            if ov >= 0.90:
                contain_hits.append({'doi': stem, 'file': os.path.relpath(
                    fp, ROOT).replace(os.sep, '/'), 'overlap_with_si': round(ov, 3)})
    hits = {}
    for h in header_hits + contain_hits:
        hits.setdefault(h['doi'], set()).add(h['file'])
    conflict_dois = sorted(hits)
    # what the DB says about those DOIs: rows that call the text the body
    db = json.load(open(DB, encoding='utf-8'))
    rows = db['data'] if isinstance(db, dict) and 'data' in db else db
    affected = collections.Counter()
    for r in rows:
        doi = C.doi_stem(r.get('paper_doi') or '')
        if doi in hits:
            affected[r.get('paper_source') or 'none'] += 1
    return {'main_caches_opening_with_an_si_header': len(header_hits),
            'main_caches_opening_with_a_paged_si_header': len(loose_hits),
            'paged_header_dois': sorted({h['doi'] for h in loose_hits}),
            'main_caches_contained_in_the_si_cache': len(contain_hits),
            'dois_with_a_conflict': len(conflict_dois),
            'conflict_dois': [{'doi': d, 'main_caches': sorted(hits[d])}
                              for d in conflict_dois],
            'examples': [{'doi': d, 'files': sorted(hits[d])[:2]}
                         for d in conflict_dois[:20]],
            'db_rows_by_source_on_conflict_dois': dict(affected),
            'note': 'reported, not gated: a corpus finding, not a rename regression'}


def check_intake_registered():
    """J: every document an intake batch landed is reachable from the index.

    `check_zip_dupes.py --extract` creates 工作_si_main/si_<tag>/ (older batches
    nested theirs under `SI_downloads/`). Registering that folder in
    textindex.FOLDERS is the step that makes it part of the corpus: a batch that
    is not registered stays invisible to reconcile_si.py, which then reports
    those DOIs as still having no SI and puts them back in the download queue -
    the exact failure the "do we already have this?" rule exists to prevent. It
    bit on 2026-10-28 with the 135-DOI ACS batch, so the check is the fix: a
    folder on disk must also be a folder the loaders can see.

    Only names that carry a DOI are required to resolve; a folder holding a
    structure file or a report whose stem is not a DOI is A's business, not J's.
    """
    T.build(force=True)
    reachable = {fp for _key, entries in T._index.items()
                 for _rank, _prio, fp in entries}
    folders, unregistered, docs, unnamed = [], [], 0, 0
    for name in sorted(os.listdir(HERE)):
        d = os.path.join(HERE, name)
        if not (os.path.isdir(d) and name.startswith('si_')):
            continue
        rel = '工作_si_main/' + name
        here_docs = [fp for fp in T._walk(d)
                     if C.parse_name(os.path.basename(fp))['ext'] in T.DOC_EXT]
        parsed = [fp for fp in here_docs if C.parse_name(os.path.basename(fp))['doi']]
        missing = sorted(os.path.relpath(fp, ROOT).replace(os.sep, '/')
                         for fp in here_docs if fp not in reachable and fp in parsed)
        docs += len(parsed)
        unnamed += len(here_docs) - len(parsed)
        folders.append({'folder': rel, 'documents': len(parsed),
                        'reachable': len(parsed) - len(missing)})
        unregistered.extend(missing)
    registered = [r for r, _kind in T.FOLDERS]
    return {'intake_folders': len(folders), 'folders': folders,
            'documents_in_intake': docs,
            'reachable_from_index': docs - len(unregistered),
            'unreachable_named': unregistered[:20],
            'documents_without_a_doi_name': unnamed,
            'folders_registered': [r for r in registered if r.startswith('工作_si_main/si_')],
            # a clone has no 工作_si_main/, so an empty list is not a failure -
            # the claim is "what is on disk is on the index", nowhere is it looser
            'all_registered': not unregistered}


def unittest_help_entry(src):
    """True when `--help` is answered by unittest itself, before any work runs.

    A test CLI's writes live in fixtures inside test methods; `unittest.main()`
    parses argv and exits 0 on -h/--help before a single test is loaded, so K's
    WRITE_RE sees the fixture `open(..., 'w')` and calls the file an unguarded
    writer. The recognition is deliberately narrow and falsifiable: `import
    unittest` must be real, the `__main__` block must be *exactly* one
    `unittest.main(...)` call (a writer that does its job first and calls
    unittest afterwards does not qualify), and nothing at module level may
    match WRITE_RE or be a bare call - module-level work happens before
    unittest ever sees argv. No filename heuristic: any script with this entry
    shape is a test CLI, and no other script is excused.
    """
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return False
    if not any(isinstance(n, ast.Import) and any(a.name == 'unittest' for a in n.names)
               for n in tree.body):
        return False

    def is_main_guard(n):
        t = n.test if isinstance(n, ast.If) else None
        return (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name)
                and t.left.id == '__name__' and len(t.ops) == 1
                and isinstance(t.ops[0], ast.Eq) and len(t.comparators) == 1
                and isinstance(t.comparators[0], ast.Constant)
                and t.comparators[0].value == '__main__')

    def is_unittest_main(stmt):
        return (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                and isinstance(stmt.value.func, ast.Attribute)
                and stmt.value.func.attr == 'main'
                and isinstance(stmt.value.func.value, ast.Name)
                and stmt.value.func.value.id == 'unittest')

    guards = [n for n in tree.body if is_main_guard(n)]
    if not guards or any(g.orelse or len(g.body) != 1 or not is_unittest_main(g.body[0])
                         for g in guards):
        return False
    guard_ids = {id(g) for g in guards}
    for n in tree.body:
        if id(n) in guard_ids or isinstance(n, (ast.Import, ast.ImportFrom,
                                                ast.FunctionDef, ast.AsyncFunctionDef,
                                                ast.ClassDef)):
            continue
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            continue                      # a module docstring is not work
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
            return False                  # a bare call at import time is work
        if WRITE_RE.search(ast.get_source_segment(src, n) or ''):
            return False
    return True


def cli_help_row(fn, src):
    """One script's K row from source, or None when the guard does not apply.

    Factored out of the folder walk so the decision is testable on synthetic
    sources exactly as it runs on the real ones.
    """
    if 'import argparse' in src:
        return None
    hand = 'sys.argv' in src
    # the second class: a script that never reads argv at all, so `--help` and no
    # argument are the same command. `fetch_epmc_si.py --help` was caught doing
    # exactly that on 2026-10-31 - it has no argparse and no sys.argv, and it
    # downloads SI. Only the ones that write bytes or ask the network are red.
    blind = bool(ENTRY_RE.search(src) and WRITE_RE.search(src))
    if not (hand or blind):
        return None
    guarded = bool(HELP_RE.search(src))
    # a unittest CLI answers --help inside unittest.main() before any test
    # (and so any fixture write) runs; recognized only for the exact entry
    # shape unittest_help_entry() proves, never by filename.
    via_unittest = unittest_help_entry(src)
    guarded = guarded or via_unittest
    writes = bool(WRITE_RE.search(src))
    return {'script': fn, 'guarded': guarded, 'writes': writes,
            'argv_read': hand, 'unittest_help_entry': via_unittest}


def check_cli_help_hygiene():
    """K: a script that parses `sys.argv` by hand must answer `--help` before it works.

    On 2026-10-31 eight tools had no argparse, so `--help` parsed as "no flags" and
    probing an interface *did the job*: `scan_nodoi_corpus.py --help` re-read 1446
    documents and overwrote its default artefact, `verify_job_doi_identity.py --help`
    re-ran the default write queue and its Crossref lookups, and
    `build_nodoi_jobs.py --help` rebuilt a lead queue. The guard is four lines, the
    check is source-level, and it costs nothing - so the class cannot come back
    because nobody remembered to ask.

    The first version of this check looked only for `sys.argv[sys.argv.index`, and on
    2026-10-31 `apply_body_audit.py --help` walked straight past it: that file hand-parses
    `'--apply' in sys.argv`, so `--help` ran a full audit pass over 2954 rows and printed
    its UPDATES table. Nothing was written only because the write is default-off - which
    is luck, not a guard. So detection now covers every spelling of hand-parsing, and the
    red is reserved for the scripts that can put bytes on disk: a read-only tool that
    answers `--help` with its normal output is a waste of minutes, a writing one is a
    silent job. Both are counted, neither is hidden.

    A unittest CLI is not a hand-written writer: its fixture writes sit inside test
    methods, and `unittest.main()` answers -h/--help itself before any test runs.
    `unittest_help_entry()` recognizes exactly that entry shape from the AST - a
    pure `unittest.main()` block, a real `import unittest`, and no module-level
    write or bare call - so the recognition is falsifiable and a non-test writer
    gains nothing from it.
    """
    rows, unguarded, readonly = [], [], []
    for fn in sorted(os.listdir(HERE)):
        if not fn.endswith('.py'):
            continue
        if fn in ('cli_help.py', 'add_help_guard.py'):
            continue            # the guard itself, and the tool that installs it
        try:
            with open(os.path.join(HERE, fn), encoding='utf-8',
                      errors='ignore') as f:
                src = f.read()
        except OSError:
            continue
        row = cli_help_row(fn, src)
        if row is None:
            continue
        rows.append(row)
        if not row['guarded']:
            (unguarded if row['writes'] else readonly).append(fn)
    return {'hand_parsed': len(rows), 'scripts': rows,
            'unguarded': unguarded, 'all_guarded': not unguarded,
            'unguarded_read_only': readonly}



def check_index_sees_both_worlds():
    """The index must answer for a DOI whichever spelling is on disk, including
    the answer "this kind is not here".

    The first three lines are pinned fixtures with text on both halves. The
    fourth is the case a pinned fixture cannot hold: an empty answer. It used to
    name `10.1002/anie.202409250`, whose `__main` copies were the SI wearing the
    article's name; after the 2026-10-28 relabel the index said SI paths and no
    main ones, and that was the whole point of the line. On 2026-10-30 the
    entitled batch landed that DOI's real body and the fixture failed - a
    download succeeding looked like a rename regression. So the shape is chosen
    from the index (deterministically: the first DOI in sorted order that has an
    SI and no main), which keeps testing that a missing half reads as missing
    without freezing one DOI's holdings at the day the test was written.
    """
    T.build(force=True)
    hits = collections.Counter()
    sample = []
    # The gap fixture is chosen from the index, and it has to be a gap the index
    # can prove: SI text present, main side answering nothing.
    held = {}
    for stem, k, path in T.all_paths():
        held.setdefault(stem, set()).add(k)
    gap = next((s for s in sorted(held)
                if C.SI in held[s] and C.MAIN not in held[s] and T.texts(s, C.SI)),
               None)
    for doi, kind, expect in (
            ('10.1039/c3ce41091a', C.MAIN, 'text'),
            ('10.1002/adma.202207245', C.SI, 'text'),
            ('10.1038/nchem.2444', C.SI, 'text'),
            (gap, C.SI, 'text'),
            (gap, C.MAIN, 'none')):
        if doi is None:
            continue
        got = T.entries(doi, kind)
        ok = bool(got) if expect == 'text' else not got
        hits['resolved'] += bool(got)
        hits['paths'] += len(got)
        hits['as_expected'] += ok
        sample.append({'doi': doi, 'kind': kind, 'expect': expect,
                       'as_expected': ok, 'paths': len(got),
                       'best': os.path.basename(got[0][2]) if got else None,
                       'tool': C.parse_name(os.path.basename(got[0][2]))['tool']
                       if got else None})
    return {'sample_dois': len(sample), 'with_text': hits['resolved'],
            'as_expected': hits['as_expected'],
            'gap_fixture_doi': gap,
            'paths_total': hits['paths'], 'detail': sample,
            'corpus': T.summary()}


def main():
    ap = argparse.ArgumentParser()
    today = time.strftime('%Y%m%d')
    ap.add_argument('--out', default=os.path.join(
        DATA, f'_naming_regression_{today}.json'))
    a = ap.parse_args()
    rep = {
        # the day this report was produced, not the day the scheme was written:
        # a constant here lets a copy of last week's file pass as tonight's run,
        # and the only thing that caught the copy was comparing sha256 by hand.
        'at': time.strftime('%Y-%m-%d'),
        'scheme': '<doi with / as _>__main|__SI[-n][__tool].<ext>, tool in mu/docx/layout',
        'A_corpus': check_corpus(),
        'B_manifest': check_manifest(),
        'C_round_trip': check_round_trip(),
        'D_legacy_parse': check_legacy_parse(),
        'E_si_probe': check_scored(artifact('_si_probe_baseline_prename.json'),
                                   artifact('_si_probe_20261028.json'),
                                   ignore=('si',)),
        'E_audit_body': check_scored(
            artifact('_audit_body_candidates_baseline_prename.json'),
            artifact('_audit_body_candidates.json')),
        'F_counters': check_counters(),
        'G_index': check_index_sees_both_worlds(),
        'H_writer_contract': check_writer_contract(),
        'I_kind_vs_content': check_kind_vs_content(),
        'J_intake_registered': check_intake_registered(),
        'K_cli_help_hygiene': check_cli_help_hygiene(),
    }
    verdict = (
        rep['B_manifest']['nothing_deleted']
        and (rep['B_manifest']['collision_renames_on_disk']
             + rep['B_manifest']['collision_renames_in_repo_after_cleanup']
             == rep['B_manifest']['collisions'])
        and rep['C_round_trip']['mismatches'] == 0
        and rep['A_corpus']['duplicate_document_slots'] == 0
        and rep['A_corpus']['document_in_two_places'] == 0
        and rep['A_corpus']['duplicate_cache_names'] == 0
        and rep['A_corpus']['document_magic_mismatch'] == 0
        and rep['D_legacy_parse']['resolve_as_expected'] == len(
            rep['D_legacy_parse']['detail'])
        and rep['E_audit_body']['unexplained_differences'] == 0
        and rep['E_si_probe']['unexplained_differences'] == 0
        and rep['G_index']['as_expected'] == rep['G_index']['sample_dois']
    )
    rep['verdict_rename_neutral'] = verdict
    # the writers are a separate claim: the corpus is canonical *and stays* that
    # way, because nothing that creates a file is allowed to name it by hand
    h = rep['H_writer_contract']
    rep['verdict_writer_contract'] = (
        h['routed_through_cofnames'] == h['scripts']
        and not h['hand_spelt_cache_in']
        and not h['forbidden_tokens_found']
        and h['cache_name_mismatches'] == 0
        and all(r['rejected'] for r in h['assert_canonical_rejects'])
        # the resolver rules are asserted, not described: a check that returns the
        # wrong thing - accepting a volume-less preprint, or refusing the control hit -
        # fails the verdict, and the exit code now carries that verdict too
        and all(c['got'] == c['expect'] for c in h['resolver_checks']))
    # a third, separate claim: the corpus on disk is the corpus the loaders read.
    # It is checked here rather than left to reconcile_si.py because an
    # unregistered batch does not look broken - it looks like a missing SI.
    rep['verdict_intake_registered'] = rep['J_intake_registered']['all_registered']
    # a fourth, different claim: an interface question must not be a work order
    rep['verdict_cli_hygiene'] = rep['K_cli_help_hygiene']['all_guarded']
    json.dump(rep, open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    for k, v in rep.items():
        if k in ('at', 'scheme', 'verdict_rename_neutral', 'verdict_writer_contract',
                 'verdict_intake_registered', 'verdict_cli_hygiene'):
            print(f'{k}: {v}')
        else:
            print(f'--- {k}')
            for kk, vv in v.items():
                if kk not in ('examples', 'detail', 'legacy_examples', 'missing_new',
                              'still_present_old', 'conflict_dois'):
                    print(f'      {kk}: {vv}')
    print('\nwrote', os.path.relpath(a.out, ROOT).replace(os.sep, '/'))
    return 0 if (verdict and rep['verdict_writer_contract']
                 and rep['verdict_intake_registered']
                 and rep['verdict_cli_hygiene']) else 1


if __name__ == '__main__':
    sys.exit(main())
