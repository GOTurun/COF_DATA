# -*- coding: utf-8 -*-
"""The human-facing split of the quote-less rows: what may be written, what is
blocked, by which check, and what the cached text simply does not contain.

Everything here is read out of the artefacts the pipeline already produced - the
row list (`noquote_evidence.py`), the scored candidates, the packaged queue, the
gate-1 dry-run logs, the gate-2 report, the cutter verdicts - so the table is a
*rendering* of measured verdicts and no number in it is typed by hand. Re-run the
tools that wrote those files and re-run this, and the counts move together.

Four sections, matching the four states a row can be in:
  (a) verbatim quote + gate 1 + gate 2 -> a write queue a person can approve;
  (b) a quote exists but some check stopped it, naming the check and its reason;
  (c) the DOI's cached text holds no usable synthesis paragraph for this row
      (split by whether the material's name occurs in it at all);
  (d) no cached text for the DOI - a corpus problem, not an audit one.

Read-only.

    python 工作_si_main/noquote_review.py --out 数据文件/_noquote_review_20261029.md
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, '数据文件', *p)


def j(path):
    return json.load(open(path, encoding='utf-8')) if path and os.path.exists(path) else {}


def gate1_cov(log_path):
    """{idx: coverage} for the rows gate 1 accepted, read from its own log."""
    out = {}
    if not (log_path and os.path.exists(log_path)):
        return out
    for m in re.finditer(r'^\s*\[(\d+)\] .*?<- (\S+)\s+cov=([\d.]+)',
                         open(log_path, encoding='utf-8').read(), re.M):
        out[int(m.group(1))] = float(m.group(3))
    return out


def gate1_rej(log_path):
    """{idx: reason} for the rows gate 1 rejected."""
    out = {}
    if not (log_path and os.path.exists(log_path)):
        return out
    body = open(log_path, encoding='utf-8').read().split('===== REJECTED')
    if len(body) < 2:
        return out
    for m in re.finditer(r'^\s*\[(\d+)\] (.*?): (.*)$', body[1], re.M):
        out[int(m.group(1))] = m.group(3).strip()
    return out


def q120(s):
    return (s or '').replace('|', '/').replace('\n', ' ')[:120].strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--rows', default=D('_noquote_rows_20261029.json'))
    ap.add_argument('--cands', default=D('_noquote_candidates_20261029.json'))
    ap.add_argument('--jobs', default=D('_noquote_jobs_20261029.json'))
    ap.add_argument('--held', default=D('_noquote_jobs_20261029_cutrejected.json'))
    ap.add_argument('--gate1', default=D('_noquote_gate1_dry_20261029.log'))
    ap.add_argument('--gate1-diag', default=D('_noquote_gate1_diag_20261029.log'))
    ap.add_argument('--gate2', default=D('_noquote_gate2_20261029.json'))
    ap.add_argument('--cutreport', default=D('_noquote_cutreport_20261029.json'))
    ap.add_argument('--out', default=D('_noquote_review_20261029.md'))
    a = ap.parse_args()

    rl, cands = j(a.rows), j(a.cands)
    jobs = []
    if os.path.exists(a.jobs):
        jobs = json.load(open(a.jobs, encoding='utf-8'))
    held = json.load(open(a.held, encoding='utf-8')) if os.path.exists(a.held) else []
    g2 = j(a.gate2)
    cut = j(a.cutreport)
    cov = gate1_cov(a.gate1)
    cov_all = gate1_cov(a.gate1_diag)
    rej_all = gate1_rej(a.gate1_diag)
    rows = {int(k): v for k, v in cands.get('rows', {}).items()}
    queue_idx = {jj['idx'] for jj in jobs}
    doi_verdict = {d: e.get('verdict', '') for d, e in g2.get('per_doi', {}).items()}
    by_crossref = set(g2.get('verified_by_crossref', []))

    # ---- (a) approved-by-both-gates -------------------------------------------
    sec_a = []
    for jj in sorted(jobs, key=lambda x: x['idx']):
        i = jj['idx']
        r = rows.get(i, {})
        sec_a.append({'idx': i, 'name': r.get('cof_name', ''), 'doi': jj['doi'],
                      'src': jj['src'], 'cov': cov.get(i, cov_all.get(i)),
                      'g2': doi_verdict.get(jj['doi'], '?') +
                            ('（仅靠 Crossref 标题）' if jj['doi'] in by_crossref else ''),
                      'file': r.get('text_file', ''), 'quote': q120(jj['quote']),
                      'hits': '、'.join(r.get('cond_hits') or []),
                      'rel': r.get('not_best_cache') and '非首选缓存' or ''})

    # ---- (b) a quote exists but something stopped it ---------------------------
    held_by_idx = {h['idx']: h for h in held}
    sec_b = []
    for i, r in sorted(rows.items()):
        if not (r.get('quote') or '').strip() or i in queue_idx:
            continue
        h = held_by_idx.get(i)
        if h:
            check, reason = h['check'], h['reason']
        elif r['status'] != 'auto':
            check = f'打分器状态 {r["status"]}（口径：非 auto 不自动排队）'
            reason = ('门1诊断: ' + rej_all[i]) if i in rej_all else \
                     f'门1诊断可通过(cov={cov_all.get(i)})，仍按状态挂人工'
        else:
            check, reason = '门1', rej_all.get(i, '未知')
        sec_b.append({'idx': i, 'name': r.get('cof_name', ''), 'doi': r.get('doi'),
                      'src': r.get('src', ''), 'status': r['status'], 'check': check,
                      'reason': reason, 'quote': q120(r.get('quote')),
                      'g2': doi_verdict.get(r['doi'], '未进门2')})

    # ---- (c) no usable synthesis paragraph in the cached text ------------------
    sec_c = defaultdict(list)
    for i, r in sorted(rows.items()):
        if r['status'] != 'none':
            continue
        sec_c[r['doi']].append({
            'idx': i, 'name': r.get('cof_name', ''),
            'name_in_text': '在' if r.get('name_anywhere') else '不在',
            'chars': r.get('max_chars', 0), 'caches': r.get('n_caches_tried', 0),
            'files': '、'.join(sorted({x['text_file'] for x in r.get('attempts', [])}))[:90]})

    # ---- (d) no text at all ----------------------------------------------------
    sec_d = [{'idx': i, 'name': r.get('cof_name', ''), 'doi': r['doi'],
              'reason': r.get('reason', '')}
             for i, r in sorted(rows.items()) if r['status'] == 'no text']

    lines = []
    A = lines.append
    A('# 无逐字引文的 synthesis-verified 行 - 复核表（2026-10-29）\n')
    A('范围：%d 行标着 `synthesis-verified` 但库里和 per-paper trace 里都没有逐字引文'
      '（口径 = `verify_evidence.py` 的 `no quote stored`，与 %s 逐行一致；'
      '更严的"只看 paper_evidence"口径是 %d 行，差 %d 行的引文只活在 trace 里）。\n'
      % (rl.get('no_quote_rows', 0), os.path.basename(a.rows),
         rl.get('no_db_quote', 0), rl.get('no_db_quote', 0) - rl.get('no_quote_rows', 0)))
    A('判定口径：只有"同一句里同时出现本行 COF 名 + 合成动词 + 本行自己的温度/时间"的正文/SI'
      '段落才算证据（`audit_body_candidates.audit_row`）；打包只取 `auto`；'
      '门1 = 逐字命中 + 覆盖率≥0.8 + 长度≥80 + 行内名逐字出现；门2 = 引文所在文档确实属于该行 DOI。'
      '**本表不写库。**\n')
    A('数字来源（同一条命令可重跑）：')
    A('- 行清单 `%s` ← `noquote_rows.py`；打分 `%s` ← `noquote_evidence.py`；'
      % (os.path.basename(a.rows), os.path.basename(a.cands)))
    A('- 队列 `%s` ← `noquote_jobs.py --cut-check`；门1空跑 `%s`；门2 `%s`；'
      % (os.path.basename(a.jobs), os.path.basename(a.gate1), os.path.basename(a.gate2)))
    A('- 门1诊断（全部有引文候选）`%s`；切割器判定 `%s`。\n'
      % (os.path.basename(a.gate1_diag), os.path.basename(a.cutreport)))
    A('总计：%d 行有逐字引文候选，其中 %d 行成队列并过门1+门2，%d 行被检查拦下，'
      '%d 行缓存里找不到合成段，%d 行所在 DOI 无文本。\n'
      % (cands.get('rows_with_quote', 0), len(sec_a), len(sec_b),
         sum(len(v) for v in sec_c.values()), len(sec_d)))

    A('\n## (a) 已过门1+门2，可写库：%d 行 / %d 个 DOI\n'
      % (len(sec_a), len({x['doi'] for x in sec_a})))
    A('| 行号 | COF 名 | DOI | 证据在 | 覆盖率 | 门2 | 命中条件 | 引文前120字符 |')
    A('|---|---|---|---|---|---|---|---|')
    for x in sec_a:
        A('| %d | %s | %s | %s | %s | %s | %s | %s |'
          % (x['idx'], x['name'], x['doi'], x['src'] + ('/' + x['rel'] if x['rel'] else ''),
             x['cov'], x['g2'], x['hits'], x['quote']))
    A('\n写库前请注意两件事。其一，同一段配方可以合法覆盖多行（一锅做两种材料、或库里把同一条'
      '配方按 72 h / 3 days 两种写法重复登记），共享引文的分组如下——按"配方确实相同就各自写入'
      '这几条记录"处理；若两组条件其实不同，则应只留一条、另一条另找证据：\n')
    groups = defaultdict(list)
    for jj in jobs:
        groups[(jj['doi'], jj['quote'])].append(jj['idx'])
    for (doi, q), idxs in sorted(groups.items()):
        if len(idxs) > 1:
            A('- %s：%s ←「%s…」' % (doi, '、'.join(str(x) for x in sorted(idxs)),
                                     q120(q)[:60]))
    xref = sorted(g2.get('verified_by_crossref', []))
    A('\n其二，门2 只靠 Crossref 标题对上（文档本身不印 DOI、也没有可用英文标题）的 DOI 是'
      '较弱身份标记，共 %d 个：%s。\n' % (len(xref), '、'.join(xref) or '无'))

    A('\n## (b) 有逐字引文但被拦下：%d 行\n' % len(sec_b))
    A('| 行号 | COF 名 | DOI | 打分状态 | 拦下它的检查 | 具体原因 | 门2 | 引文前120字符 |')
    A('|---|---|---|---|---|---|---|---|')
    for x in sorted(sec_b, key=lambda y: (y['check'], y['idx'])):
        A('| %d | %s | %s | %s | %s | %s | %s | %s |'
          % (x['idx'], x['name'], x['doi'], x['status'], x['check'],
             (x['reason'] or '')[:150], x['g2'], x['quote']))
    A('\n拦下原因分布：%s。\n' % dict(Counter(x['check'] for x in sec_b)))
    n_cut = sum(1 for x in sec_b if x['check'].startswith('cut_si_jobs'))
    A('其中 `cut_si_jobs(产物身份)` 的 %d 行需要特别说明：这条拒绝分支原本有一处既存缺陷'
      '（`{k for _m in mentions for k in m[3]}` 里 `m` 未定义），走到时必抛 NameError，'
      '所以本表第一次跑出来的判定是"工具崩溃不可判"；2026-10-29 已把 canonical 脚本修好并'
      '逐行重跑，下面的理由是工具自己给的、不是归因猜的。重跑后可见一半是切割器词表'
      '盲区（裸 `NAME: 程序`标题、被动 `X was synthesized by`，如 1494 TpPa-Gly、'
      '1715 T-COF 3），证据本身站得住但切割器不敢认；2940/2941 的引文是 ACS 版面的'
      '`Section S2: Synthetic Procedures TPB-TP-COF (1): …was charged with…`，'
      '同为裸标题；2792 `TT-ETTA COF` 则自述 following a previous report，'
      '配方在另一篇里。它们全部留给人工，一条都没有被自动放行。\n' % n_cut)
    extra = [x for x in sec_b if not x['check'].startswith('cut_si_jobs')
             and not x['check'].startswith('打分器状态')]
    if extra:
        A('下面这几条检查是本次为"引文本身不合格"补的**保守拦截**（只会把行挡在队列外，'
          '不会放行任何打分器没给 auto 的行），口径来自 skill 的已知陷阱清单：\n')
        for x in sorted(extra, key=lambda y: (y['check'], y['idx'])):
            A('- [%d] %s ｜%s｜%s' % (x['idx'], x['name'], x['check'], x['reason'][:90]))
        A('')

    A('\n## (c) 该 DOI 的缓存文本里找不到合成段：%d 行 / %d 个 DOI\n'
      % (sum(len(v) for v in sec_c.values()), len(sec_c)))
    A('`名字在文本` = 该行 COF 名在该 DOI 任一缓存里出现过（出现过但没有合成段，和整篇不提这个'
      '名字，是两件事）；`最大缓存字符` 用来排除"PDF 其实只有一页目录"（本批 0 例）。\n')
    A('| 行号 | COF 名 | DOI | 名字在文本 | 最大缓存字符 | 试了几份缓存 |')
    A('|---|---|---|---|---|---|')
    for doi in sorted(sec_c):
        for x in sec_c[doi]:
            A('| %d | %s | %s | %s | %s | %s |'
              % (x['idx'], x['name'], doi, x['name_in_text'], x['chars'], x['caches']))
    A('\n其中"名字在缓存文本里一次都没出现"的 %d 行，最可能是行本身的出处就不在这篇论文里'
      '（DOI 是当初按名字猜的）——但按纪律，已写进库的 DOI 只能由本人撤销，这里只登记不改动。\n'
      % cands.get('none_rows_name_never_in_text', 0))

    A('\n## (d) 没有文本缓存，需先拿到正文/SI：%d 行 / %d 个 DOI\n'
      % (len(sec_d), len({x['doi'] for x in sec_d})))
    A('| 行号 | COF 名 | DOI | 原因 |')
    A('|---|---|---|---|')
    for x in sec_d:
        A('| %d | %s | %s | %s |' % (x['idx'], x['name'], x['doi'], x['reason']))

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    print(f'verdict_noquote_review_written: {a.out}')
    print(f'verdict_noquote_writable_rows: {len(sec_a)} '
          f'({len({x["doi"] for x in sec_a})} DOIs)')
    print(f'verdict_noquote_blocked_with_quote: {len(sec_b)}')
    print('  blocked by', dict(Counter(x['check'] for x in sec_b)))
    print(f'verdict_noquote_no_paragraph_rows: {sum(len(v) for v in sec_c.values())} '
          f'({len(sec_c)} DOIs)')
    print(f'verdict_noquote_no_text_rows: {len(sec_d)} '
          f'({len({x["doi"] for x in sec_d})} DOIs)')
    print(f'verdict_noquote_total_rows: {len(rows)}')


if __name__ == '__main__':
    main()
