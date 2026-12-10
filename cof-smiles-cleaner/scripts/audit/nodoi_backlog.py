# -*- coding: utf-8 -*-
"""One ledger for the no-DOI backlog: which rows are searched, which are blocked, which are left.

Every tool downstream of a search answers "what did this batch buy". Nothing so far
answered "of the 1517 rows that carry no DOI, how many are actually still open", and
that number is the one that decides whether another search leg is worth an hour of
agent time. Reading it by hand meant opening a shortlist, five search-answer files,
four hold files and six gate-3 diffs and hoping they agree; they do not, because they
were written at different hours against a database another session was rewriting.

So this walks the *current* database and puts every no-DOI row in exactly one bucket,
in a fixed priority order. The order is the argument: a row that already has a queued
job or a named hold is not open work, and counting it as open is how a backlog looks
bigger than it is.

  queued-pending-write  a job file holds a passing quote for this idx. Somebody else
                        is about to write it; searching it again is duplicate work.
  blocked-hold          a packer or a gate refused this idx today, with a reason. The
                        reason is printed, because "held" is not a verdict.
  fine-review-pending   the fine pass read a candidate off the disk and returned
                        review / conflict / fix / defer. That is a reader's decision,
                        not a search task, and sending it to a searcher wastes the leg.
  lead-readable         a candidate DOI exists, its text is on disk, and no fine pass
                        has scored that pair yet. The cheapest bucket in the file: it
                        costs a run of `noquote_evidence.py`, not a search.
  lead-fetchable        a candidate DOI exists, its text is not on disk, and the DOI is
                        an article (not a `.s00N` supplement). Download work.
  read-on-disk-none     every readable candidate was scored and came back `none` - the
                        corpus has been asked about this row and said nothing. Only a
                        new document changes the answer.
  candidate-junk        the only candidates are Crossref supplement DOIs of papers that
                        merely mention the name. Treat as unsearched.
  searched-miss         a searcher looked and recorded why it came back empty. Re-search
                        only if the query shape changes.
  open                  nothing has ever been asked about this row. The real backlog.

Usage:
  python 工作_si_main/nodoi_backlog.py [--db ...] [--date YYYYmmdd]
      [--out 数据文件/_nodoi_backlog_<date>.json]
      [--table 数据文件/_nodoi_backlog_<date>.md]
      [--bucket open] [--emit 数据文件/_nodoi_backlog_open_<date>.json]

`--emit` writes the row indices of one bucket so a search leg starts from the ledger
instead of from a fresh ranking: two legs run in parallel and neither re-walks the
other's rows.
"""
import argparse
import glob
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')

import nodoi_shortlist as SL  # noqa: E402

# the shortlist's own rule, imported rather than retyped: a DOI is readable only if
# the index can hand back text for it
_DISK = {}


def ONDISK(doi):
    if doi not in _DISK:
        _DISK[doi] = SL.on_disk(doi)
    return _DISK[doi]

SI_DOI = re.compile(r'\.s\d+$')
IDX_RE = re.compile(r'changed row indices: \[([0-9,\s]*)\]')
GAVE_RE = re.compile(r'rows newly given a DOI: (\d+)')

BUCKETS = ['queued-pending-write', 'blocked-hold', 'fine-review-pending',
           'lead-readable', 'lead-fetchable', 'read-on-disk-none',
           'candidate-junk', 'searched-miss', 'open']


