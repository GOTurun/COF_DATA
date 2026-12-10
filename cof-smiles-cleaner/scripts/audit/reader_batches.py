"""Split a gated job queue into batches for independent readers, DOI by DOI.

Gates 1-3 all ask a question about a *document*: is the quote verbatim, does the
document name its DOI. None of them asks whether the quote is about the row it is
attached to, so a queue is written only after an independent reader - here an agent
that has not seen this session's reasoning - has judged every quote PASS / HOLD /
FAIL for `audit_verdict_filter.py`. That judge needs one thing to be true: the rows
it is shown must be exactly the rows in the files it is given, and the DOIs it is
shown must have survived gate 2. Hand-assembling those lists is how two readers
spent a round on indices outside their batch on 2026-10-30, and how a queue got
judged that gate 2 had already blocked.

So the split is a tool. It drops the jobs whose DOI gate 2 could not identify
(reports them, does not hide them), groups what is left by DOI so one document is
read by one pair of eyes, and writes the batches plus a brief that carries the
exact idx lists to paste into the reader prompt.

Usage:
    python 工作_si_main/reader_batches.py --jobs 数据文件/_nodoi_jobs_20261031_r1.json \
        --gate2 数据文件/_nodoi_gate2_r1_20261031c.json \
        [--gate2 <another gate-2 report> ...] \
        --tag nodoi_r1_20261031 [--split 2] [--max-per-batch 20] \
        [--out-dir 数据文件]

`--gate2` is repeatable: a round whose identity check was retried because Crossref
throttled is several reports, and only their union describes what was measured.

Outputs: `_reader_batch_<k>_<tag>.json` per batch and `_reader_brief_<tag>.md`.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textindex as T        # noqa: E402
import cofnames as C         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
# gate 2's own ranking: a DOI only opens for a reader once it has an identity mark
OK = ('verified', 'strong')


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def quantity(v):
    """`{"value": 120, "unit": "°C"}` as the string a reader compares against."""
    if isinstance(v, dict):
        val = v.get('value')
        return '' if val in (None, '', 'NA') else f"{val}{v.get('unit') or ''}"
    return '' if v in (None, 'NA') else str(v)


def row_card(rows, idx):
    r = rows[idx]
    cond = r.get('synthesis_conditions') or {}
    lig = [l.get('name') for l in (r.get('ligands') or []) if isinstance(l, dict)]
    cat = cond.get('catalyst')
    return {
        'idx': idx,
        'cof_name': r.get('cof_name'),
        'paper_doi': r.get('paper_doi') or '',
        'paper_match': r.get('paper_match') or '',
        'monomers': lig,
        'temp': quantity(cond.get('temperature')),
        'time': quantity(cond.get('time')),
        'solvents': [s.get('name') for s in (cond.get('solvents') or [])
                     if isinstance(s, dict)],
        'catalyst': (cat.get('name') if isinstance(cat, dict) else cat) or '',
        'method': cond.get('method') or '',
    }


def gate2_verdicts(paths):
    """Merge the gate-2 reports of one round; a DOI verified anywhere is verified.

    Crossref throttles this IP while the shortlist's widening pass runs beside the
    audit, so a round's identity check is no longer one file: on 2026-10-31 the same
    15-job queue was measured by three reports (`_identity_acsleg_*`), the last of
    them a retry of the rows the earlier runs could only call
    `crossref-unavailable`. Reading one report therefore blocked rows another had
    already verified, so every report named is read and the strongest verdict wins.
    """
    merged = {}
    for p in paths:
        g = json.load(open(p, encoding='utf-8'))
        for d, e in (g.get('per_doi') or {}).items():
            v = e.get('verdict')
            if d not in merged or (merged[d] not in OK and v in OK):
                merged[d] = v
    return merged


def main():
    # the CLI takes a repeatable flag, not a list, so parse argv directly
    jobs_path = tag = None
    g2_paths = []
    for i, a in enumerate(sys.argv):
        if a == '--jobs':
            jobs_path = sys.argv[i + 1]
        elif a == '--gate2':
            g2_paths.append(sys.argv[i + 1])
        elif a == '--tag':
            tag = sys.argv[i + 1]
    if not jobs_path or not g2_paths:
        sys.exit('needs --jobs <queue.json> --gate2 <verify_job_doi_identity.json> '
                 '[--gate2 <another report>...] [--tag T]')
    tag = tag or os.path.splitext(os.path.basename(jobs_path))[0]
    maxn = int(arg('--max-per-batch', '20'))
    out_dir = arg('--out-dir', os.path.join(ROOT, '数据文件'))
    rq_path = arg('--reader-queue', '')
    T.build(force=True)
    rows = json.load(open(DB, encoding='utf-8'))
    jobs = json.load(open(jobs_path, encoding='utf-8'))
    verdicts = gate2_verdicts(g2_paths)

    allowed, blocked = [], []
    for j in jobs:
        doi = j.get('doi') or ''
        v = verdicts.get(doi)
        (allowed if v in OK else blocked).append((j, v or 'no-verdict'))

    # one DOI per chunk: a reader who has opened a document should judge every row
    # that cites it before moving on, and a blocked DOI must not sneak in beside a
    # verified sibling
    by_doi = {}
    for j, _v in allowed:
        by_doi.setdefault(j['doi'], []).append(j)
    ordered = [(doi, by_doi[doi])
               for doi in sorted(by_doi, key=lambda d: (-len(by_doi[d]), d))]

    batches, cur = [], []
    for _doi, group in ordered:
        if cur and len(cur) + len(group) > maxn:
            batches.append(cur)
            cur = []
        cur.extend(group)
    if cur:
        batches.append(cur)

    brief = [f'# Reader brief — {tag}', '',
             f'jobs {len(jobs)} | gate-2 allowed {len(allowed)} | '
             f'blocked {len(blocked)} | batches {len(batches)}', '']
    for k, b in enumerate(batches):
        payload = []
        for j in b:
            card = row_card(rows, int(j['idx']))
            card.update({'doi': j.get('doi'), 'src': j.get('src', 'body'),
                         'section': j.get('section', ''), 'quote': j['quote'],
                         'cache': os.path.basename(
                             (T.texts(C.doi_stem(j['doi']),
                                      T.SI if j.get('src') == 'si' else T.MAIN)
                              or ['-'])[0])})
            payload.append(card)
        out = os.path.join(out_dir, f'_reader_batch_{k}_{tag}.json')
        json.dump(payload, open(out, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        idx_list = sorted(p['idx'] for p in payload)
        doi_list = sorted({p['doi'] for p in payload})
        print(f'batch {k}: {len(payload)} rows | idx {idx_list}')
        print(f'  DOIs: {", ".join(doi_list)}')
        print(f'  wrote {out}')
        brief += [f'## Batch {k} — {len(payload)} rows', '',
                  'idx: ' + ', '.join(str(i) for i in idx_list), '',
                  'DOI: ' + ', '.join(doi_list), '']
        brief += ['| idx | COF | DOI | src | cache | stored temp/time | quote start |',
                  '|---|---|---|---|---|---|---|']
        for p in payload:
            brief.append(
                '| {} | {} | {} | {} | {} | {} / {} | {} |'.format(
                    p['idx'], p['cof_name'], p['doi'], p['src'], p['cache'],
                    p['temp'], p['time'], p['quote'][:70].replace('|', '/')))
        brief.append('')

    if rq_path:
        # the file a writer may be pointed at: exactly the jobs the readers were
        # handed, so a queue cannot grow a row between the reading and the writing
        json.dump([j for j, _v in allowed], open(rq_path, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('reader queue %s (%d jobs)' % (rq_path, len(allowed)))
    blocked_path = arg('--blocked-out', '')
    if blocked_path:
        # the same round's other half, as a queue: `no_identity_mark` here usually
        # means Crossref was throttled, not that the document is nameless, and the
        # retry has to be the *identical* job list or the two halves cannot be
        # added up afterwards
        json.dump([j for j, _v in blocked], open(blocked_path, 'w',
                                                 encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('blocked queue %s (%d jobs, re-run gate 2 on these)'
              % (blocked_path, len(blocked)))

    if blocked:
        print(f'\nblocked by gate 2 ({len(blocked)} jobs), not sent to readers:')
        for j, v in sorted(blocked, key=lambda x: (x[1], x[0]['doi'])):
            print(f"  [{j['idx']}] {j['doi']}  {v}")
        brief += ['## Blocked by gate 2', '',
                  '| idx | DOI | gate-2 verdict |', '|---|---|---|']
        brief += [f'| {j["idx"]} | {j["doi"]} | {v} |'
                  for j, v in sorted(blocked, key=lambda x: (x[1], x[0]['doi']))]
        brief.append('')

    bpath = os.path.join(out_dir, f'_reader_brief_{tag}.md')
    open(bpath, 'w', encoding='utf-8').write('\n'.join(brief) + '\n')
    print('wrote', bpath)
    print('verdict_reader_batches: ok' if batches else 'verdict_reader_batches: empty')


if __name__ == '__main__':
    # no argparse here, so `--help` was parsed as "no flags" and the script did
    # its real work - re-scanning, re-cutting, re-writing a queue - instead of
    # answering the question. Print the docstring and stop.
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.rstrip())
        sys.exit(0)
    main()
