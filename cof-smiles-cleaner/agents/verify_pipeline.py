# -*- coding: utf-8 -*-
"""
verify_pipeline.py - headless 3-agent paper/data matcher with FULL trace
preservation. Companion to verify_pipeline.md (mode B).

For each dataset entry that has paper_doi + a downloaded PDF:
  agent 1 paper-reader     reads the PDF synthesis section
  agent 2 data-summarizer  summarises the DB entry
  agent 3 match-judge      adjudicates the two
Every API request/response is appended verbatim to
  verification_traces/<cof_name>/transcript.jsonl
and each agent's parsed output is saved as reader_output.json /
summarizer_output.json / judge_output.json + verdict.md.

Usage:
  export ANTHROPIC_API_KEY=sk-...           # ANTHROPIC_BASE_URL honoured
  python agents/verify_pipeline.py --dataset cof_data_smiles_dois.json \
      --papers-dir papers --out verification_traces --limit 5

Dependencies: pip install pdfminer.six anthropic
"""
import argparse
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')

PERSONA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'personas')
MODEL_DEFAULT = 'claude-sonnet-4-6'   # override with --model
MAX_TOKENS = 4096


def load_persona(name):
    """Persona file -> system prompt (strip the Claude Code frontmatter)."""
    path = os.path.join(PERSONA_DIR, name + '.md')
    text = open(path, encoding='utf-8').read()
    if text.startswith('---'):
        end = text.find('\n---', 3)
        text = text[end + 4:] if end > 0 else text
    return text.strip()


