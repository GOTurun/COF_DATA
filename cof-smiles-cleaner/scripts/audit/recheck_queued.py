# -*- coding: utf-8 -*-
"""Re-cut queued rows and dry-run gates 1–2; explicit boundaries still require independent readers."""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, HERE)

JOB_GLOBS = ('_nodoi_jobs_*final*.json', '_nodoi_jobs_*_r*.json',
             '_nodoi_web_*jobs*.json', '_noquote_jobs*.json', '_reader_queue*.json')
SKIP = ('cutrejected', 'dropped', 'held')


def jobs_of(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get('jobs') or data.get('rows') or []
    return [j for j in data if isinstance(j, dict) and j.get('idx') is not None]


def find_jobs(want):
    found = {i: [] for i in want}
    paths = {p for pat in JOB_GLOBS for p in glob.glob(os.path.join(DATA, pat))}
    for path in sorted(paths, reverse=True):
        if any(s in os.path.basename(path) for s in SKIP):
            continue
        try:
            jobs = jobs_of(path)
        except (ValueError, OSError):
            continue
        for job in jobs:
            if job['idx'] in found and job.get('doi'):
                found[job['idx']].append((os.path.basename(path), job))
    return found


def run(tool, out, env_extra, log):
    if os.path.exists(log) or (out and os.path.exists(out)):
        raise FileExistsError('use a fresh tag; subprocess outputs must not already exist')
    env = dict(os.environ, PYTHONIOENCODING='utf-8', **env_extra)
    cmd = [sys.executable, os.path.join(HERE, tool)]
    if out:
        cmd += ['--out', out]
    process = subprocess.run(cmd, env=env, cwd=ROOT, capture_output=True, text=True,
                             encoding='utf-8', errors='replace')
    text = (process.stdout or '') + (process.stderr or '')
    with open(log, 'x', encoding='utf-8') as f:
        f.write('$ ' + ' '.join(cmd) + '\n' +
                '\n'.join('%s=%s' % kv for kv in env_extra.items()) + '\n\n' + text)
    return process.returncode, text


def gate1_lines(text):
    accepted, rejected, where = [], {}, None
    for line in text.splitlines():
        if line.startswith('===== UPDATES'):
            where = 'a'
        elif line.startswith('===== REJECTED'):
            where = 'r'
        elif line.startswith('=====') or line.startswith('totals:'):
            where = None
        match = re.match(r'\s+\[(\d+)\]\s*(.*)', line)
        if match and where:
            if where == 'a':
                accepted.append(int(match.group(1)))
            else:
                rejected[int(match.group(1))] = match.group(2)
    return accepted, rejected


def gate1_status(idx, accepted, rejected, by_idx):
    if idx in accepted:
        return 'accepted'
    return rejected.get(idx, 'not-reported' if idx in by_idx else 'not-cut')


def exact_cuts(specs, rows):
    import apply_body_audit as G
    cuts, seen = [], set()
    for spec in specs:
        idx = spec['idx']
        if not isinstance(idx, int) or idx in seen or not 0 <= idx < len(rows):
            raise ValueError('duplicate or invalid row index: %s' % idx)
        seen.add(idx)
        if rows[idx].get('paper_doi'):
            raise ValueError('row %s already has a DOI; no re-attribution allowed' % idx)
        if spec.get('error') or spec.get('src') not in ('body', 'si'):
            raise ValueError('invalid boundary specification for row %s' % idx)
        text, cache = G.load_body_file(spec['doi'], spec['src'])
        start, end = G.match_norm(spec['start']), G.match_norm(spec['end'])
        if not start or not end or text.count(start) != 1:
            raise ValueError('row %s: start is not unique in the default cache' % idx)
        a = text.index(start)
        if text[a:].count(end) != 1:
            raise ValueError('row %s: end is not unique after start' % idx)
        b = text.index(end, a) + len(end)
        if b < a + len(start):
            raise ValueError('row %s: end precedes the end of start' % idx)
        quote = text[a:b]
        name = rows[idx]['cof_name'].split(' (')[0].strip()
        if len(quote) < 80 or not name or name.casefold() not in quote.casefold():
            raise ValueError('row %s: quote fails the length or literal-name gate' % idx)
        cuts.append({'idx': idx, 'doi': spec['doi'], 'src': spec['src'],
                     'quote': quote, 'section': spec['section'], 'text_file': cache,
                     'selection': 'explicit-boundaries', 'offsets': [a, b]})
    return cuts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--boundaries', help='continuous spans in the default cache; still need readers')
    ap.add_argument('--bucket', default='queued-pending-write')
    ap.add_argument('--rows', default='')
    ap.add_argument('--tag', required=True)
    ap.add_argument('--offline', action='store_true', help='allow cached Crossref only, no network')
    args = ap.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.tag):
        ap.error('--tag must contain only letters, digits, underscores or hyphens')
    if glob.glob(os.path.join(DATA, '_recheck_*%s*' % args.tag)):
        ap.error('tag already has outputs; use a fresh tag')
    with open(os.path.join(DATA, 'cof_data_smiles_dois.json'), encoding='utf-8') as f:
        rows = json.load(f)
    with open(args.ledger, encoding='utf-8') as f:
        ledger = json.load(f)
    entries = (ledger.get('buckets') or {}).get(args.bucket) or []
    bucket = {e['idx'] if isinstance(e, dict) else int(e) for e in entries}
    specs = None
    if args.boundaries:
        with open(args.boundaries, encoding='utf-8') as f:
            specs = json.load(f)
        if len({s['idx'] for s in specs}) != len(specs):
            ap.error('duplicate row in boundary specifications')
    want = ({int(x) for x in re.split(r'[,\s]+', args.rows) if x.strip()}
            if args.rows else {s['idx'] for s in specs} if specs is not None else bucket)
    if not want <= bucket or any(not isinstance(i, int) or not 0 <= i < len(rows) for i in want):
        ap.error('requested rows must be valid indices in the selected ledger bucket')
    if specs is not None and want != {s['idx'] for s in specs}:
        ap.error('boundary specifications must cover exactly the requested rows')
    skipped = sorted(i for i in want if rows[i].get('paper_doi'))
    want = sorted(want - set(skipped))
    print('already carrying a DOI, skipped:', skipped)
    if not want:
        print('verdict_recheck: no-open-rows')
        return 2
    found = find_jobs(want)
    origin, groups, cuts, cut_rejects = {}, {}, [], {}
    if specs is not None:
        for spec in specs:
            idx = spec['idx']
            if idx in skipped:
                continue
            origin[idx] = dict(spec, file=os.path.basename(args.boundaries))
            try:
                cuts.extend(exact_cuts([spec], rows))
            except (KeyError, ValueError) as exc:
                cut_rejects[idx] = str(exc)
    else:
        for idx in want:
            origin[idx] = {}
            if found[idx]:
                path, job = found[idx][0]
                origin[idx] = dict(job, file=path, quote_len=len(job.get('quote') or ''))
                groups.setdefault((job['doi'], job.get('src', 'body')), []).append(idx)
        for (doi, src), idxs in sorted(groups.items()):
            stem = re.sub(r'[^A-Za-z0-9_-]', '_', doi)
            base = os.path.join(DATA, '_recheck_cut_%s_%s_%s' % (args.tag, stem, src))
            rc, text = run('cut_si_jobs.py', base + '.json',
                           {'DOI': doi, 'SRC': src, 'ROWS': ','.join(map(str, idxs))}, base + '.txt')
            got = jobs_of(base + '.json') if rc == 0 and os.path.exists(base + '.json') else []
            if any(j['idx'] not in idxs or j['doi'] != doi for j in got):
                raise ValueError('cutter returned a row or DOI outside its assigned group')
            cuts.extend(got)
            for match in re.finditer(r'\[(\d+)\]\s*(.*?): REJECT - (.*)', text):
                cut_rejects[int(match.group(1))] = match.group(3)
            for idx in idxs:
                if rc:
                    cut_rejects[idx] = 'cutter failed, exit %d' % rc
            print('cut %s %s: %d jobs, exit %d' % (doi, src, len(got), rc))
    if len({j['idx'] for j in cuts}) != len(cuts):
        raise ValueError('duplicate cut row')
    jobs_path = os.path.join(DATA, '_recheck_jobs_%s.json' % args.tag)
    with open(jobs_path, 'x', encoding='utf-8') as f:
        json.dump(cuts, f, ensure_ascii=False, indent=1)
    g2_path = os.path.join(DATA, '_recheck_gate2_%s.json' % args.tag)
    verdict2, acc, rej = {}, [], {}
    rc1 = rc2 = None
    if cuts:
        env = {'AUDIT_JOBS': jobs_path}
        if args.offline:
            env['OFFLINE'] = '1'
        rc2, _ = run('verify_job_doi_identity.py', g2_path, env,
                     os.path.join(DATA, '_recheck_gate2_%s.txt' % args.tag))
        if rc2 in (0, 1) and os.path.exists(g2_path):
            with open(g2_path, encoding='utf-8') as f:
                g2 = json.load(f)
            per_doi = g2.get('per_doi') or g2.get('dois') or g2
            verdict2 = {doi: e['verdict'] for doi, e in per_doi.items()
                        if isinstance(e, dict) and 'verdict' in e}
        rc1, text = run('apply_body_audit.py', None, {'AUDIT_JOBS': jobs_path},
                        os.path.join(DATA, '_recheck_gate1_%s.txt' % args.tag))
        parsed_acc, rej = gate1_lines(text)
        if rc1 == 0:
            acc = parsed_acc
    by_idx = {j['idx']: j for j in cuts}
    table = []
    for idx in want:
        job, old = by_idx.get(idx), origin[idx]
        doi = (job or old).get('doi')
        v2 = verdict2.get(doi, 'no-verdict')
        table.append({'idx': idx, 'cof_name': rows[idx].get('cof_name'),
                      'bucket': args.bucket, 'job_file': old.get('file'), 'doi': doi,
                      'src': (job or old).get('src'), 'old_quote_len': old.get('quote_len'),
                      'new_quote_len': len(job['quote']) if job else 0,
                      'cut': 'job' if job else cut_rejects.get(idx, 'no-job-file'),
                      'gate2': v2, 'gate1': gate1_status(idx, acc, rej, by_idx),
                      'machine_gates_passed': bool(job) and v2 in ('verified', 'strong') and idx in acc})
    count = sum(t['machine_gates_passed'] for t in table)
    md = ['# Queue re-check — %s' % args.tag, '',
          'Machine checks only. Every new quote still needs independent readers and user-authorized gate 3.', '',
          '| Row | Material | Cut | Gate 2 | Gate 1 | Reader candidate |',
          '|---|---|---|---|---|---|']
    for t in table:
        md.append('| %s | %s | %s | %s | %s | %s |' %
                  (t['idx'], t['cof_name'], t['cut'], t['gate2'], t['gate1'], t['machine_gates_passed']))
    md += ['', 'Open rows: %d; already filled: %d; cuts: %d; machine checks passed: %d.' %
           (len(want), len(skipped), len(cuts), count), 'Database writes: 0.',
           'verdict_recheck: ' + ('reader-candidates' if count else 'no')]
    report = {'tag': args.tag, 'ledger': os.path.basename(args.ledger), 'bucket': args.bucket,
              'boundaries': args.boundaries, 'rows': table, 'skipped_existing_doi': skipped,
              'cut_rejects': cut_rejects, 'gate2': verdict2, 'gate1_accepted': acc,
              'gate1_rejected': rej, 'gate1_exit': rc1, 'gate2_exit': rc2,
              'jobs_file': os.path.basename(jobs_path),
              'gate2_file': os.path.basename(g2_path) if cuts else None,
              'n_machine_gates_passed': count, 'database_writes': 0}
    with open(os.path.join(DATA, '_recheck_%s.json' % args.tag), 'x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    with open(os.path.join(DATA, '_recheck_%s.md' % args.tag), 'x', encoding='utf-8') as f:
        f.write('\n'.join(md) + '\n')
    print('\n'.join(md))
    return 0 if count else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
