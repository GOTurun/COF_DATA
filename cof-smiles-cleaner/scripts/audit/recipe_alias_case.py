"""Measure an explicitly delimited alias case and its numeric collisions, without writing the DB."""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import apply_body_audit as G
import condition_mismatch as C
import textindex as T
import verify_job_doi_identity as I


def token(text, value):
    return bool(re.search(r'(?<![A-Za-z0-9])' + re.escape(value) +
                          r'(?![A-Za-z0-9])', text, re.I))


def recipe_score(row, text):
    vals = [v for v in C.values(row) if C.is_recipe(v)]
    found, absent = C.check(C.squash(text), vals)
    return {'values': len(vals), 'present': len(found),
            'share': len(found) / len(vals) if vals else None,
            'present_fields': found, 'absent': absent}


def measure(rows, spec):
    if not isinstance(spec['idx'], int) or not 0 <= spec['idx'] < len(rows):
        raise ValueError('invalid row index')
    if spec['src'] not in ('body', 'si') or not spec['ligand_tokens'] or not spec['paper_label']:
        raise ValueError('source, printed label and ligand tokens must be explicit')
    text, cache = G.load_body_file(spec['doi'], spec['src'])
    start, end = G.match_norm(spec['start']), G.match_norm(spec['end'])
    if not start or not end or text.count(start) != 1:
        raise ValueError('start must identify exactly one span in the default cache')
    a = text.index(start)
    if text[a:].count(end) != 1:
        raise ValueError('end must identify exactly one endpoint after start')
    b = text.index(end, a) + len(end)
    if b < a + len(start):
        raise ValueError('end precedes the end of start')
    quote = text[a:b]
    row = rows[spec['idx']]
    score = recipe_score(row, quote)
    base = G.match_norm(row['cof_name'].split(' (')[0])
    kind = T.SI if spec['src'] == 'si' else T.MAIN
    path = T.texts(spec['doi'], kind)[0]
    with open(path, 'rb') as f:
        raw_bytes = f.read()
    raw = raw_bytes.decode('utf-8')
    doi_mark, title_mark, detail = I.marks(raw, spec['doi'], row.get('paper_title') or '')
    collisions = []
    for idx, other in enumerate(rows):
        result = recipe_score(other, quote)
        if result['values'] < 4 or result['present'] != result['values']:
            continue
        ligand_text = ' '.join(l.get('name') or '' for l in other.get('ligands') or [])
        collisions.append({'idx': idx, 'cof_name': other.get('cof_name'),
                           'stored_doi': other.get('paper_doi'),
                           'recipe_values': result['values'],
                           'ligand_tokens_in_row': all(token(ligand_text, t)
                                                       for t in spec['ligand_tokens'])})
    keys = [r['idx'] for r in collisions if r['ligand_tokens_in_row']]
    return {'spec': spec, 'cof_name': row['cof_name'], 'stored_doi': row.get('paper_doi'),
            'cache': cache, 'cache_sha256': hashlib.sha256(raw_bytes).hexdigest(),
            'database_rows': len(rows),
            'quote': quote, 'quote_length': len(quote), 'offsets': [a, b],
            'literal_db_name_in_quote': base.casefold() in quote.casefold(),
            'paper_label_in_quote': token(quote, spec['paper_label']),
            'ligand_tokens_in_quote': all(token(quote, t) for t in spec['ligand_tokens']),
            'identity': {'doi_mark': doi_mark, 'title_mark': title_mark, 'detail': detail},
            'recipe': score, 'numeric_collisions': collisions,
            'numeric_and_ligand_token_rows': keys,
            'collision_scope': 'all DB rows; numeric occurrences and ligand-name tokens only, not chemical equivalence',
            'verdict': 'decision-required', 'write_allowed': False}


