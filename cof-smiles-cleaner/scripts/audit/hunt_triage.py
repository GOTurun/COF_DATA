"""Split a `--hunt` pass into the three things a condition mismatch can be.

`condition_mismatch.py --hunt` answers "which documents in the corpus print this
row's recipe numbers", but it answers it as a ranked list, and a ranked list is a
question with the shape of an answer. On 2026-10-31 the user asked for the actual
split: of the 79 rows already written as `synthesis-verified` whose cited document
prints under half the stored values, which cite the wrong paper and which merge two
papers' recipes into one record. This tool reads the hunt report and says which.

It cannot say "wrong" from the ranking alone, because two documents can share a
temperature and a time and still be different materials. So it asks the second
question in the gate, the one the write gate already uses: does the row's own COF
name appear in that document as a word, and does that document also print the
recipe? A document that names the material and prints the conditions is a paper
that made it. Then:

  cited-is-best-printer   the cited document is the top printer of the row's
                          recipe, so the low share is the *other* stored values -
                          cell parameters and pxrd angles that live in a
                          structure file, not a synthesis paragraph. Not a
                          provenance fault; a field the row should not have
                          carried from this document.
  wrong-paper-lead        another document both names the material and prints
                          strictly more of the row's recipe than the cited one.
  merged-two-papers       the cited document names the material and prints part of
                          the recipe, and a different document prints more of it
                          than the cited one does - i.e. the row's conditions come
                          from somewhere else while the citation points at the
                          paper that merely names the COF. Read as: the record is
                          two sources in one row.
  no-recipe-witness       no document in the corpus prints any of the row's
                          recipe values. The numbers were not read off this corpus.
  numeric-agreement-no-name  some other document prints the row's numbers but
                          never names the material, and the cited document prints
                          fewer. Two papers can share `120 °C, 3 d`; that is not a
                          provenance claim, so this row goes to a person.
  cited-prints-nothing    the cited document prints no recipe value and no other
                          document both prints more and names the material.

Everything is reported, nothing is rewritten: a row is only ever moved by
`apply_body_audit.py` after the three gates and two readers, and an already-written
DOI is the user's to revoke.

  python 工作_si_main/hunt_triage.py \
      --hunt 数据文件/_sv_mismatch_hunt_pass_<date>.json \
      --out 数据文件/_sv_mismatch_triage_<date>.json \
      --table 数据文件/_sv_mismatch_triage_<date>.md
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import textindex as T  # noqa: E402

DATA = os.path.join(ROOT, '数据文件')
DB = os.path.join(DATA, 'cof_data_smiles_dois.json')


def squash(s):
    return re.sub(r'\s+', ' ', s or '')


def name_in(text, name):
    """The row's COF name as a whole word, case-insensitively.

    `binds_ok` in the write gate is stricter - it wants the name bound to the
    conditions - but this is a triage of already-written rows, and the question
    here is only "does this document speak of this material at all".
    """
    if not name:
        return False
    return re.search(r'(?<![\w.-])' + re.escape(name) + r'(?![\w-])',
                     text, re.I) is not None


def read(stem, kind, cache):
    key = (stem, kind)
    if key not in cache:
        cache[key] = squash(T.read_texts(stem, kind) or '')
    return cache[key]


def _sample(hits, stem, found_count):
    """The window around the matching numbers, for the hit that printed that many.

    A lead a person has to reopen three files to confirm is a lead that does not
    get confirmed, so the sentence travels with the verdict.
    """
    for h in hits:
        if h['doi_stem'] == stem and h['found'] == found_count:
            return h.get('sample') or []
    for h in hits:
        if h.get('sample'):
            return h['sample']
    return []


def triage(rec, rows, cache):
    doi = rec['doi']
    stem = doi.replace('/', '_')
    idx = int(rec['idx'])
    name = rows[idx].get('cof_name') or ''

    hits = rec.get('corpus_top') or []
    cited = [h for h in hits if h['doi_stem'] == stem]
    other = [h for h in hits if h['doi_stem'] != stem]
    # the best the cited document does, across main and SI: one document is
    # indexed twice when both halves print the numbers, and the row is about the
    # paper, not about which half
    cited_best = max(cited, key=lambda h: h['found']) if cited else None
    other_best = other[0] if other else None  # the report already ranks these

    of = (cited_best or other_best or {}).get('of') or rec['values']
    cb = cited_best['found'] if cited_best else 0
    ob = other_best['found'] if other_best else 0

    cited_names = False
    for h in cited:
        if name_in(read(h['doi_stem'], h['kind'], cache), name):
            cited_names = True
            break
    other_names = ''
    for h in other:
        if ob and h['found'] == ob and name_in(read(h['doi_stem'], h['kind'], cache), name):
            other_names = h['doi_stem']
            break
    # Every document printing that many recipe values, not just the first. Row 522
    # (TpPa-1) has two at 10/11: `10.1021/ja308278w`, the paper that made it, and
    # an MDPI article that reprints its conditions in its own experimental
    # section. Numbers alone cannot tell those apart, so naming one "the" lead
    # would be a guess dressed as a ranking.
    ties = sorted({h['doi_stem'] for h in other if ob and h['found'] == ob})

    if not hits:
        verdict = 'no-recipe-witness'
    elif cb and cb >= ob:
        # the cited document is the corpus's best printer of this recipe. The low
        # share that put the row on the list is then the *other* stored fields -
        # cell parameters and diffraction angles, which come out of a structure
        # file and were never going to be in a synthesis paragraph.
        verdict = 'cited-is-best-printer'
    elif other_names and cb and cited_names and ob > cb:
        verdict = 'merged-two-papers'
    elif other_names and ob > cb:
        verdict = 'wrong-paper-lead'
    elif ob and not other_names:
        # The arithmetic agrees and the name does not. On 2026-10-31 the 5-row
        # probe put a row whose cited document prints none of its recipe values in
        # the same bucket as a row whose cited document prints the most, because
        # the only test left was "does anyone name the material" - and "no" is not
        # a pass. `2/2` on `temperature, time` is a temperature and a time, not a
        # provenance claim, so this row goes to a person, not to a verdict.
        verdict = 'numeric-agreement-no-name'
    else:
        verdict = 'cited-prints-nothing'

    return {'idx': idx, 'cof_name': name, 'doi': doi,
            'share_of_stored': rec['share'], 'recipe_of': of,
            'cited_prints': cb, 'cited_names_material': cited_names,
            'other_best': (other_best or {}).get('doi_stem'),
            'other_prints': ob, 'other_names_material': other_names or None,
            'other_ties': ties,
            'fields_cited': (cited_best or {}).get('fields'),
            'fields_other': other_best.get('fields') if other_best else None,
            'sample_other': _sample(other, other_names or (other_best or {}).get('doi_stem'), ob),
            'sample_cited': _sample(cited, stem, cb),
            'verdict': verdict,
            'paper_match': rec.get('paper_match')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hunt', required=True, help='a condition_mismatch.py --hunt report')
    ap.add_argument('--out', default='')
    ap.add_argument('--table', default='')
    ap.add_argument('--show', type=int, default=15)
    args, _unknown = ap.parse_known_args()

    recs = json.load(open(args.hunt, encoding='utf-8'))
    rows = json.load(open(DB, encoding='utf-8'))
    cache = {}
    out = []
    uncited = 0
    for r in recs:
        if not r.get('doi'):
            uncited += 1
            continue
        out.append(triage(r, rows, cache))
    if not out:
        # Every verdict below is a comparison between the CITED document and the
        # rest of the corpus. A `--hunt` over rows that have no DOI yet has no
        # cited side, so there is nothing to triage - and printing
        # `verdict_triage: yes` over zero rows reads as a pass (2026-11-07, on a
        # 25-row no-key hunt report).
        print('triage of 0 hunt row(s): %d record(s) in %s, %d with no cited DOI'
              % (len(recs), os.path.basename(args.hunt), uncited))
        print('  nothing was measured. For rows with no DOI, the path is')
        print('  hunt_leads.py -> noquote_evidence.py, not a cited-vs-corpus split.')
        print('  verdict_triage: no')
        sys.exit(2)

    tally = {}
    for r in out:
        tally[r['verdict']] = tally.get(r['verdict'], 0) + 1

    ORDER = ('cited-is-best-printer', 'merged-two-papers', 'wrong-paper-lead',
             'numeric-agreement-no-name', 'cited-prints-nothing',
             'no-recipe-witness')
    print('triage of %d hunt row(s):' % len(out))
    for k in ORDER:
        print('  %-28s %d' % (k, tally.get(k, 0)))
    # One number has to be honest about its denominator or it reads as a verdict.
    print('  caches opened to test the material name: %d' % len(cache))
    uncached = [r['idx'] for r in out if not r['cited_prints'] and not r['other_prints']]
    if uncached:
        print('  rows whose cited document prints NO recipe value: %d %s'
              % (len(uncached), uncached[:12]))

    if args.out:
        json.dump(out, open(args.out, 'w', encoding='utf-8'), indent=1,
                  ensure_ascii=False)
        print('wrote %s' % args.out)
    if args.table:
        lines = ['# hunt triage of %s' % os.path.basename(args.hunt), '',
                 'Row counts, then every row that is not `cited-is-best-printer`.',
                 '',
                 '| verdict | rows |', '|---|---|']
        for k in ORDER:
            lines.append('| %s | %d |' % (k, tally.get(k, 0)))
        lines += ['', '| idx | material | cited DOI | prints | other DOI | prints | ties |',
                  '|---|---|---|---|---|---|---|']
        for r in out:
            if r['verdict'] == 'cited-is-best-printer':
                continue
            lines.append('| %d | %s | %s | %d/%d | %s | %d/%d | %d |' % (
                r['idx'], r['cof_name'], r['doi'], r['cited_prints'], r['recipe_of'],
                r['other_best'] or '-', r['other_prints'], r['recipe_of'],
                len(r['other_ties'] or [])))
        lines += ['', '`ties` is how many non-cited documents print exactly that',
                  'many recipe values. A tie above 1 means the numbers do not',
                  'identify one paper on their own - the name test picks the',
                  'candidate, the reading picks the real one.', '']
        lines += ['', '## What the other document actually prints', '',
                  'The sentence behind each lead above, so the verdict can be read',
                  'without opening the caches.', '']
        for r in out:
            if r['verdict'] == 'cited-is-best-printer' or not r['sample_other']:
                continue
            lines.append('- **%d %s** - `%s` (%d/%d of the recipe):' % (
                r['idx'], r['cof_name'], r['other_best'], r['other_prints'],
                r['recipe_of']))
            for s in r['sample_other']:
                lines.append('  > %s' % s)
            if r['sample_cited']:
                lines.append('  the cited `%s` prints (%d/%d): %s' % (
                    r['doi'].replace('/', '_'), r['cited_prints'], r['recipe_of'],
                    r['sample_cited'][0]))
            lines.append('')
        lines += ['', 'Nothing here is rewritten. A `wrong-paper-lead` is a row for',
                  '`apply_body_audit.py` to re-run through the three gates and two',
                  'readers; an already-written DOI is the user\'s to revoke.', '']
        open(args.table, 'w', encoding='utf-8').write('\n'.join(lines))
        print('wrote %s' % args.table)
    print('  verdict_triage: yes')


if __name__ == '__main__':
    main()
