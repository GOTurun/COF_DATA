# -*- coding: utf-8 -*-
"""
apply_dois.py - write resolved paper DOIs back into the COF dataset.

Reads a database (default cof_data_smiles.json) + doi_map.json (from
resolve_dois.py) and writes a NEW file (never overwrites):
  cof_data_smiles_dois.json

Each top-level entry gains:
  paper_doi     str or null   DOI of the (first-report) paper
  paper_title   str or null
  paper_year    int or null
  paper_match   'title'|'abstract' or null   how the name was matched
  paper_source  'openalex'|'crossref'|'manual' or null
  paper_journal str or null
  paper_status  'verified'|'rejected'|'unresolved'|null  review outcome
  paper_review_id  str or null  id in reviewed_doi_overrides.json
  paper_evidence   str or null  evidence quote from the review

Human-review overlays (both keyed by cof_name + normalised ligand-name set,
so same-name recipes do not collide):
  reviewed_doi_overrides.json  - verified DOI written verbatim;
                                 rejected/unresolved entries get their
                                 paper_doi explicitly nulled, never falling
                                 back to the name-level automatic hit.
  record_repairs.json          - field-level fixes; only status='applied'
                                 entries are written (pending = risk note
                                 only, value untouched).

Usage:
  python apply_dois.py [database.json] [--map doi_map.json] [--out out.json]
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

OVERRIDES_F = 'reviewed_doi_overrides.json'
REPAIRS_F = 'record_repairs.json'


def _norm(s):
    return re.sub(r'\s+', ' ', str(s or '').lower()).strip(' .;-')


def recipe_key(entry):
    """(cof_name, frozenset(normalised ligand names)) for overlay matching."""
    name = _norm(entry.get('cof_name'))
    lig = frozenset(_norm(l.get('name')) for l in entry.get('ligands') or [])
    return name, lig


def matches(review, entry):
    if _norm(review.get('cof_name')) != recipe_key(entry)[0]:
        return False
    rl = review.get('ligand_names')
    if not rl:                      # name-only review: matches all dup records
        return True
    return frozenset(_norm(x) for x in rl) == recipe_key(entry)[1]


def set_path(entry, path, value):
    """Set entry[path] where path is like 'ligands[1].smiles'."""
    node = entry
    parts = re.findall(r'([^.\[\]]+)(?:\[(\d+)\])?', path)
    for i, (key, idx) in enumerate(parts):
        last = i == len(parts) - 1
        if idx == '':
            if last:
                node[key] = value
                return True
            node = node.setdefault(key, {})
        else:
            lst = node.setdefault(key, [])
            i0 = int(idx)
            if i0 >= len(lst):
                return False
            if last:
                lst[i0] = value
                return True
            node = lst[i0]
    return False


def main():
    args = sys.argv[1:]
    path = 'cof_data_smiles.json'
    map_path = 'doi_map.json'
    out_path = 'cof_data_smiles_dois.json'
    if '--map' in args:
        map_path = args[args.index('--map') + 1]
    if '--out' in args:
        out_path = args[args.index('--out') + 1]
    pos = [a for a in args if not a.startswith('-')
           and a not in (map_path, out_path)]
    if pos:
        path = pos[0]

    data = json.load(open(path, encoding='utf-8'))
    m = json.load(open(map_path, encoding='utf-8'))
    try:
        reviews = json.load(open(OVERRIDES_F, encoding='utf-8')).get('reviews', [])
    except FileNotFoundError:
        reviews = []
    try:
        repairs = json.load(open(REPAIRS_F, encoding='utf-8')).get('repairs', [])
    except FileNotFoundError:
        repairs = []

    n_filled, n_null, n_missing = 0, 0, 0
    n_verified = n_rejected = n_unresolved = n_repaired = 0
    for e in data:
        name = (e.get('cof_name') or '').strip()
        v = m.get(name)
        if v and v.get('doi'):
            e['paper_doi'] = v['doi']
            e['paper_title'] = v.get('title')
            e['paper_year'] = v.get('year')
            e['paper_journal'] = v.get('journal')
            e['paper_match'] = v.get('match')
            e['paper_source'] = v.get('source')
            n_filled += 1
        elif name in m:
            e['paper_doi'] = None            # looked up, nothing found
            n_null += 1
        else:
            n_missing += 1                   # not in map (shouldn't happen)

        # ---- human-review overrides (win over automatic assignment) ----
        for r in reviews:
            if not matches(r, e):
                continue
            status = r.get('status')
            for k in ('paper_doi', 'paper_title', 'paper_journal', 'paper_year',
                      'paper_match'):
                e[k] = None
            if status == 'verified':
                e['paper_doi'] = r['doi']
                e['paper_title'] = r.get('title')
                e['paper_journal'] = r.get('journal')
                e['paper_year'] = r.get('year')
                e['paper_source'] = 'manual'
                n_verified += 1
            elif status == 'rejected':
                e['paper_source'] = None
                n_rejected += 1
            else:                              # unresolved
                e['paper_source'] = None
                n_unresolved += 1
            e['paper_status'] = status
            e['paper_review_id'] = r.get('review_id')
            e['paper_evidence'] = r.get('evidence')

        # ---- record-level field repairs ----
        for rp in repairs:
            if rp.get('status') != 'applied' or not matches(rp, e):
                continue
            nv = rp.get('new_value')
            if set_path(e, rp['field'], nv):
                n_repaired += 1

    json.dump(data, open(out_path, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('entries: %d | doi filled: %d | null: %d | not in map: %d'
          % (len(data), n_filled, n_null, n_missing))
    print('review overrides: verified=%d rejected=%d unresolved=%d | field repairs: %d'
          % (n_verified, n_rejected, n_unresolved, n_repaired))
    print('-> %s' % out_path)


if __name__ == '__main__':
    main()