def _load(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except (ValueError, OSError):
        return None


def _rows_of(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for key in ('jobs', 'rows', 'leads', 'held', 'dropped', 'rejected', 'queue'):
            if isinstance(obj.get(key), list):
                return obj[key]
        return list(obj.values())
    return []


def _idx_field(rec):
    if not isinstance(rec, dict):
        return None
    v = rec.get('idx')
    if v is None:
        v = rec.get('row_idx') or rec.get('index')
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def collect(date):
    """Read every artifact that can speak about a row, newest first."""
    st = {
        'queued': {}, 'hold': {}, 'miss': {}, 'lead': defaultdict(list),
        'fine': defaultdict(dict), 'written_today': [], 'files': Counter(),
    }
    # jobs that passed the packer: the write another session is about to make
    for pat in ('_nodoi_jobs_*final*.json', '_nodoi_jobs_*_r*.json',
                '_nodoi_web_*jobs*.json', '_noquote_jobs*.json',
                '_reader_queue*.json'):
        for p in sorted(glob.glob(os.path.join(DATA, pat))):
            if 'cutrejected' in p or 'dropped' in p or 'held' in p:
                continue
            for rec in _rows_of(_load(p)):
                i = _idx_field(rec)
                if i is not None and isinstance(rec, dict) and rec.get('doi'):
                    st['queued'].setdefault(i, {'doi': rec['doi'], 'file': os.path.basename(p)})
            st['files'][os.path.basename(p)] += 1
    # refusals, with the reason beside the row
    for pat in ('_*held*.json', '_*cutrejected*.json', '_*dropped*.json',
                '_*refused*.json'):
        for p in sorted(glob.glob(os.path.join(DATA, pat))):
            for rec in _rows_of(_load(p)):
                i = _idx_field(rec)
                if i is None:
                    continue
                why = (rec.get('hold') or rec.get('reason') or rec.get('hold_reason')
                       or rec.get('why') or rec.get('cut') or 'held') if isinstance(rec, dict) else 'held'
                st['hold'].setdefault(i, {'why': str(why)[:120], 'file': os.path.basename(p)})
            st['files'][os.path.basename(p)] += 1
    # what searchers answered: leads and the misses only they record
    for p in sorted(glob.glob(os.path.join(DATA, '_nodoi_web_search_*.json'))):
        d = _load(p)
        if not isinstance(d, dict):
            continue
        for rec in d.get('leads') or []:
            i = _idx_field(rec)
            if i is not None and rec.get('doi'):
                st['lead'][i].append({'doi': rec['doi'], 'src': 'web', 'readable': None})
        for rec in d.get('misses') or []:
            i = _idx_field(rec)
            if i is not None:
                st['miss'].setdefault(i, {'why': str(rec.get('why') or rec.get('tried') or '')[:200],
                                          'file': os.path.basename(p)})
        st['files'][os.path.basename(p)] += 1
    # what the fine pass already read off the disk, per (row, candidate DOI)
    for p in sorted(glob.glob(os.path.join(DATA, '_nodoi_cands_*.json'))):
        d = _load(p)
        if not isinstance(d, dict):
            continue
        for k, rec in (d.get('rows') or {}).items():
            if not isinstance(rec, dict):
                continue
            i = _idx_field(rec)
            if i is None:
                continue
            st['fine'][i][rec.get('doi') or k] = rec.get('status') or '?'
        st['files'][os.path.basename(p)] += 1
    # gate-3 diffs: what today's writes actually did
    for p in sorted(glob.glob(os.path.join(DATA, '_rowdiff_*%s*' % date))):
        try:
            txt = open(p, encoding='utf-8').read()
        except OSError:
            continue
        m, g = IDX_RE.search(txt), GAVE_RE.search(txt)
        if m and g and int(g.group(1)):
            st['written_today'].append({'file': os.path.basename(p),
                                        'rows': int(g.group(1)),
                                        'idx': [int(x) for x in m.group(1).split(',') if x.strip()]})
        st['files'][os.path.basename(p)] += 1
    return st


def widest_shortlist():
    """(path, rows covered) of the shortlist that answers for the most rows.

    The default used to be *the newest file by mtime*, and that silently changed the
    meaning of the ledger: run at 10:58 against the corpus-scan shortlist it reported
    `candidate-junk 918 / lead-readable 117`, run an hour later against the web-tier
    shortlist (206 KB, written by the last leg to finish) the same command said
    `open 1154 / lead-readable 28`. Two numbers, one tool, no note about which input
    produced which. A backlog ledger whose headline depends on what ran last is not a
    ledger, so the input is chosen by coverage and the coverage is printed.
    """
    best, n = '', -1
    for p in sorted(glob.glob(os.path.join(DATA, '_nodoi_shortlist*.json'))):
        try:
            k = len(shortlist_rows(p)[0])
        except (OSError, ValueError):
            continue
        if k > n:
            best, n = p, k
    return best, n


def shortlist_rows(path):
    """idx -> candidates, from the newest shortlist that carries per-candidate readability."""
    d = _load(path)
    if not isinstance(d, dict):
        return {}, {}
    rows = d.get('rows') or {}
    out = {}
    for k, v in rows.items():
        try:
            i = int(k)
        except (TypeError, ValueError):
            continue
        # `rows` is keyed by idx but its value is {idx, cof_name, candidates:[...]}
        if isinstance(v, dict):
            out[i] = v.get('candidates') or []
        elif isinstance(v, list):
            out[i] = v
    return out, d.get('download') or {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--date', default=time.strftime('%Y%m%d'))
    ap.add_argument('--shortlist', default='')
    ap.add_argument('--out', default='')
    ap.add_argument('--table', default='')
    ap.add_argument('--bucket', default='')
    ap.add_argument('--emit', default='')
    a = ap.parse_args()

    db = _load(a.db) or []
    no = [i for i, r in enumerate(db) if not str(r.get('paper_doi') or '').strip()]

    sl_path = a.shortlist
    if not sl_path:
        sl_path, sl_rows = widest_shortlist()
    else:
        sl_rows = len(shortlist_rows(sl_path)[0])
    if not sl_path:
        sl_rows = 0
    short, _ = shortlist_rows(sl_path) if sl_path else ({}, {})

    st = collect(a.date)
    written = {i for w in st['written_today'] for i in w['idx']}

    buckets = defaultdict(list)
    detail = {}
    for i in no:
        if i in st['queued']:
            b, note = 'queued-pending-write', st['queued'][i]
        elif i in st['hold']:
            b, note = 'blocked-hold', st['hold'][i]
        else:
            cand = list(short.get(i) or [])
            for c in cand:
                # the shortlist recorded readability when it ran; the corpus has been
                # fetched into since, so ask the index again (memoized per DOI)
                if isinstance(c, dict) and c.get('doi') and not SI_DOI.search(str(c['doi'])):
                    d = ONDISK(c['doi'])
                    c['readable'] = d['body'] or d['si']
            for l in st['lead'].get(i, []):
                d = ONDISK(l['doi'])
                cand.append({'doi': l['doi'], 'tiers': ['web'],
                             'readable': d['body'] or d['si'], 'score': 0})
            real = [c for c in cand if isinstance(c, dict) and c.get('doi')
                    and not SI_DOI.search(str(c['doi']))]
            fine = st['fine'].get(i, {})
            fresh = [c for c in real if c.get('readable') and c['doi'] not in fine]
            unread = [c for c in real if not c.get('readable')]
            verdicts = sorted({v for v in fine.values() if v})
            READ = {'review', 'conflict', 'fix', 'defer'}
            if set(verdicts) & READ:
                b, note = 'fine-review-pending', {'statuses': '+'.join(verdicts),
                                                  'n_scored': len(fine)}
            elif fresh:
                b, note = 'lead-readable', {'doi': fresh[0]['doi'],
                                            'tiers': '+'.join(fresh[0].get('tiers') or []),
                                            'n_fresh': len(fresh)}
            elif unread:
                b, note = 'lead-fetchable', {'doi': unread[0]['doi'],
                                             'tiers': '+'.join(unread[0].get('tiers') or []),
                                             'n_cand': len(unread)}
            elif fine:
                b, note = 'read-on-disk-none', {'n_scored': len(fine),
                                                'statuses': '+'.join(verdicts) or 'none'}
            elif cand:
                b, note = 'candidate-junk', {'n_cand': len(cand)}
            elif i in st['miss']:
                b, note = 'searched-miss', st['miss'][i]
            else:
                b, note = 'open', {'n_cand': 0}
        buckets[b].append(i)
        detail[i] = {'bucket': b, 'name': (db[i].get('cof_name') or '')[:60], **(note or {})}

    order = [b for b in BUCKETS if b in buckets]
    counts = {b: len(buckets[b]) for b in order}
    out = a.out or os.path.join(DATA, '_nodoi_backlog_%s.json' % a.date)
    json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'db': os.path.basename(a.db),
               'db_mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(a.db))),
               'shortlist': os.path.basename(sl_path) if sl_path else '',
               'shortlist_rows': sl_rows,
               'no_doi_rows': len(no), 'counts': counts,
               'written_today': st['written_today'],
               'buckets': {b: buckets[b] for b in order},
               'detail': {str(i): detail[i] for i in no}},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    lines = ['# 无 DOI 行台账 %s' % a.date, '',
             '库 `%s`，短清单 `%s`。无 DOI 行 **%d**；今日各次写库新给 DOI **%d** 行。'
             % (os.path.basename(a.db), os.path.basename(sl_path) if sl_path else '-',
                len(no), sum(w['rows'] for w in st['written_today'])), '',
             '| 桶 | 行 | 处置 |', '|---|---|---|']
    FIX = {'queued-pending-write': '已有通过打包的作业，等写库，不要再搜',
           'blocked-hold': '被打包器/门拒绝，理由在 JSON 里',
           'fine-review-pending': '细筛给了 review/conflict/fix/defer → 等独立阅读裁决，不是搜索任务',
           'lead-readable': '有可读候选还没被细筛读过 → 跑 noquote_evidence，不必下载',
           'lead-fetchable': '候选是正刊 DOI 但文本不在盘上 → 下载后细筛',
           'read-on-disk-none': '盘上候选已被细筛判 none（名字不在文中）→ 语料对这行已问尽',
           'candidate-junk': '只有 Crossref 附件(.s00N)候选，等同没搜过',
           'searched-miss': '搜索员查过并记录了空手原因',
           'open': '从没被问过 → 真正的待搜队列'}
    for b in order:
        lines.append('| `%s` | %d | %s |' % (b, counts[b], FIX[b]))
    if st['hold']:
        reasons = Counter(d['why'] for i, d in detail.items() if d['bucket'] == 'blocked-hold')
        lines += ['', '## 挂起理由', '', '| 理由 | 行 |', '|---|---|']
        for r, n in reasons.most_common(12):
            lines.append('| %s | %d |' % (r.replace('|', '/'), n))
    lines += ['', '## 今日写库', '', '| gate 3 | 新给 DOI | 行 |', '|---|---|---|']
    for w in st['written_today']:
        lines.append('| %s | %d | %s |' % (w['file'], w['rows'],
                                            ', '.join(str(x) for x in w['idx'][:12])))
    table = a.table or os.path.join(DATA, '_nodoi_backlog_%s.md' % a.date)
    open(table, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    print('no-DOI rows %d | shortlist %s covers %d of them'
          % (len(no), os.path.basename(sl_path) if sl_path else '-', sl_rows))
    for b in order:
        print('  %-20s %4d' % (b, counts[b]))
    print('written today: %d rows in %d gate-3 diffs'
          % (sum(w['rows'] for w in st['written_today']), len(st['written_today'])))
    print('-> %s' % out)
    print('-> %s' % table)
    if a.bucket and a.emit:
        idx = buckets.get(a.bucket, [])
        json.dump({'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'bucket': a.bucket,
                   'rows': [{'idx': i, 'cof_name': db[i].get('cof_name'),
                             'note': detail[i]} for i in idx]},
                  open(a.emit, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('emitted %d %s rows -> %s' % (len(idx), a.bucket, a.emit))
    elif a.bucket:
        print('--bucket needs --emit')


if __name__ == '__main__':
    main()
