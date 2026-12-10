"""Filter a job queue by an independent reader's verdicts, and re-check them.

Three gates ask whether a quote is true of a document. None of them asks whether
the quote is about the row it is attached to, so before a queue is written a
person - here an agent with no access to this reasoning - reads every quote
against its row and returns PASS / HOLD / FAIL. This tool turns that table into
the file `apply_body_audit.py` will consume.

It is not a transcription. A PASS is only kept when the quote is still verbatim
in the cache the index names for that DOI (the same replay `build_nodoi_jobs.py`
uses), and a row no reader judged is held rather than written: an unjudged row is
not a passing row. The three failures this exists to prevent are the ones that
were live on 2026-10-30 - a figure caption offered as a synthesis
(`2663 TAM-BFBIm-iCOF`), a row's *starting material* named as its product
(`1820 COF-TMPT`), and a procedure that belongs to another paper (`2256
HBCAn-COF`, "synthesized following the previous report").

Usage:
    python 工作_si_main/audit_verdict_filter.py --jobs <queue.json> \
        --verdicts a.json [--verdicts b.json] --out <filtered.json> \
        [--review <table.txt>] [--emit-dropped <dropped.json>]

Verdict file: a JSON list of {"idx", "verdict": PASS|HOLD|FAIL, "reason"}, or
{"rows": [...]}, optionally with a "reader" key naming who signed it.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import textindex as T                       # noqa: E402
import cofnames as C                        # noqa: E402
import cut_si_jobs as CUT                   # noqa: E402
import apply_body_audit as G1               # noqa: E402  (gate 1's own tests)
from audit_body_candidates import clean     # noqa: E402


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def load_verdicts(paths):
    """idx -> [(reader, verdict, reason)]. Later readers do not overwrite earlier
    ones: two readers disagreeing is a finding, and the disagreement has to reach
    the review table instead of being resolved by file order."""
    table = {}
    for p in paths:
        data = json.load(open(p, encoding='utf-8'))
        # a reader signs its file (`{"reader": "A", "verdicts": [...]}`), so the list
        # is not always the top-level shape; `rows` was the first spelling and a bare
        # list the second. Anything else is said out loud rather than iterated as
        # dictionary keys, which is how a signed file used to fail with
        # "string indices must be integers".
        rows = data
        if isinstance(data, dict):
            for key in ('verdicts', 'rows', 'results'):
                if isinstance(data.get(key), list):
                    rows = data[key]
                    break
            else:
                sys.exit('%s is a JSON object with no verdict list in it '
                         '(expected "verdicts", "rows" or "results"); keys here: %s'
                         % (p, sorted(data)))
        reader = (data.get('reader') if isinstance(data, dict) else None) \
            or os.path.basename(p)
        for r in rows:
            idx = int(r['idx'])
            table.setdefault(idx, []).append(
                (reader, str(r.get('verdict', '')).upper(), r.get('reason', '')))
    return table


def recheck(job, rows):
    """Is the quote this PASS rests on still in the cache? Returns (ok, detail)."""
    idx = int(job['idx'])
    row = rows[idx]
    name = (row.get('cof_name') or '').split(' (')[0].strip()
    stem = C.doi_stem(job['doi'])
    cands = T.texts(stem, T.SI if job.get('src') == 'si' else T.MAIN)
    if not cands:
        return False, 'cache disappeared', ''
    body = CUT.squash(clean(open(cands[0], encoding='utf-8', errors='ignore').read()))
    quote = CUT.squash(clean(job['quote']))
    cov = G1.coverage(quote, body)
    why = []
    if quote not in body:
        why.append('quote not verbatim')
    if name and name.lower() not in quote.lower():
        why.append('COF name absent from quote')
    if cov < 0.8:
        why.append(f'coverage {cov:.2f}')
    return (not why), '; '.join(why), os.path.basename(cands[0])


def main():
    jobs_path = arg('--jobs')
    out_path = arg('--out')
    vpaths = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--verdicts']
    if not jobs_path or not vpaths or not out_path:
        sys.exit(__doc__)
    jobs = json.load(open(jobs_path, encoding='utf-8'))
    db = json.load(open(os.path.join(
        os.path.dirname(HERE), '数据文件', 'cof_data_smiles_dois.json'), encoding='utf-8'))
    rows = db['rows'] if isinstance(db, dict) and 'rows' in db else db
    verdicts = load_verdicts(vpaths)

    passed, held, failed, unjudged = [], [], [], []
    deduped = []
    # one material can occupy several rows; `all_of` is every queue row that
    # claims it and `passing` the subset two readers both cleared
    all_of, passing = {}, {}
    dropped = {}

    def base_of(job):
        return ((rows[int(job['idx'])].get('cof_name') or '').split(' (')[0].strip().lower(),
                job['doi'])

    for job in jobs:
        idx = int(job['idx'])
        marks = verdicts.get(idx, [])
        b = base_of(job)
        all_of.setdefault(b, []).append(job)
        if not marks:
            unjudged.append((job, 'no reader looked at this row'))
            dropped.setdefault(b, []).append(f"{idx} unjudged")
            continue
        kinds = {v for _r, v, _x in marks}
        if 'FAIL' in kinds:
            failed.append((job, ' | '.join(f'{r}: {x}' for r, v, x in marks)))
            dropped.setdefault(b, []).append(f"{idx} failed")
            continue
        if 'HOLD' in kinds:
            held.append((job, ' | '.join(f'{r}: {x}' for r, v, x in marks)))
            dropped.setdefault(b, []).append(f"{idx} held")
            continue
        passing.setdefault(b, []).append(job)

    for base, group in sorted(passing.items()):
        if dropped.get(base):
            # Two rows of one material are one claim. `1466 TTT-DTDA COF` and
            # `2151 TTT-DTDA COF` are the same sentence in the same paper, and on
            # 2026-10-30 one reader held the first while the other passed the
            # second - which is the disagreement a person would be called in to
            # settle, so the group goes to the human list rather than being split
            # by row order.
            held.extend((j, f'readers disagree about this material; the sibling '
                            f'queue rows {dropped[base]} did not clear')
                        for j in group)
            continue
        for job in group:
            ok, detail, cache = recheck(job, rows)
            if not ok:
                # a reader can be right that the sentence is a synthesis and still be
                # handed a quote that no longer matches the file - both are writes that
                # must not happen, and the reason belongs in the table
                held.append((job, f'PASS re-check failed: {detail} (cache {cache})'))
            else:
                # A re-cut round writes the same row a second time, and gate 1
                # *appends* the note each job carries, so passing the note through
                # again would store the same sentence twice. Measure it against the
                # row, not against the round: a row that already carries this note
                # gets the key dropped, and the write only replaces the quote.
                note = job.get('note')
                if note and note in (rows[int(job['idx'])].get('audit_notes') or ''):
                    job = {k: v for k, v in job.items() if k != 'note'}
                    deduped.append(int(job['idx']))
                passed.append(job)
    passed.sort(key=lambda j: int(j['idx']))

    json.dump(passed, open(out_path, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    # The dropped half of a filter is a measurement too. On 2026-10-31 the FAILED
    # rows lived only in this run's stdout and in a markdown review the operator
    # may not pass, so "which 10 jobs did the readers reject, and on what grounds"
    # had no file to answer it - and a reader-FAIL is not a queue that gate 2 can
    # re-run: it is a human decision, and it has to be reachable as one.
    drop_path = arg('--emit-dropped')
    if drop_path:
        dropped_rows = ([{'job': j, 'why': w, 'status': 'reader-fail'}
                         for j, w in failed] +
                        [{'job': j, 'why': w, 'status': 'reader-hold'}
                         for j, w in held] +
                        [{'job': j, 'why': w, 'status': 'unjudged'}
                         for j, w in unjudged])
        json.dump(dropped_rows, open(drop_path, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)

    lines = [f'# audit filter of {os.path.basename(jobs_path)}'
             f' -> {os.path.basename(out_path)}', '',
             f'readers: ' + ', '.join(os.path.basename(p) for p in vpaths), '']
    lines.append(f'## PASSED ({len(passed)}) - the reader\'s reason travels with the row, '
                 'because a caveat in it is a separate fix list, not a reason to drop the write')
    for job in passed:
        marks = verdicts.get(int(job['idx']), [])
        lines.append(f"- {job['idx']} {job.get('doi')}: "
                     + ' | '.join(f'{r}: {x}' for r, _v, x in marks))
    lines.append('')
    for label, group in (('FAILED', failed), ('HELD', held), ('UNJUDGED', unjudged)):
        lines.append(f'## {label} ({len(group)})')
        for job, why in group:
            lines.append(f"- {job['idx']} {job.get('doi')}: {why}")
        lines.append('')
    review = arg('--review')
    if review:
        open(review, 'w', encoding='utf-8').write('\n'.join(lines))

    if drop_path:
        print(f'dropped queue -> {drop_path} '
              f'({len(failed)} fail + {len(held)} hold + {len(unjudged)} unjudged)')

    judged = len(passed) + len(held) + len(failed) + len(unjudged)
    if judged != len(jobs):
        # a queue row whose idx repeats, or a verdict for a row not in the queue:
        # either way the count a person read is not the count that was filtered
        extra = set(verdicts) - {int(j['idx']) for j in jobs}
        print(f'NOTE verdicts for {sorted(extra)} match no queue row')
    print(f'queue {len(jobs)}  judged {judged}  '
          f'passed {len(passed)}  held {len(held)}  failed {len(failed)}  '
          f'unjudged {len(unjudged)}')
    print(f'verdict_audit_filter: {len(passed)} of {len(jobs)} may be written')
    print(f'written -> {out_path}')


if __name__ == '__main__':
    # no argparse here, so `--help` was parsed as "no flags" and the script did
    # its real work - re-scanning, re-cutting, re-writing a queue - instead of
    # answering the question. Print the docstring and stop.
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.rstrip())
        sys.exit(0)
    main()
