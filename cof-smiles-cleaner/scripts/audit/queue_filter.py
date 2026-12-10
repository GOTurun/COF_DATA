# -*- coding: utf-8 -*-
"""Take a slice of a write queue, and say which slice on the way out.

A round rarely re-runs as a whole. Five DOIs came back from gate 2 as
`crossref-unavailable(HTTP Error 429)` rather than "no identity mark", and the fix is
to re-ask those five alone - not to re-gate 35 DOIs against a Crossref quota another
process is already spending. That needs the jobs for those five DOIs in a file, and
until now the only way to get it was a heredoc, which is how a queue once got judged
with rows from the wrong batch.

Selection is by idx, by DOI, or by what a gate-2 report still owes you
(`--needs-recheck`): a job is owed a recheck when its DOI has no `verified` verdict in
that report and the failure was the *lookup*, not the document - "could not ask" is
re-askable, "asked and nothing was printed" is not.

Usage:
    python 工作_si_main/queue_filter.py --jobs 数据文件/_nodoi_jobs_20261031_r1.json \
        --needs-recheck 数据文件/_nodoi_gate2_r1_20261031d.json --out 数据文件/_recheck.json
    python 工作_si_main/queue_filter.py --jobs Q.json --idx 11,12 --out S.json
"""
import argparse
import json
import sys


def load_jobs(path):
    j = json.load(open(path, encoding='utf-8'))
    return j.get('jobs', []) if isinstance(j, dict) else j


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--idx', default='', help='comma list of row indices to keep')
    ap.add_argument('--doi', default='', help='comma list of DOIs to keep')
    ap.add_argument('--needs-recheck', default='', metavar='GATE2_REPORT',
                    help='keep the jobs whose DOI gate 2 could not judge because the '
                         'external lookup failed; a document with no identity mark is '
                         'a finding, not something to ask twice')
    a = ap.parse_args()

    jobs = load_jobs(a.jobs)
    keep, why = None, []
    if a.idx:
        want = {int(x) for x in a.idx.split(',') if x.strip()}
        keep = [j for j in jobs if int(j['idx']) in want]
        why.append('idx=%d asked %d kept %d' % (len(want), len(want), len(keep)))
    if a.doi:
        want = {x.strip().lower() for x in a.doi.split(',') if x.strip()}
        keep = [j for j in jobs
                if (j.get('doi') or j.get('paper_doi') or '').lower() in want]
        why.append('doi=%d kept %d' % (len(want), len(keep)))
    if a.needs_recheck:
        rep = json.load(open(a.needs_recheck, encoding='utf-8'))
        per = rep.get('per_doi', {})
        owed = sorted(d for d, v in per.items()
                      if v.get('verdict') != 'verified'
                      and 'crossref-unavailable' in (v.get('context') or ''))
        keep = [j for j in jobs
                if (j.get('doi') or j.get('paper_doi') or '').lower() in owed]
        why.append('owed-by-gate2=%d kept %d [%s]'
                   % (len(owed), len(keep), ' '.join(owed)))
    if keep is None:
        sys.exit('nothing asked: pass --idx, --doi or --needs-recheck')

    json.dump(keep, open(a.out, 'w', encoding='utf-8'), indent=1,
              ensure_ascii=False)
    print('queue %s: %d jobs -> %s' % (a.jobs, len(jobs), a.out))
    for line in why:
        print('  %s' % line)
    for j in keep:
        print('    [%s] %s' % (j['idx'], j.get('doi') or j.get('paper_doi')))
    print('  verdict_queue_kept: %d of %d' % (len(keep), len(jobs)))


if __name__ == '__main__':
    main()
