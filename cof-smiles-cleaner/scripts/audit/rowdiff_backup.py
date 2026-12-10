# -*- coding: utf-8 -*-
"""Gate 3: compare a written database against its own timestamped backup.

The comparison is by ROW INDEX, never by a business key. A thousand-plus rows
carry an empty `paper_doi`, so joining on (cof_name, paper_doi) lets those rows
collide with each other and reports hundreds of phantom "modifications"; joining
on index alone reports what actually moved.

Exit code 1 blocks a batch when
  * the row count changed (a write was never allowed to add or drop rows), or
  * a field outside --allow changed, or
  * a row that already held a DOI was overwritten (fill-only discipline).

Usage:
  python 工作_si_main/rowdiff_backup.py --bak 数据文件/cof_data_smiles_dois.json.bak_<stamp> \
      [--out 数据文件/_rowdiff_<round>_<date>.txt] [--allow paper_doi,paper_match,...]
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
ALLOW_DEFAULT = ('paper_doi', 'paper_match', 'paper_source', 'paper_evidence',
                 'audit_notes')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--bak', required=True)
    ap.add_argument('--out', default='')
    ap.add_argument('--allow', default=','.join(ALLOW_DEFAULT))
    args = ap.parse_args()
    allow = set(args.allow.split(',')) - {''}

    cur = json.load(open(args.db, encoding='utf-8'))
    old = json.load(open(args.bak, encoding='utf-8'))
    lines = ['gate 3: row-index diff', '  db   ' + os.path.basename(args.db),
             '  bak  ' + os.path.basename(args.bak),
             f'  rows before={len(old)} after={len(cur)}']
    fail = []
    if len(old) != len(cur):
        fail.append(f'ROW COUNT CHANGED {len(old)} -> {len(cur)}')

    changed = []
    fields = {}
    overwritten_doi = []
    for i, (a, b) in enumerate(zip(old, cur)):
        if a.get('cof_name') != b.get('cof_name'):
            fail.append(f'[{i}] cof_name moved - the two files are not the same order')
            break
        touched = [k for k in set(a) | set(b) if json.dumps(a.get(k), sort_keys=True,
                                                            ensure_ascii=False)
                   != json.dumps(b.get(k), sort_keys=True, ensure_ascii=False)]
        if not touched:
            continue
        changed.append(i)
        for k in touched:
            fields[k] = fields.get(k, 0) + 1
            if k not in allow:
                fail.append(f'[{i}] field outside the allow-list changed: {k}')
        if a.get('paper_doi') and a.get('paper_doi') != b.get('paper_doi'):
            overwritten_doi.append((i, a.get('cof_name'), a.get('paper_doi'),
                                    b.get('paper_doi')))
    lines.append(f'  rows changed: {len(changed)}')
    lines.append('  fields changed: ' + json.dumps(dict(sorted(fields.items())),
                                                   ensure_ascii=False))
    lines.append('  rows whose existing DOI was replaced: ' + str(len(overwritten_doi)))
    for t in overwritten_doi:
        fail.append(f'[{t[0]}] {t[1]}: {t[2]} -> {t[3]} overwrote a written DOI')
    newly = [i for i in changed if not old[i].get('paper_doi') and cur[i].get('paper_doi')]
    lines.append(f'  rows newly given a DOI: {len(newly)}')
    # paper_evidence is a dict on every row this pipeline writes, but legacy rows
    # store a bare string, so the tally has to survive both shapes
    def has_quote(r):
        ev = r.get('paper_evidence')
        return bool(ev.get('quote') if isinstance(ev, dict) else ev)
    lines.append(f'  rows storing a quote: {sum(1 for r in cur if has_quote(r))}')
    lines.append(f'  rows synthesis-verified: {sum(1 for r in cur if r.get("paper_match") == "synthesis-verified")}')
    lines.append(f'  changed row indices: {changed}')
    lines.append('  verdict_fail: ' + ('yes' if fail else 'no'))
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