def score_controls(rows, jobs):
    controls = []
    for job in jobs:
        text, cache = G.load_body_file(job['doi'], job.get('src', 'body'))
        quote = G.match_norm(job['quote'])
        row = rows[job['idx']]
        controls.append({'idx': job['idx'], 'doi': job['doi'], 'cache': cache,
                         'quote_verbatim': bool(quote) and quote in text,
                         'quote_recipe': recipe_score(row, quote),
                         'default_document_recipe': recipe_score(row, text)})
    return controls


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case', required=True)
    p.add_argument('--db', default=os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json'))
    p.add_argument('--baseline', required=True)
    p.add_argument('--control-jobs', help='also measure recipe-only numeric coverage for existing quotes')
    p.add_argument('--out', required=True)
    p.add_argument('--table', required=True)
    a = p.parse_args()
    with open(a.db, encoding='utf-8') as f:
        rows = json.load(f)
    with open(a.case, encoding='utf-8') as f:
        spec = json.load(f)
    with open(a.baseline, encoding='utf-8') as f:
        baseline = json.load(f)
    result = measure(rows, spec)
    result['baseline'] = {'file': os.path.basename(a.baseline),
                          'pairs': baseline['pairs'], 'counts': baseline['counts'],
                          'groups': baseline['groups'],
                          'scope': 'historical sampled pairs, not globally unique rows or writable counts'}
    sc = result['recipe']
    lines = ['# Alias decision case', '',
             f"Row {spec['idx']}: {result['cof_name']} -> {spec['doi']}",
             f"Printed product label: {spec['paper_label']}",
             f"Cache: {result['cache']}; quote length: {result['quote_length']}",
             f"Literal DB name in quote: {result['literal_db_name_in_quote']}",
             f"Recipe numbers: {sc['present']}/{sc['values']} (cell/PXRD excluded)",
             f"Identity: {json.dumps(result['identity'], ensure_ascii=False)}", '',
             '> ' + result['quote'], '', '## Collisions across the entire current DB',
             f"Numeric full matches (>=4 values): {len(result['numeric_collisions'])}",
             f"Also carrying both ligand tokens in their stored names: {result['numeric_and_ligand_token_rows']}",
             '', '| Row | Material | Values | Both ligand tokens |', '|---|---|---|---|']
    for r in result['numeric_collisions']:
        lines.append(f"| {r['idx']} | {r['cof_name']} | {r['recipe_values']} | {r['ligand_tokens_in_row']} |")
    if a.control_jobs:
        with open(a.control_jobs, encoding='utf-8') as f:
            result['controls'] = score_controls(rows, json.load(f))
        lines += ['', '## Literal-name controls (cell/PXRD excluded)',
                  'Numeric matcher results are not chemical equivalence or permission to repair text.']
        for control in result['controls']:
            q, d = control['quote_recipe'], control['default_document_recipe']
            line = (f"Row {control['idx']}: quote {q['present']}/{q['values']}; "
                    f"default document {d['present']}/{d['values']}; verbatim={control['quote_verbatim']}")
            lines.append(line)
            lines.append('Unmatched in quote: ' + json.dumps(q['absent'], ensure_ascii=False))
            print(line)
    lines += ['', '## Historical concession comparison',
              f"Baseline: {baseline['pairs']} sampled pairs; not re-measured by this case.",
              'The earlier 47/48 exclusive keys refer only to sampled candidate pairs, not the whole DB.',
              'The historical R0/R1 checks lowercased the needle but not the document; their pass counts are not reliable estimates of name absence.',
              'The historical R3 grouping used a series label even for ligand-only matches; its exclusive-key count is not a ligand-pair uniqueness result.',
              '', 'Recommendation: allow only an explicitly approved row/DOI/printed-label mapping, after an independent chemical review.',
              'Do not rename the DB material, loosen the global literal-name gate, or infer chemical identity from numeric matches.',
              'Approval must specify how to store the printed label alongside the unchanged DB label. No current write path is changed here.',
              '', 'verdict_alias_case: decision-required; database writes: 0']
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    with open(a.table, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines[:9] + lines[-8:]))
    print('numeric collisions:', len(result['numeric_collisions']),
          'with ligand tokens:', result['numeric_and_ligand_token_rows'])
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
