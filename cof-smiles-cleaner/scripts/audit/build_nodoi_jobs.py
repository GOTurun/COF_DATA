# -*- coding: utf-8 -*-
"""Turn the corpus scan's corroborated leads into write-gate jobs, and say plainly
which ones the write gates will not accept.

`scan_nodoi_corpus.py` answers "which row is made by a paper we already hold".
A lead is not a write: it still has to pass gate 1 (the quote is verbatim in the
cache, coverage >= 0.8, the row's name is inside the quote) and gate 2 (that cache
really belongs to the DOI). This script is the packaging step in between, and it
runs gate 1's own checks before handing anything over, so the review table can say
*why* a row is queued rather than leaving a person to discover it in a log.

One lead per row, chosen by how many of the row's own values the making sentence
carries; a tie goes to the DOI that sorts first, so the file is reproducible. Rows
whose second-best DOI also corroborates are kept in the report as `also`, because
choosing between two papers is a human call, not a tie-break.

Nothing here writes: `apply_body_audit.py` stays dry until `--apply`, and this
script only produces the jobs it would be given.

    python 工作_si_main/build_nodoi_jobs.py \
        --scan 数据文件/_nodoi_corpus_scan_20261029_vetoed.json \
        --jobs 数据文件/_nodoi_lead_jobs_20261029.json \
        --table 数据文件/_nodoi_lead_review_20261029.md
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import textindex as T                      # noqa: E402
import cut_si_jobs as CUT                  # noqa: E402
import apply_body_audit as G1              # noqa: E402  (the checks are gate 1's)
from audit_body_candidates import clean    # noqa: E402
from scan_nodoi_corpus import flex         # noqa: E402  (same name spelling)


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def doi_of_stem(stem):
    """`10.1002_anie.201909554` -> `10.1002/anie.201909554`.

    Only the first underscore is the DOI's own slash; a suffix that happens to
    carry one must not become a second separator.
    """
    return stem.replace('_', '/', 1)


def main():
    scan_path = arg('--scan', os.path.join(ROOT, '数据文件', '_nodoi_corpus_scan.json'))
    jobs_path = arg('--jobs', os.path.join(ROOT, '数据文件', '_nodoi_lead_jobs.json'))
    table_path = arg('--table', os.path.join(ROOT, '数据文件', '_nodoi_lead_review.md'))
    gate2_path = arg('--gate2')
    status_want = (arg('--status') or 'corroborated').split(',')
    scan = json.load(open(scan_path, encoding='utf-8'))
    rows = json.load(open(os.path.join(ROOT, '数据文件',
                                       'cof_data_smiles_dois.json'), encoding='utf-8'))
    # gate 2 answers per DOI; a lead whose document carries no identity mark is
    # listed for a person but never queued, because "the quote is in a cache we
    # hold" says nothing about which article that cache came from.
    gate2 = json.load(open(gate2_path, encoding='utf-8'))['per_doi'] if gate2_path else {}
    T.build(force=True)

    jobs, blocked, notes = [], [], []
    for lead in scan['detail']:
        if lead['status'] not in status_want or not lead['dois']:
            continue
        idx = lead['idx']
        row = rows[idx]
        ranked = sorted(lead['dois'],
                        key=lambda d: (-len(d['corrob']), d['stem']))
        best = ranked[0]
        doi = doi_of_stem(best['stem'])
        src = 'si' if best['kind'] == 'si' else 'body'
        quote = CUT.squash(clean(best['quote']))
        name = (row.get('cof_name') or '').split(' (')[0].strip()
        # The same stranded-leader rule `cut_si_jobs.py` applies to the SI queue: a
        # layout extractor ends a sentence at the period inside `(Fig. 1a)`, so the
        # scan hands over a quote whose last token is an open bracket. Measured
        # 2026-10-30 on rows 1554 and 2708, which were written and then read back
        # ending in `(Fig.` - true of the document, but a quote a reviewer has to
        # guess the rest of. Trim it, and if trimming would leave an unbalanced
        # bracket behind, say so instead of shipping it.
        head = CUT.CAPTION_TAIL.sub('', quote).rstrip()
        trimmed_tail = bool(head) and head != quote
        unbalanced = (head.count('(') != head.count(')')
                      or head.count('[') != head.count(']'))
        if trimmed_tail and not unbalanced:
            quote = head

        # gate 1's own tests, run here so the table explains a rejection up front
        cands = T.texts(best['stem'], T.SI if src == 'si' else T.MAIN)
        why = []
        if not cands:
            why.append('cache disappeared')
        else:
            body = CUT.squash(clean(open(cands[0], encoding='utf-8',
                                         errors='ignore').read()))
            if len(quote) < 80:
                why.append(f'quote too short ({len(quote)})')
            if name and name.lower() not in quote.lower():
                why.append('COF name absent from quote')
            if quote not in body:
                why.append('quote not verbatim in cache')
            cov = G1.coverage(quote, body)
            if cov < 0.8:
                why.append(f'coverage {cov:.2f}')
        if trimmed_tail and unbalanced:
            why.append('quote ends in an unbalanced bracket once the stranded '
                       'figure leader is removed')
        verdict = (gate2.get(doi) or {}).get('verdict', '')
        if gate2_path and verdict in ('no_identity_mark', 'no_cache'):
            why.append(f'gate 2: {verdict}')
        elif gate2_path and not verdict and not why:
            # a row gate 1 already rejected never reached the identity run, so an
            # absent verdict there is not a second finding worth reporting
            why.append('gate 2: this DOI was not in the checked set')
        also = [doi_of_stem(d['stem']) for d in ranked[1:] if d['corrob']]
        rec = {'idx': idx, 'cof_name': row.get('cof_name'), 'doi': doi, 'src': src,
               'role': best['role'], 'corrob': best['corrob'], 'quote': quote,
               'text_file': os.path.basename(cands[0]) if cands else '',
               'gate2': f"{verdict or 'unchecked'}"
                        f"{'/crossref-only' if (gate2.get(doi) or {}).get('crossref_mark') else ''}",
               'also': also, 'blocked': why}
        notes.append(rec)
        if why:
            blocked.append(rec)
        else:
            jobs.append({'idx': idx, 'doi': doi, 'src': src, 'quote': quote,
                         'section': f"reverse corpus scan, {best['role']}",
                         'note': f"{scan['at']} 反向扫描候选：本行材料在 "
                                 f'{doi} 的{"SI" if src == "si" else "正文"}里以产物身份出现'
                                 f'（{best["role"]}），该行自带条件值在同句印证：'
                                 + '、'.join(best['corrob']) + '。'})

    json.dump(jobs, open(jobs_path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

    distinct = {j['doi'] for j in jobs}
    multi = [n for n in notes if n['also']]
    lines = [
        '# 无 DOI 行 - 本地语料反向扫描候选（%s）' % scan['at'],
        '',
        '判据：%s' % scan['rule'],
        '',
        f"- 扫描文档 {scan['documents_scanned']} 份，无 DOI 行 {scan['rows_without_doi']} 条",
        f"- 句子级否决丢掉的行数：{scan['making_sentences_thrown_away_by_the_veto']}",
        f"- 名字以产物身份出现（heading/product-clause）：{scan['rows_with_a_making_hit']} 行",
        f"- 产物身份 + 本行条件值印证：{scan['rows_with_making_and_corroboration']} 行",
        f"- 本脚本排队（通过门1全部检查）：{len(jobs)} 行 / {len(distinct)} 个 DOI",
        f"- 本脚本拦下（门1会拒、或门2认不出身份）：{len(blocked)} 行",
        f"- 有两个 DOI 同时印证、需要人来选：{len(multi)} 行",
        '',
        '门2那一列是 DOI 身份判定：`doi-printed` 表示文档自己印了这个 DOI，'
        '`crossref-title` 表示只靠 Crossref 标题对上（行内无 `paper_title`，标题信号用不上），'
        '`no_identity_mark` 表示文档里既没有 DOI 串、题头也对不上——这种行不排队，交人工。',
        '',
        '| 行号 | COF 名 | 候选 DOI | 来源 | 角色 | 印证的本行值 | 门2 | 逐字引文 |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for n in notes:
        if n['blocked']:
            continue
        lines.append(f"| {n['idx']} | {n['cof_name']} | {n['doi']} | {n['src']} | "
                     f"{n['role']} | {'、'.join(n['corrob'])} | {n['gate2']} | "
                     f"{n['quote'][:170]} |")
    if blocked:
        lines += ['', '## 拦下的（门1会拒或门2认不出，所以没排队）', '',
                  '| 行号 | COF 名 | 候选 DOI | 为什么 |', '|---|---|---|---|']
        for n in blocked:
            lines.append(f"| {n['idx']} | {n['cof_name']} | {n['doi']} | "
                         f"{'; '.join(n['blocked'])} |")
    open(table_path, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    print(f'leads read: {len(notes)} | queued: {len(jobs)} '
          f'({len(distinct)} DOIs) | blocked by gate 1 tests: {len(blocked)} '
          f'| two DOIs corroborate: {len(multi)}')
    for n in blocked:
        print(f"  blocked [{n['idx']}] {n['cof_name']}: {'; '.join(n['blocked'])}")
    print('wrote', jobs_path)
    print('wrote', table_path)


if __name__ == '__main__':
    # no argparse here, so `--help` was parsed as "no flags" and the script did
    # its real work - re-scanning, re-cutting, re-writing a queue - instead of
    # answering the question. Print the docstring and stop.
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.rstrip())
        sys.exit(0)
    main()
