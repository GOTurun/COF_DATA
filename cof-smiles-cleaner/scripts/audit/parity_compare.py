# -*- coding: utf-8 -*-
"""Compare a report produced on this machine with the same report from a fresh clone.

`clone_parity.sh` runs both guards inside a `git clone` and copies the reports
back. Reading the two JSONs by eye is how a real gap was almost missed on
2026-10-29: five Elsevier SI caches existed only on this machine because their
`.docx` had never been committed, and the only number that showed it was
`caches.SI` being 5 bigger locally. So the difference that MATTERS is asserted
here, and the difference that is only "a clone holds fewer working copies" is
named and excused.

Exit 1 when any verdict-bearing value differs.

Usage:
  python 工作_si_main/parity_compare.py \
      --local 数据文件/_evidence_verify_20261029_hunt.json \
      --clone _repo/cof-smiles-cleaner/data/audit_20261029/_evidence_verify_clone_test.json
  python 工作_si_main/parity_compare.py --local ..._naming_regression_*.json \
      --clone ..._naming_regression_clone_test.json
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# the verifier: everything that a verdict rests on. `caches` is split because
# paths/working-copy counters legitimately differ.
VERIFY_EQUAL = ('verified_rows', 'verbatim_found', 'partial_match', 'found_in',
                'no_quote_dois', 'evidence_provenance', 'quote_account',
                'by_source_status')
VERIFY_CACHES = ('dois', 'main', 'SI')
VERIFY_EXCUSED = ('paths', 'paper_text_work', 'si_text_work', 'paper_text', 'si_text')

# the regression: the counts that shrink with the corpus are not compared for
# equality; the invariants inside them are, plus the index's DOI-level totals.
REGRESSION_SITES = (
    ('A_corpus', ('duplicate_document_slots', 'duplicate_cache_names')),
    ('B_manifest', ('nothing_deleted', 'repo_new_targets_present',
                     'repo_old_names_absent')),
    ('C_round_trip', ('mismatches',)),
    ('D_legacy_parse', ('resolve_as_expected',)),
    ('E_si_probe', ('unexplained_differences', 'identical')),
    ('E_audit_body', ('unexplained_differences',)),
    ('G_index', ('as_expected', 'sample_dois')),
    ('H_writer_contract', ('routed_through_cofnames', 'scripts',
                           'cache_name_mismatches')),
    ('I_kind_vs_content', ('main_caches_opening_with_an_si_header',
                           'main_caches_opening_with_a_paged_si_header',
                           'main_caches_contained_in_the_si_cache',
                           'dois_with_a_conflict')),
    ('J_intake_registered', ('all_registered', 'unreachable_named',
                             'documents_without_a_doi_name')),
)


def get(d, path):
    cur = d
    for p in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


def compare(local, clone, lines):
    fail = []
    if 'verified_rows' in local:
        kind = 'verify_evidence'
        for k in VERIFY_EQUAL:
            a, b = local.get(k), clone.get(k)
            tag = 'EQUAL' if a == b else 'DIFFERENT'
            lines.append(f'  {tag}  {k}: local={json.dumps(a, ensure_ascii=False)} '
                         f'clone={json.dumps(b, ensure_ascii=False)}')
            if a != b:
                fail.append(k)
        al = local.get('rows') or []
        bl = clone.get('rows') or []
        lines.append(f'  {"EQUAL" if len(al) == len(bl) else "DIFFERENT"}  rows: '
                     f'{len(al)} vs {len(bl)}')
        if len(al) != len(bl):
            fail.append('rows')
        ca, cb = local.get('caches') or {}, clone.get('caches') or {}
        for k in VERIFY_CACHES:
            ok = ca.get(k) == cb.get(k)
            lines.append(f'  {"EQUAL" if ok else "DIFFERENT"}  caches.{k}: '
                         f'{ca.get(k)} vs {cb.get(k)}')
            if not ok:
                fail.append('caches.' + k)
        for k in VERIFY_EXCUSED:
            if k in ca or k in cb:
                lines.append(f'  excused     caches.{k}: {ca.get(k)} vs {cb.get(k)} '
                             '(working copies are not in the repo)')
    elif 'A_corpus' in local:
        kind = 'naming_regression'
        # The three verdicts are top-level booleans, not nested dicts. Reading them as
        # `get(local, (name, name))` returned None on both sides and printed EQUAL,
        # so the single claim a clone must reproduce was the one never compared.
        for k in ('verdict_rename_neutral', 'verdict_writer_contract',
                  'verdict_intake_registered'):
            a, b = local.get(k), clone.get(k)
            ok = a == b
            lines.append(f'  {"EQUAL" if ok else "DIFFERENT"}  {k}: '
                         f'{json.dumps(a, ensure_ascii=False)} vs '
                         f'{json.dumps(b, ensure_ascii=False)}')
            if not ok:
                fail.append(k)
        for site, keys in REGRESSION_SITES:
            for k in keys:
                a, b = get(local, (site, k)), get(clone, (site, k))
                ok = a == b
                lines.append(f'  {"EQUAL" if ok else "DIFFERENT"}  {site}.{k}: '
                             f'{json.dumps(a, ensure_ascii=False)} vs '
                             f'{json.dumps(b, ensure_ascii=False)}')
                if not ok:
                    fail.append(f'{site}.{k}')
        ga, gb = local.get('G_index', {}).get('corpus', {}), \
            clone.get('G_index', {}).get('corpus', {})
        for k in ('dois', 'main', 'SI'):
            ok = ga.get(k) == gb.get(k)
            lines.append(f'  {"EQUAL" if ok else "DIFFERENT"}  G_index.corpus.{k}: '
                         f'{ga.get(k)} vs {gb.get(k)}')
            if not ok:
                fail.append('G_index.corpus.' + k)
        for k in ('paths',):
            lines.append(f'  excused     G_index.corpus.{k}: {ga.get(k)} vs '
                         f'{gb.get(k)} (a clone holds less, not less evidence)')
        for k, note in (('working_entries_absent_here',
                        'the clone has no 工作_si_main, so its working-tree renames '
                        'are simply absent there'),
                        ('moved_on_by_a_later_manifest',
                         'some successors of a rename live in the working tree')):
            a, b = get(local, ('B_manifest', k)), get(clone, ('B_manifest', k))
            lines.append(f'  excused     B_manifest.{k}: {a} vs {b} ({note})')
        for site in ('A_corpus', 'C_round_trip', 'H_writer_contract'):
            k = {'A_corpus': 'files_scanned', 'C_round_trip': 'checked',
                 'H_writer_contract': 'cache_name_derives'}[site]
            a, b = get(local, (site, k)), get(clone, (site, k))
            rel = 'greater locally' if (a or 0) >= (b or 0) else 'GREATER IN CLONE'
            lines.append(f'  size-only   {site}.{k}: {a} vs {b} ({rel})')
            if (b or 0) > (a or 0):
                fail.append(site + '.' + k)
    else:
        raise SystemExit('neither report shape recognised (no verified_rows, no A_corpus)')
    return kind, fail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local', required=True)
    ap.add_argument('--clone', required=True)
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    local = json.load(open(args.local, encoding='utf-8'))
    clone = json.load(open(args.clone, encoding='utf-8'))
    lines = ['clone parity compared', '  local ' + os.path.relpath(args.local, ROOT).replace(os.sep, '/'),
             '  clone ' + os.path.relpath(args.clone, ROOT).replace(os.sep, '/')]
    kind, fail = compare(local, clone, lines)
    lines.append(f'  report kind: {kind}')
    lines.append('  verdict_parity: ' + ('fail' if fail else 'pass'))
    for f in fail:
        lines.append('    FAIL ' + f + ' - a clone does not reproduce this number')
    text = '\n'.join(lines)
    print(text)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text + '\n')
        print('wrote', args.out)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
