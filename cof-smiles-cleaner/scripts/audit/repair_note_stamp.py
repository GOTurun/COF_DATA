"""Correct a scan date printed into `audit_notes`, and nothing else.

`build_nodoi_jobs.py` stamps every queued note with the date of the scan the lead
came from. On 2026-10-30 the scanner still carried a literal `'at': '2026-10-29'`
(fixed the same day, and `naming_regression.FORBIDDEN['frozen_run_stamp']` now
refuses that shape), so 29 rows were written saying "2026-10-29 反向扫描候选" for
a scan that ran on 2026-10-30 and is filed as `_nodoi_scan_20261030f.json`.

The DOI and the quote in those rows are unaffected - this is a date claim, and a
date claim that names the wrong day is the same class of defect as a report that
stamps itself with a day it was not measured on. So the repair goes through a tool
with a backup and a row diff rather than a hand edit:

  * it changes only the leading date token of an `audit_notes` string that matches
    the reverse-scan template, and refuses a row whose note says anything else;
  * it touches no other field, and says which fields moved;
  * rows are taken from a job file, so the repair is scoped to the round that
    carried the bad stamp;
  * default is a report, `--apply` writes, and the write takes its own backup.

Usage:
  python 工作_si_main/repair_note_stamp.py --jobs <round.json> \
      --from 2026-10-29 --to 2026-10-30 [--apply] [--out <json>]
"""
import json
import os
import re
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')

# the one sentence shape the packer writes, with its date captured; anything else
# is a note this script has no business re-dating
NOTE = re.compile(r'^(?P<date>\d{4}-\d{2}-\d{2}) (反向扫描候选：)')


def main():
    jobs_path = None
    if '--jobs' in sys.argv:
        jobs_path = sys.argv[sys.argv.index('--jobs') + 1]
    src, dst = (sys.argv[sys.argv.index(f) + 1] for f in ('--from', '--to'))
    apply = '--apply' in sys.argv
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else None

    doc = json.load(open(DB, encoding='utf-8'))
    rows = doc['rows'] if isinstance(doc, dict) and 'rows' in doc else doc
    idxs = sorted({int(j['idx']) for j in json.load(open(jobs_path, encoding='utf-8'))}) \
        if jobs_path else list(range(len(rows)))

    changed, skipped, already = [], [], []
    for i in idxs:
        note = rows[i].get('audit_notes') or ''
        m = NOTE.match(note)
        if not m:
            if note:
                skipped.append({'idx': i, 'note': note[:60]})
            continue
        if m.group('date') == dst:
            already.append(i)
            continue
        if m.group('date') != src:
            # a third date in the field means this note did not come from the scan
            # being repaired; re-dating it would invent a measurement date
            skipped.append({'idx': i, 'note': note[:60]})
            continue
        changed.append({'idx': i, 'cof_name': rows[i].get('cof_name'),
                        'doi': rows[i].get('paper_doi'),
                        'old': note[:12], 'new': dst + ' 反向扫描候选：'})
        if apply:
            rows[i]['audit_notes'] = NOTE.sub(lambda _m: dst + ' 反向扫描候选：', note, count=1)

    print(f'rows offered {len(idxs)}  notes to re-date {len(changed)}  '
          f'already correct {len(already)}  not the reverse-scan shape {len(skipped)}')
    for r in changed[:60]:
        print(f"  [{r['idx']}] {r['cof_name']} {r['doi']}: {r['old']} -> {r['new']}")
    for r in skipped[:12]:
        print(f"  left alone [{r['idx']}]: {r['note']!r}")
    if not apply:
        print('(report only - pass --apply to write)')
        return 0

    if not changed:
        print('verdict_repair_note_stamp: nothing to do, no write taken')
        return 0
    bak = DB + '.bak_' + time.strftime('%Y%m%d_%H%M%S')
    shutil.copy2(DB, bak)
    with open(DB, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print(f'BACKUP {bak}')
    print(f'WROTE {DB}')
    print(f'verdict_repair_note_stamp: {len(changed)} rows re-dated '
          f'{src} -> {dst}, only audit_notes')
    if out:
        json.dump({'from': src, 'to': dst, 'rows': changed, 'backup': bak},
                  open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    # no argparse here, so `--help` was parsed as "no flags" and the script did
    # its real work - re-scanning, re-cutting, re-writing a queue - instead of
    # answering the question. Print the docstring and stop.
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.rstrip())
        sys.exit(0)
    sys.exit(main())
