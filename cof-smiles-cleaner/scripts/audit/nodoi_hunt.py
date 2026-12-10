# -*- coding: utf-8 -*-
"""One command for the whole "this row has no provenance at all" line.

The rows that carry no DOI, no title and only a name cannot be re-checked - there
is nothing to check against - so they have to be SEARCHED. This driver runs the
search in the order that keeps the discipline intact:

  1  scan_nodoi_corpus.py      who in our 1100-odd cached papers MAKES this material
  2  build_nodoi_jobs.py       keep only leads that already pass gate 1's own tests
  3  gate 1 dry                apply_body_audit.py without --apply
  4  gate 2                    verify_job_doi_identity.py over the queued DOIs
  5  re-pack with gate 2       so a DOI with no identity mark cannot be queued
  6  gate 1 dry again          the queue a person is asked to approve
  6a condition_mismatch.py     does the candidate document PRINT this row's numbers?
     (read-only signal for the reader; 105/638 cleared three gates and stored another
     paper's recipe, so the values are checked as well as the sentence)
  6b --audit <verdicts.json>  an INDEPENDENT reader's table over that queue, filtered
     by audit_verdict_filter.py: a quote that is verbatim and identity-verified is
     still not known to be about this row. --write refuses to run without it.
  7  --write                   gate 1 --apply on the audited queue, then gate 3
     (rowdiff_backup.py)
  8  build_nodoi_mention_queue.py  the rows that are only MENTIONED: the papers that
     mention them, the reference entries those mentions point at, and the DOIs
     Crossref resolves from them - a fetch list, never a write
  9  --fetch                   hand the open-prefix DOIs to the three open fetchers
     (Elsevier CDN / Europe PMC / Nature-Springer ESM). Nothing here touches a
     shadow library: paywalled prefixes come back as a browser queue for a person.
 10  --fetch  intake rename    normalize_names.py --dirs 工作_si_main/pdf --as SI --apply
 11  --fetch  extract         extract_new.py --write, so a landed document has a
     text cache the scan can read
 12  --fetch  re-scan + diff  scan_nodoi_corpus.py again and scan_diff.py against
     the step-1 report: what did the download buy? "Nothing" must be measured.

 6s  --shortlist  broad then narrow. `nodoi_shortlist.py` hangs EVERY plausible
     paper on a row (sibling row / made in our corpus / citation trail / monomer
     pair / Crossref / OpenAlex / Europe PMC, the last three only with --network)
     and ranks them; ranks are then read one at a time by `noquote_evidence.py` +
     `noquote_jobs.py`, put through gates 1-2, and split into batches for the
     independent readers by `reader_batches.py`. From that point the hunt works on
     the merged shortlist queue, so 6a/6b/7/13 judge and write the same rows the
     readers saw. The download list is what survives the reading, not a guess made
     before it.

Steps 1-6 and 8 are read-only by construction. Step 7 needs --write AND --audit (an
independent reader's verdict file), and is the only step that can touch
数据文件/cof_data_smiles_dois.json; it makes its own timestamped backup first.
Step 9 downloads; steps 10-12 turn a download into a measurement - they still do not
write the database.

After any run, the two read-back tools are what a report should cite instead of a
throwaway snippet:  spotcheck_rows.py --rows ... (is this row's quote still
verbatim in the cache its own text_file names?) and, for a fresh batch,
index_ls.py --doi ... (does the index see a document, a cache, both, or a 0-byte
cache that should be deleted).

Usage:
  python 工作_si_main/nodoi_hunt.py --date 20261029 [--crossref] [--fetch]
                                   [--audit 数据文件/_nodoi_audit_X.json]... [--write]
                                   [--tag nodoi]
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, '工作_si_main')
DATA = os.path.join(ROOT, '数据文件')
OPEN_PREFIX = {'10.1016': 'fetch_elsevier.py', '10.1038': 'fetch_springer_nature.py',
               '10.1007': 'fetch_springer_nature.py'}
EPMC = 'fetch_epmc_si.py'


def run(argv, env=None, log=None, label='', ok_codes=(0,)):
    e = dict(os.environ)
    e['PYTHONIOENCODING'] = 'utf-8'
    e.update(env or {})
    print('\n$ ' + ' '.join(argv))
    r = subprocess.run(argv, cwd=ROOT, env=e, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = (r.stdout or '') + (r.stderr or '')
    if log:
        open(log, 'w', encoding='utf-8').write('$ ' + ' '.join(argv) + '\n' + out)
    tail = [l for l in out.splitlines() if l.strip()][-6:]
    print('\n'.join(tail))
    if r.returncode not in ok_codes:
        print(f'!! step failed ({r.returncode}): {label}')
    return r.returncode in ok_codes, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default='20261029')
    ap.add_argument('--tag', default='nodoi')
    ap.add_argument('--crossref', action='store_true',
                    help='resolve mention-only citation entries through Crossref')
    ap.add_argument('--fetch', action='store_true',
                    help='download the open-prefix DOIs on the fetch list')
    ap.add_argument('--write', action='store_true',
                    help='apply gate 1 (the ONLY step that writes the database); '
                         'refused unless --audit gave an independent reader\'s table')
    ap.add_argument('--audit', action='append', default=[],
                    help='an independent reader\'s verdict file (PASS/HOLD/FAIL per '
                         'idx); repeatable, one per reader. The queue is filtered '
                         'through audit_verdict_filter.py before any write.')
    ap.add_argument('--shortlist', action='store_true',
                    help='run the broad-then-narrow candidate line (step 6s) after '
                         'the corpus-scan leads have been packed')
    ap.add_argument('--network', action='store_true',
                    help='let the shortlist ask Crossref / OpenAlex / Europe PMC too '
                         '(slow, cached; needs a quiet Crossref, so not while gate 2 runs)')
    args = ap.parse_args()
    d, tag = args.date, args.tag
    paths = {k: os.path.join(DATA, f'_{tag}_{k}_{d}.json') for k in
             ('scan', 'jobs', 'gate2', 'mention')}
    table = os.path.join(DATA, f'_{tag}_review_{d}.md')
    mtable = os.path.join(DATA, f'_{tag}_mention_review_{d}.md')
    fetch = os.path.join(DATA, f'_{tag}_fetch_list_{d}.txt')
    sl_dl = os.path.join(DATA, f'_{tag}_download_{d}.txt')
    py = sys.executable or 'python'
    steps = []

    steps.append(run([py, os.path.join(WORK, 'scan_nodoi_corpus.py'),
                      '--out', paths['scan']], log=paths['scan'] + '.log',
                     label='1 scan'))
    steps.append(run([py, os.path.join(WORK, 'build_nodoi_jobs.py'),
                      '--scan', paths['scan'], '--jobs', paths['jobs'],
                      '--table', table], log=paths['jobs'] + '.log', label='2 pack'))
    env = {'AUDIT_JOBS': paths['jobs'], 'AUDIT_ROUND': f'{tag}_{d}'}
    steps.append(run([py, os.path.join(WORK, 'apply_body_audit.py')],
                     env=env, log=os.path.join(DATA, f'_{tag}_gate1_dry_{d}.log'),
                     label='3 gate 1 dry'))
    # gate 2 exits 1 when a queued DOI has no identity mark: that is the gate
    # doing its job (the re-pack below reads the verdicts and refuses those rows),
    # not a crash, so 1 is an expected code here
    steps.append(run([py, os.path.join(WORK, 'verify_job_doi_identity.py'),
                      '--out', paths['gate2']], env=env,
                     ok_codes=(0, 1), label='4 gate 2'))
    steps.append(run([py, os.path.join(WORK, 'build_nodoi_jobs.py'),
                      '--scan', paths['scan'], '--gate2', paths['gate2'],
                      '--jobs', paths['jobs'], '--table', table],
                     log=paths['jobs'] + '.log', label='5 re-pack'))
    steps.append(run([py, os.path.join(WORK, 'apply_body_audit.py')],
                     env=env, label='6 gate 1 dry (final)'))

    # Step 6s. Broad first, narrow second. A row with no provenance rarely has one
    # plausible paper behind it: the sibling that shares its exact name, a document
    # our own corpus makes it in, a citation trail, the same monomer pair, and the
    # three external indexes can each name a different one. `nodoi_shortlist.py`
    # hangs every candidate on the row and ranks them; the fine pass then reads
    # rank 1 for every row the corpus can already open, rank 2 for the rows rank 1
    # could not sell, and so on - so the download list is what is LEFT after the
    # reading, not a guess made before it. Queue from every rank is merged, put
    # through gate 2 per rank, and split into batches for the readers; from here on
    # the rest of the hunt works on that merged queue instead of the scan leads.
    if args.shortlist:
        sl = os.path.join(DATA, f'_{tag}_shortlist_{d}.json')
        pairs = os.path.join(DATA, f'_{tag}_pairs_{d}')
        cmd = [py, os.path.join(WORK, 'nodoi_shortlist.py'), '--out', sl,
               '--scan', paths['scan'], '--pairs-prefix', pairs,
               '--download', sl_dl,
               '--table', os.path.join(DATA, f'_{tag}_shortlist_{d}.md')]
        if args.network:
            cmd.append('--network')
        # a bibliographic-search leg, if one has been run for this date: the leads
        # are a tier, so they widen the shortlist instead of replacing it
        web = os.path.join(DATA, f'_nodoi_web_leads_{d}.json')
        if os.path.exists(web):
            cmd += ['--web', web]
        steps.append(run(cmd, log=sl + '.log', label='6s1 shortlist'))
        merged, rank, queues = [], 0, []
        while os.path.exists('%s_r%d.json' % (pairs, rank + 1)):
            rank += 1
            suf = '_r%d' % rank
            pr, cands = '%s_r%d.json' % (pairs, rank), \
                os.path.join(DATA, f'_{tag}_cands_{d}{suf}.json')
            rjobs = os.path.join(DATA, f'_{tag}_jobs_{d}{suf}.json')
            rg2 = os.path.join(DATA, f'_{tag}_gate2_{d}{suf}.json')
            rq = os.path.join(DATA, f'_{tag}_readqueue_{d}{suf}.json')
            steps.append(run([py, os.path.join(WORK, 'noquote_evidence.py'),
                              '--rows', pr, '--out', cands], log=cands + '.log',
                             label='6s2 rank %d score' % rank))
            steps.append(run([py, os.path.join(WORK, 'noquote_jobs.py'),
                              '--cands', cands, '--cut-check', '--out', rjobs,
                              '--held', os.path.join(
                                  DATA, f'_{tag}_held_{d}{suf}.json')],
                             log=rjobs + '.log', label='6s3 rank %d pack' % rank))
            packed = json.load(open(rjobs, encoding='utf-8')) if \
                os.path.exists(rjobs) else []
            if not packed:
                print('  rank %d packaged nothing - nothing to gate' % rank)
                continue
            steps.append(run([py, os.path.join(WORK, 'apply_body_audit.py')],
                             env={'AUDIT_JOBS': rjobs, 'AUDIT_ROUND': f'{tag}{suf}_{d}'},
                             label='6s4 rank %d gate 1 dry' % rank))
            steps.append(run([py, os.path.join(WORK, 'verify_job_doi_identity.py'),
                              '--out', rg2], env={'AUDIT_JOBS': rjobs},
                             ok_codes=(0, 1), label='6s5 rank %d gate 2' % rank))
            steps.append(run([py, os.path.join(WORK, 'reader_batches.py'),
                              '--jobs', rjobs, '--gate2', rg2,
                              '--tag', f'{tag}{suf}_{d}', '--reader-queue', rq],
                             log=os.path.join(DATA, f'_{tag}_batches_{d}{suf}.log'),
                             label='6s6 rank %d reader batches' % rank))
            if os.path.exists(rq):
                queues.append(rq)
                merged.extend(json.load(open(rq, encoding='utf-8')))
        if merged:
            slq = os.path.join(DATA, f'_{tag}_jobs_{d}_shortlist.json')
            json.dump(merged, open(slq, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            print('merged shortlist queue: %d jobs from ranks %s -> %s'
                  % (len(merged), len(queues), slq))
            print('readers: judge the batches listed in %s _reader_brief_%s_r*_*.md'
                  % (DATA, tag))
            paths['jobs'], env = slq, {'AUDIT_JOBS': slq,
                                       'AUDIT_ROUND': f'{tag}_sl_{d}'}
        else:
            print('!! shortlist produced no queue; the scan leads stay the queue')

    # Step 6a. The fourth question, and the one no gate asked before 2026-10-30:
    # the three above prove the quote is in the document and is the article it
    # claims, but nothing checked whether that document PRINTS the values the row
    # stores. Rows 105/638 passed all three for one reader while their recipe,
    # catalyst concentration and cell constants belong to another paper's SI.
    # `condition_mismatch.py` measures it, and it is a signal for the reader, not
    # a verdict for the writer - so this step prints and never blocks a write.
    steps.append(run([py, os.path.join(WORK, 'condition_mismatch.py'),
                      '--jobs', paths['jobs'],
                      '--out', os.path.join(DATA, f'_{tag}_condition_{d}.json')],
                     ok_codes=(0, 1), label='6a condition values'))

    # Step 6b. Three gates ask whether a quote is in a document and whether that
    # document is the article it claims to be. None of them reads the sentence for
    # whether it is about THIS row - that is what cost row 2663 (`Nyquist plots were
    # obtained ... for the TAM-BFBIm-iCOF membrane`) and row 1820 (the quote names
    # COF-TMPT as the starting material of the step it describes) on 2026-10-30. So
    # a write now needs a reader's verdict file, and the queue a person approves is
    # the filtered one, not the packed one.
    if args.audit:
        audited = os.path.join(DATA, f'_{tag}_jobs_{d}_audited.json')
        steps.append(run([py, os.path.join(WORK, 'audit_verdict_filter.py'),
                          '--jobs', paths['jobs'],
                          *sum([['--verdicts', v] for v in args.audit], []),
                          '--out', audited,
                          '--review', os.path.join(DATA, f'_{tag}_audit_review_{d}.txt')],
                         log=os.path.join(DATA, f'_{tag}_audit_filter_{d}.log'),
                         label='6b independent audit filter'))
        env = {'AUDIT_JOBS': audited, 'AUDIT_ROUND': f'{tag}_{d}'}
    if args.write and not args.audit:
        print('!! --write refused: no --audit verdict file. Three gates prove the '
              'quote is true of a document; only a second reader proves it is about '
              'this row.')
    elif args.write:
        ok, out = run([py, os.path.join(WORK, 'apply_body_audit.py'), '--apply'],
                      env=env, log=os.path.join(DATA, f'_{tag}_gate1_applied_{d}.log'),
                      label='7 WRITE')
        bak = [l.split(' ', 1)[1].strip() for l in out.splitlines()
               if l.startswith('BACKUP')]
        if bak:
            steps.append(run([py, os.path.join(WORK, 'rowdiff_backup.py'),
                              '--bak', bak[0],
                              '--out', os.path.join(DATA, f'_{tag}_rowdiff_{d}.txt')],
                             label='7b gate 3 row-index diff'))
        elif ok:
            print('!! --apply said it wrote but printed no BACKUP line')

    cmd = [py, os.path.join(WORK, 'build_nodoi_mention_queue.py'), '--scan',
           paths['scan'], '--queue', paths['mention'], '--table', mtable,
           '--dois', fetch]
    if args.crossref:
        cmd.append('--crossref')
    steps.append(run(cmd, log=paths['mention'] + '.log', label='8 mention trail'))

    if args.fetch:
        q = json.load(open(paths['mention'], encoding='utf-8'))
        todo = [f for f in q['fetch_list'] if not f['holding']]
        if os.path.exists(sl_dl):
            # the shortlist's residue: candidate papers no rank could read because
            # the corpus holds no text for them. Listing them is a finding; this is
            # the stage that turns the finding into a fetch, and only for the open
            # prefixes - the rest go to the browser queue a person clicks.
            for line in open(sl_dl, encoding='utf-8'):
                doi = line.split('\t')[0].strip()
                if doi and not any(t['doi'] == doi for t in todo):
                    todo.append({'doi': doi, 'holding': False,
                                 'from': f'{tag} shortlist'})
        openq = [{'doi': f['doi'], 'prefix': f['doi'].split('/', 1)[0], 'rows': [],
                  'body': '', 'has_body': False, 'has_si': False, 'need_si': True,
                  'from': f'{tag} mention trail'} for f in todo
                 if f['doi'].split('/', 1)[0] in OPEN_PREFIX]
        manual = [f['doi'] for f in todo if f['doi'] not in {o['doi'] for o in openq}]
        qf = os.path.join(DATA, f'_si_queue_{tag}_{d}.json')
        json.dump(openq, open(qf, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print(f'open-prefix DOIs queued for download: {len(openq)} -> {qf}')
        print(f'paywalled prefixes need a person (no shadow libraries): {len(manual)}')
        json.dump(manual, open(os.path.join(DATA, f'_browser_queue_{tag}_{d}.json'),
                               'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        by_script = {}
        for o in openq:
            by_script.setdefault(OPEN_PREFIX[o['prefix']], []).append(o['doi'])
        # the fetchers read the queue from SI_QUEUE, so the standing
        # 数据文件/_si_queue_20261027.json is never swapped out from under a run
        for script in sorted(by_script):
            env2 = {'SI_QUEUE': qf}
            if script == 'fetch_springer_nature.py':
                prefixes = sorted({d2.split('/', 1)[0] for d2 in by_script[script]})
                steps.append(run([py, os.path.join(WORK, script)] + prefixes,
                                 env=env2, label='9 fetch ' + script))
            else:
                steps.append(run([py, os.path.join(WORK, script)], env=env2,
                                 label='9 fetch ' + script))

        # A download is only a download until the corpus says what it bought.
        # The landed documents go through the standing intake chain (renaming is
        # a no-op when the fetcher already wrote canonical names, extraction is
        # what creates the cache), then the scan runs again and the two reports
        # are compared by scan_diff.py. "Nothing new" is a measured result, not
        # an assumption, and it belongs in the log next to the fetch.
        steps.append(run([py, os.path.join(WORK, 'normalize_names.py'),
                          '--dirs', os.path.join(WORK, 'pdf'), '--as', 'SI', '--apply'],
                         log=os.path.join(DATA, f'_{tag}_intake_{d}.log'),
                         label='10 intake rename'))
        steps.append(run([py, os.path.join(WORK, 'extract_new.py'), '--write'],
                         log=os.path.join(DATA, f'_{tag}_extract_{d}.log'),
                         label='11 extract'))
        after = os.path.join(DATA, f'_{tag}_scan_after_{d}.json')
        steps.append(run([py, os.path.join(WORK, 'scan_nodoi_corpus.py'), '--out', after],
                         log=after + '.log', label='12 re-scan'))
        steps.append(run([py, os.path.join(WORK, 'scan_diff.py'), '--before', paths['scan'],
                          '--after', after,
                          '--out', os.path.join(DATA, f'_{tag}_scan_diff_{d}.txt')],
                         label='12b measure the gain'))

    # 13 certify. On 2026-10-30 the batch folder held a regression report that was
    # a `cp` of the 10-28 file, and the only thing that found it was comparing the
    # two by hand. "Verified" has to be produced by the run that made the change,
    # so the read-back and the guard are steps, not a habit.
    steps.append(run([py, os.path.join(WORK, 'spotcheck_rows.py'),
                      '--queue', paths['jobs'],
                      '--out', os.path.join(DATA, f'_{tag}_spotcheck_{d}.txt')],
                     label='13 read the queued rows back'))
    steps.append(run([py, os.path.join(WORK, 'naming_regression.py'),
                      '--out', os.path.join(DATA, f'_{tag}_regression_{d}.json')],
                     label='13b naming regression'))

    fails = [s for s in steps if not s[0]]
    print('\nhunt finished: %d steps, %d failed' % (len(steps), len(fails)))
    print('database written:', 'yes (--write)' if args.write else 'no')
    print('artefacts in', DATA, ':', [os.path.basename(p) for p in
                                      (paths['scan'], paths['jobs'], paths['gate2'],
                                       table, paths['mention'], mtable, fetch)])
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