class Trace:
    """One JSONL transcript per entry; every message pair appended verbatim."""

    def __init__(self, path):
        self.path = path
        self.f = open(path, 'a', encoding='utf-8')

    def log(self, kind, agent, payload):
        rec = {'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'kind': kind, 'agent': agent, 'payload': payload}
        self.f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        self.f.flush()

    def close(self):
        self.f.close()


def extract_pdf_text(pdf_path, max_chars=120000):
    """pdfminer-based text extraction; keeps order, tolerates bad PDFs."""
    try:
        from pdfminer.high_level import extract_text
    except ImportError:
        sys.exit('pip install pdfminer.six  (needed for PDF text extraction)')
    try:
        text = extract_text(pdf_path)
    except Exception as e:
        return None, 'pdf extract failed: %s' % e
    return text[:max_chars], None


def call_agent(client, trace, agent, system, user, model):
    """One API call; request+response logged verbatim to the trace."""
    trace.log('request', agent, {'system': system, 'user': user,
                                 'model': model, 'max_tokens': MAX_TOKENS})
    resp = client.messages.create(
        model=model, max_tokens=MAX_TOKENS, system=system,
        messages=[{'role': 'user', 'content': user}])
    text = ''.join(b.text for b in resp.content if getattr(b, 'type', '') ==
                   'text')
    usage = {'input_tokens': resp.usage.input_tokens,
             'output_tokens': resp.usage.output_tokens}
    trace.log('response', agent, {'text': text, 'usage': usage,
                                  'stop_reason': resp.stop_reason})
    return text


def parse_json_block(text):
    """Pull the outermost {...} JSON out of a model reply."""
    m = re.search(r'\{.*\}', text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        # tolerate trailing commas / bare newlines inside strings? no - retry
        # with a json-repair-lite: strip trailing commas before } ]
        s = re.sub(r',(\s*[}\]])', r'\1', m.group(0))
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return None


def safe_dir_name(name):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', name)[:120]


def process_entry(client, entry, pdf_path, out_dir, model, pdf_cache=None):
    name = entry.get('cof_name') or 'unknown'
    d = os.path.join(out_dir, safe_dir_name(name))
    os.makedirs(d, exist_ok=True)
    trace = Trace(os.path.join(d, 'transcript.jsonl'))

    json.dump(entry, open(os.path.join(d, 'entry.json'), 'w',
                          encoding='utf-8'), ensure_ascii=False, indent=1)

    # ---- agent 2 first (cheap, no PDF): database summarizer ----
    sys_prompt = load_persona('data-summarizer')
    user = ('数据库条目 JSON 如下,请按你的角色输出:\n\n'
            + json.dumps(entry, ensure_ascii=False, indent=1))
    summary_text = call_agent(client, trace, 'data-summarizer', sys_prompt,
                              user, model)
    summary_json = parse_json_block(summary_text)
    json.dump({'raw': summary_text, 'json': summary_json},
              open(os.path.join(d, 'summarizer_output.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)

    # ---- agent 1: paper reader ----
    if pdf_cache is None:
        pdf_text, err = extract_pdf_text(pdf_path)
        pdf_cache = (pdf_text, err)
    pdf_text, err = pdf_cache
    if err or not pdf_text:
        reader_json = {'synthesis_section_found': False, 'error': err or
                       'empty text'}
        json.dump({'raw': '', 'json': reader_json},
                  open(os.path.join(d, 'reader_output.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False, indent=1)
        trace.log('error', 'paper-reader', {'error': err or 'empty'})
        verdict = {'verdict': 'INSUFFICIENT',
                   'reasons_zh': ['PDF 文本抽取失败,无法读取论文']}
    else:
        sys_prompt = load_persona('paper-reader')
        user = ('论文全文文本如下(来自 %s)。目标材料名:%s。\n'
                '请按你的角色,只提取合成/反应部分的报道。\n\n%s'
                % (os.path.basename(pdf_path), name, pdf_text))
        reader_text = call_agent(client, trace, 'paper-reader', sys_prompt,
                                 user, model)
        reader_json = parse_json_block(reader_text)
        json.dump({'raw': reader_text, 'json': reader_json},
                  open(os.path.join(d, 'reader_output.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False, indent=1)

        # ---- agent 3: judge ----
        sys_prompt = load_persona('match-judge')
        user = ('论文解析员输出:\n%s\n\n数据库解读员输出:\n%s\n\n'
                '请按你的角色逐项裁决。'
                % (json.dumps(reader_json, ensure_ascii=False),
                   json.dumps(summary_json, ensure_ascii=False)))
        judge_text = call_agent(client, trace, 'match-judge', sys_prompt,
                                user, model)
        verdict = parse_json_block(judge_text) or {}
        json.dump({'raw': judge_text, 'json': verdict},
                  open(os.path.join(d, 'judge_output.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False, indent=1)

    # ---- verdict.md (human-browsable) ----
    with open(os.path.join(d, 'verdict.md'), 'w', encoding='utf-8') as f:
        v = verdict.get('verdict', '?')
        conf = verdict.get('confidence', '?')
        f.write('# %s\n\n**裁决: %s**(置信度 %s,匹配分 %s)\n\n'
                % (name, v, conf, verdict.get('match_score', '?')))
        f.write('- DOI: %s\n' % entry.get('paper_doi'))
        f.write('- PDF: %s\n\n' % pdf_path)
        para = (verdict.get('decision_paragraph_zh')
                or (verdict.get('json') or {}).get('decision_paragraph_zh')
                or '')
        f.write('## 裁决意见\n\n%s\n\n' % para)
        reasons = verdict.get('reasons_zh') or []
        if reasons:
            f.write('## 理由\n\n')
            for r in reasons:
                f.write('- %s\n' % r)
        cn = verdict.get('check_next') or []
        if cn:
            f.write('\n## 建议后续\n\n')
            for r in cn:
                f.write('- %s\n' % r)
    trace.log('done', 'pipeline', {'verdict': verdict.get('verdict', '?')})
    trace.close()
    return verdict.get('verdict', '?'), name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', default='cof_data_smiles_dois.json')
    ap.add_argument('--papers-dir', default='papers')
    ap.add_argument('--out', default='verification_traces')
    ap.add_argument('--limit', type=int, default=None)
    ap.add_argument('--model', default=MODEL_DEFAULT)
    ap.add_argument('--doi', help='verify a single DOI only')
    args = ap.parse_args()

    if not os.environ.get('ANTHROPIC_API_KEY'):
        sys.exit('set ANTHROPIC_API_KEY (and optionally ANTHROPIC_BASE_URL)')

    try:
        import anthropic
    except ImportError:
        sys.exit('pip install anthropic')
    client = anthropic.Anthropic()

    data = json.load(open(args.dataset, encoding='utf-8'))
    # collect entries with a resolved DOI AND a downloaded PDF
    manifest_path = os.path.join(args.papers_dir, 'manifest.json')
    manifest = json.load(open(manifest_path, encoding='utf-8')) \
        if os.path.exists(manifest_path) else {}
    jobs = []
    for e in data:
        doi = e.get('paper_doi')
        if not doi:
            continue
        rec = manifest.get(doi) or {}
        pdf = rec.get('file') if rec.get('status') == 'ok' else None
        if not pdf or not os.path.exists(pdf):
            pdf = os.path.join(args.papers_dir,
                               re.sub(r'[^A-Za-z0-9._-]+', '_', doi)
                               + '.pdf')
            if not os.path.exists(pdf):
                continue
        if args.doi and doi != args.doi:
            continue
        jobs.append((e, pdf))
    if args.limit:
        jobs = jobs[:args.limit]

    print('entries to verify: %d (model %s)' % (len(jobs), args.model))
    os.makedirs(args.out, exist_ok=True)
    report = []
    for i, (e, pdf) in enumerate(jobs):
        v, name = process_entry(client, e, pdf, args.out, args.model)
        report.append({'cof_name': name, 'doi': e.get('paper_doi'),
                       'verdict': v})
        print('  %d/%d  %-40s %s' % (i + 1, len(jobs), name[:40], v))

    with open(os.path.join(args.out, '_report.md'), 'w',
              encoding='utf-8') as f:
        f.write('# 论文匹配检验汇总\n\n| COF | DOI | 裁决 |\n|---|---|---|\n')
        for r in report:
            f.write('| %s | %s | %s |\n'
                    % (r['cof_name'], r['doi'], r['verdict']))
    print('-> %s/_report.md' % args.out)


if __name__ == '__main__':
    main()
