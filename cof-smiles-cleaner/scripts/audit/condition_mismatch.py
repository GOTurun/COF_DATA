# -*- coding: utf-8 -*-
"""Does this document actually print this row's numbers?

Three gates stand between a quote and the database: is the sentence verbatim in a
cached text, is that text the article its DOI claims, and does the sentence MAKE the
row's material rather than mention it. None of them reads the numbers.

On 2026-10-30 two readers disagreed for exactly that reason. Reader 1 passed rows
105 and 638: the sentence is verbatim in `10.1016/j.aca.2022.340040`, it makes the
row's DaTp as the product, and the identity mark holds. Reader 2 failed them: that
paper makes DaTp by **grinding** Da with p-toluenesulfonic acid and hydrothermal
treatment at 120 °C for 24 h, while the row stores the classic solvothermal recipe
(Da 62.4 mg / 0.3 mmol, Tp 42 mg / 0.2 mmol, 1 mL mesitylene + 1 mL dioxane, 0.2 mL
8 M AcOH, 120 °C for 3 days) - which is `10.1002/anie.201607812`'s SI procedure, and
the row's PXRD peaks 5.9° and 23.0° appear in the candidate nowhere. The FAIL-wins
rule in `audit_verdict_filter.py` held both rows, so the error did not land - but a
rule that holds a row is not a measurement of why.

This is that measurement. A row's condition values (ligand amounts, molar ratios,
solvent volumes, temperature, time, catalyst amount, PXRD peak positions and lattice
constants) are turned into number+unit patterns and asked of a candidate document,
one value at a time, and the answer is a count: `8 of 14 present, 6 absent`. A quote
that passes with 2 of 14 values is a different kind of claim from a quote that passes
with 13 of 14, and now the difference is printed instead of judged.

`--hunt` answers the half a reader answered by eye: when the candidate does not print
the values, WHICH document in the corpus does? It ranks every DOI the index sees by
how many of this row's values its cached text contains, so "these numbers come from
another paper" arrives as a named DOI and a cache path rather than a hunch.

Read-only by construction: it opens caches through `textindex`, writes only its own
report.

Usage:
  python 工作_si_main/condition_mismatch.py --rows 105,638 --doi 10.1002/anie.201607812
  python 工作_si_main/condition_mismatch.py --jobs 数据文件/_hunt6_jobs_20261030.json
  python 工作_si_main/condition_mismatch.py --rows 105 --hunt 6
  python 工作_si_main/condition_mismatch.py --verified --show 25 \
      --out 数据文件/_condition_verified_<date>.json \
      --emit-sv-mismatch 数据文件/_sv_mismatch_hunt_<date>.json
"""
import argparse
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, '工作_si_main')
DATA = os.path.join(ROOT, '数据文件')
sys.path.insert(0, HERE)

import textindex as T  # noqa: E402  (the index is the only way to a cache)

# a unit as written in a row vs as written in an English paper. `M` and `m` collide,
# so concentration is only matched with a word boundary and a following comma/space
UNIT_ALT = {
    'mg': r'mg|milligrams?',
    'g': r'(?<!m)g\b|grams?',
    'mmol': r'mmol|millimoles?',
    'mol': r'(?<!m)mol(?![li])|moles?',
    'ml': r'ml(?:s)?|milliliters?|millilitres?',
    'ul': r'u?l\b|microliter|microlitre|µl',
    'l': r'(?<![a-z])l\b|liters?',
    'm': r'(?<![\d.])m\b(?![a-z])|molar\b',
    'c': r'°\s*c\b|\bo\s?c\b|degrees? celsius|celsius',
    'h': r'(?<![\d.])h\b|hrs?|hours?',
    'day': r'days?|d\b',
    'min': r'min(?:s)?|minutes?',
    'a': r'(?<![\d.])a(?:ngstr[oød]m)?s?\b',
    # a two-theta is stored as a bare float, so the unit is the tool's own guess at
    # how the paper writes it: `3.5 degrees`, `3.5°`, `2 theta = 3.5`
    'deg': r'deg(?:rees?)?\b|°|\b2\s*θ|\b2\s*theta',
}


def squash(text):
    """Lowercase, one space between words, the punctuation a PDF splits glued back.

    Delegated to norm.unit_squash so the unit/degree lookalike folding lives in one
    place shared with every other provenance matcher (was a hand table local to this
    file; behaviour unchanged, just centralised).
    """
    import norm
    return norm.unit_squash(text)


def unit_key(unit):
    u = (unit or '').strip().lower().replace('µ', 'u').replace('μ', 'u')
    if not u:
        return ''
    for key in ('mmol', 'mol', 'mg', 'ml', 'ul', 'min', 'day', 'days', 'hours', 'hr',
                '°c', 'oc', 'c', 'h', 'a', 'm', 'g', 'l'):
        if u.startswith(key):
            return {'days': 'day', 'hours': 'h', 'hr': 'h', '°c': 'c', 'oc': 'c'}.get(key, key)
    return ''


def values(row):
    """Every number this row stores with the unit it stored it under.

    Free-text fields (`method`) are skipped on purpose: a sentence is what the three
    gates already test, and a number scraped out of prose would report a match that
    means nothing.
    """
    out = []

    def add(field, raw, as_unit=''):
        if raw is None:
            return
        # "62.4 mg, 0.3 mmol" is TWO claims, not one - taking only the first match
        # would test the mass and let the mole count go unchecked
        for m in re.finditer(r'([\d]+(?:[.,]\d+)?)\s*([A-Za-z°µμ%]*)', str(raw)):
            num = m.group(1).replace(',', '.')
            num = re.sub(r'\.0+$', '', num)
            key = unit_key(m.group(2)) or as_unit
            if key:
                out.append({'field': field, 'raw': '%s %s' % (m.group(1), m.group(2)),
                            'number': num, 'unit': key})

    for lig in row.get('ligands') or []:
        add('ligand.amount: %s' % (lig.get('name') or '?'), lig.get('amount'))
        add('ligand.molar_ratio', lig.get('molar_ratio'))
    cond = row.get('synthesis_conditions') or {}
    for s in cond.get('solvents') or []:
        add('solvent: %s' % (s.get('name') or '?'), s.get('volume_or_ratio'))
    for key in ('temperature', 'time'):
        v = cond.get(key) or {}
        if v:
            add(key, '%s %s' % (v.get('value'), v.get('unit') or ''))
    for catalyst_key in ('catalyst', 'additive', 'modulator'):
        c = cond.get(catalyst_key) or {}
        if c:
            add('%s: %s' % (catalyst_key, c.get('name') or '?'), c.get('amount'))
    pxrd = row.get('pxrd_data') or {}
    for peak in pxrd.get('peaks') or []:
        # a two-theta is stored as a bare float; the paper prints "3.5 degrees (100)"
        add('pxrd.two_theta', peak.get('two_theta'), 'deg')
    cell = pxrd.get('cell_parameters') or {}
    for key in ('a', 'b', 'c'):
        if cell.get(key) is not None:
            add('cell.%s' % key, '%s A' % cell[key])
    for key in ('alpha', 'beta', 'gamma'):
        if cell.get(key) is not None:
            add('cell.%s' % key, cell[key], 'deg')
    # a bare ratio ("1.5") with no unit is the row's own arithmetic, not a printed
    # value; it matches by accident in any text that contains digits
    return [v for v in out if v['unit']]


def pattern(v):
    num = v['number']
    # `120.0 °C` (stored as a float) and `120 °C` (printed) are one claim, and a paper
    # that prints `29.8330 A` is agreeing with a row that stores 29.833 - so a value
    # with a decimal point may carry extra trailing zeros, while a whole number may
    # not, or `120` would match inside `1200 psi`
    head = r'(?<![\d.])' + re.escape(num)
    head += r'(?:0*)' if '.' in num else r'(?:\.0+)?'
    alt = UNIT_ALT.get(v['unit'])
    if not alt:
        return head + r'\s*[A-Za-z°µμ]{1,8}'
    return head + r'\s*(?:' + alt + r')'


def check(text, vals):
    found, absent = [], []
    for v in vals:
        m = re.search(pattern(v), text)
        rec = dict(v)
        if m:
            s = max(0, m.start() - 40)
            rec['context'] = text[s:m.end() + 40].strip()
            found.append(rec)
        else:
            absent.append(rec)
    return found, absent


def corpus():
    """(stem, kind, text) for every cached document the index sees - built once."""
    stems = {}
    for stem, kind, fp in T.all_paths():
        if fp.lower().endswith('.txt'):
            stems.setdefault(stem, set()).add(kind)
    docs = []
    for stem, kinds in sorted(stems.items()):
        for kind in sorted(kinds):
            txt = T.read_texts(stem, kind)
            if txt:
                docs.append((stem, kind, squash(txt)))
    return docs


# Characterisation numbers, not recipe numbers. `--hunt` asks which document in
# the corpus prints *this row's* values, and the top hits it first showed on
# 2026-10-31 were documents sharing nothing with the row but its lattice: a
# `cell.alpha` of 6 significant digits and a `pxrd.two_theta` of 24.5 are the
# easiest coincidences to hit in a text full of numbers, and a 13-value row was
# ranking 6/13 on cell parameters alone. Temperature, time, solvent, catalyst and
# monomer amounts are what a paper prints when it makes a material, so those are
# the witnesses that can point at a different document - and dropping the others
# also cuts the scan, since a bare `24.5` no longer pulls every diffractogram
# into the exact per-value test.
CHARACTERISATION = ('cell.', 'pxrd.')


def is_recipe(v):
    return not str(v['field']).startswith(CHARACTERISATION)


def _number_pre(vals):
    """One alternation of the row's bare numbers, as a pre-screen for --hunt.

    `check` asks each value's pattern against the whole document, so a hunt over
    79 rows and ~2600 cached documents was 79 full-corpus regex passes and had
    been running 40 minutes without writing anything. Every `pattern(v)` starts
    with its number, so a document that does not even contain the digits cannot
    print the value - one substring scan says that, and the exact per-value test
    then runs only on the documents that survive. It changes no verdict: it can
    only discard a document the real test was going to reject.
    """
    nums = sorted({v['number'] for v in vals}, key=len, reverse=True)
    return re.compile('|'.join(re.escape(n) for n in nums)) if nums else None


def hunt(vals, docs, limit, cited_stem=None):
    """Which documents in the corpus print this row's *recipe* numbers?

    The cited document is always reported, even when it does not make the top N.
    Truncating first and comparing afterwards makes a cited document that ranks
    7th read as one that prints nothing, which is the exact mistake `hunt_triage.py`
    was written to tell apart - it would call a weakly-printing source paper a
    `wrong-paper-lead` on the strength of a list it was never on.
    """
    recipe = [v for v in vals if is_recipe(v)]
    if not recipe:
        return []
    scores = []
    pre = _number_pre(recipe)
    for stem, kind, text in docs:
        if pre and not pre.search(text):
            continue
        found, absent = check(text, recipe)
        if not found:
            continue
        scores.append({'doi_stem': stem, 'kind': kind, 'found': len(found),
                       'of': len(recipe), 'fields': [f['field'] for f in found][:8],
                       # the sentence, not just the tally: a lead a person has to
                       # re-open three files to confirm is a lead that does not get
                       # confirmed, and `check` already cut this window
                       'sample': [f['context'][:220] for f in found[:2]]})
    scores.sort(key=lambda s: (-s['found'], s['doi_stem']))
    top = scores[:limit]
    if cited_stem:
        shown = {(s['doi_stem'], s['kind']) for s in top}
        for s in scores:
            if s['doi_stem'] == cited_stem:
                if (s['doi_stem'], s['kind']) not in shown:
                    top.append(s)
                    shown.add((s['doi_stem'], s['kind']))
                s['cited'] = True
    return top


def load_jobs(path):
    jobs = json.load(open(path, encoding='utf-8'))
    if isinstance(jobs, dict):
        jobs = jobs.get('jobs', [])
    out = []
    for j in jobs:
        doi = j.get('doi') or j.get('paper_doi')
        idx = j.get('idx')
        if doi is not None and idx is not None:
            out.append((int(idx), doi, j.get('kind') or 'both'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rows', default='', help='row indices, comma separated')
    ap.add_argument('--jobs', default='', help='a queue file: use its idx + doi pairs')
    ap.add_argument('--verified', action='store_true',
                    help='every row the database already carries a DOI for - the '
                         'census of how much of what a written row stores the cited '
                         'document actually prints')
    ap.add_argument('--doi', action='append', default=[],
                    help='candidate document to ask (repeatable, with --rows)')
    ap.add_argument('--kind', default='both', choices=['main', 'si', 'both'])
    ap.add_argument('--hunt', type=int, default=0, metavar='N',
                    help='also rank the whole corpus by how many of the row RECIPE '
                         'values (temperature/time/solvent/catalyst/monomer - not '
                         'cell or pxrd digits) each document prints, and show the top N')
    ap.add_argument('--min', type=float, default=0.5,
                    help='below this share of values present, a row is a mismatch')
    ap.add_argument('--show', type=int, default=15, metavar='N',
                    help='in --verified mode, list the N worst rows')
    ap.add_argument('--db', default=os.path.join(DATA, 'cof_data_smiles_dois.json'))
    ap.add_argument('--out', default='')
    ap.add_argument('--emit-queue', default='', metavar='PATH',
                    help='with --jobs: write that queue minus the jobs whose document '
                         'does not print this row\'s numbers, so a reader-approved '
                         'queue can be trimmed by this fourth criterion without '
                         'anyone editing the JSON by hand. A measure that cannot '
                         'gate the write is only a report.')
    ap.add_argument('--emit-sv-mismatch', default='', metavar='PATH',
                    help='write the rows that are already synthesis-verified, have '
                         'SI text on disk, and score below --min - the queue a '
                         '--hunt pass turns into "wrong paper" versus '
                         '"one row, two papers"')
    args = ap.parse_args()

    rows = json.load(open(args.db, encoding='utf-8'))
    if args.verified:
        pairs = [(i, r.get('paper_doi'), args.kind) for i, r in enumerate(rows)
                 if r.get('paper_doi')]
    elif args.jobs:
        pairs = load_jobs(args.jobs)
    else:
        pairs = [(int(i), d, args.kind) for i in args.rows.split(',') if i.strip()
                 for d in (args.doi or [None])]
    if not pairs:
        print('nothing to check: pass --rows with --doi, --jobs, or --verified')
        sys.exit(2)

    docs = corpus() if args.hunt else []
    if args.hunt:
        print('corpus for --hunt: %d cached documents read through textindex'
              % len(docs))

    out = []
    mismatch = 0
    quiet = len(pairs) > 20
    # `--rows N --hunt K` without a candidate is the usage this file's own docstring
    # advertises, and it is what a row with no DOI yet needs: there is no cited
    # document to disagree with, only a corpus to rank. It used to fall into the
    # `no candidate DOI given` skip below and then print `verdict_condition:
    # supported` over an empty report - a green verdict for zero rows measured.
    hunt_only = bool(args.hunt) and not any(d for _i, d, _k in pairs)
    cache = {}
    for n, (idx, doi, kind) in enumerate(pairs, 1):
        if args.hunt and quiet and n % 10 == 1:
            # A hunt over the whole corpus is the slow mode, and on 2026-10-31 one
            # ran 40 minutes printing nothing at all, which is indistinguishable
            # from a crash - so the row counter is the difference.
            print('  hunt %d/%d rows' % (n, len(pairs)), flush=True)
        if not (0 <= idx < len(rows)):
            print('  row %s: not in the database' % idx)
            continue
        if not doi and not hunt_only:
            print('  row %d: no candidate DOI given' % idx)
            continue
        vals = values(rows[idx])
        if hunt_only:
            rec = {'idx': idx, 'cof_name': rows[idx].get('cof_name'), 'doi': None,
                   'values': len(vals), 'present': 0, 'share': None,
                   'paper_match': rows[idx].get('paper_match'),
                   'verdict': 'hunt-only', 'absent': [], 'present_fields': [],
                   'corpus_top': hunt(vals, docs, args.hunt)}
            out.append(rec)
            if not quiet:
                print('\nrow %d (%s) <- no candidate DOI | %d recipe values'
                      % (idx, rec['cof_name'], sum(1 for v in vals if is_recipe(v))))
                for h in rec['corpus_top']:
                    print('    WHO PRINTS THEM  %-34s %-5s %d/%d'
                          % (h['doi_stem'], h['kind'], h['found'], h['of']))
            continue
        key = (doi, kind)
        if key not in cache:
            kinds = [T.MAIN, T.SI] if kind == 'both' else [
                T.MAIN if kind == 'main' else T.SI]
            # one document is cited by many rows; reading its cache once is the
            # difference between a census that runs and one that pages the disk
            cache[key] = squash(' '.join(T.read_texts(doi, k) for k in kinds))
        text = cache[key]
        found, absent = check(text, vals)
        share = (len(found) / len(vals)) if vals else 0.0
        bad = bool(vals) and share < args.min
        mismatch += 1 if bad else 0
        rec = {'idx': idx, 'cof_name': rows[idx].get('cof_name'), 'doi': doi,
               'values': len(vals), 'present': len(found), 'share': round(share, 3),
               'paper_match': rows[idx].get('paper_match'),
               'verdict': 'condition-mismatch' if bad else 'condition-support',
               'absent': [{'field': a['field'], 'raw': a['raw']} for a in absent],
               'present_fields': [f['field'] for f in found]}
        if args.hunt:
            rec['corpus_top'] = hunt(vals, docs, args.hunt,
                                     cited_stem=(doi or '').replace('/', '_'))
        out.append(rec)
        if quiet:
            continue
        print('\nrow %d (%s) <- %s' % (idx, rec['cof_name'], doi))
        print('  values %d | present %d | absent %d | share %.2f -> %s'
              % (len(vals), len(found), len(absent), share, rec['verdict']))
        for a in absent[:12]:
            print('    ABSENT  %-28s %s' % (a['field'], a['raw']))
        if args.hunt:
            for h in rec['corpus_top']:
                print('    WHO PRINTS THEM  %-34s %-5s %d/%d%s'
                      % (h['doi_stem'], h['kind'], h['found'], h['of'],
                         '   <- the cited document' if h.get('cited') else ''))

    if quiet and not hunt_only:
        # a census prints its shape, not eight hundred rows: how the shares are
        # distributed, and the worst few by name so a person can open them
        bands = {'0.00 (nothing printed)': 0, '< 0.25': 0, '0.25 - 0.49': 0,
                 '0.50 - 0.74': 0, '>= 0.75': 0, 'no values stored': 0}
        for r in out:
            if not r['values']:
                bands['no values stored'] += 1
            elif r['share'] == 0:
                bands['0.00 (nothing printed)'] += 1
            elif r['share'] < 0.25:
                bands['< 0.25'] += 1
            elif r['share'] < 0.5:
                bands['0.25 - 0.49'] += 1
            elif r['share'] < 0.75:
                bands['0.50 - 0.74'] += 1
            else:
                bands['>= 0.75'] += 1
        print('condition census over %d cited rows:' % len(out))
        for band, n in bands.items():
            print('  %-24s %4d' % (band, n))
        # `synthesis-verified` is what the three gates already certify, so a row in
        # that tier scoring 0.10 is the finding; `abstract`/`title` rows are known
        # to be weaker and are reported beside it rather than mixed into one number
        by_tier = {}
        for r in out:
            if not r['values']:
                continue
            t = r['paper_match'] or 'none'
            tier = by_tier.setdefault(t, {'rows': 0, 'below': 0, 'sum': 0.0})
            tier['rows'] += 1
            tier['sum'] += r['share']
            tier['below'] += 1 if r['share'] < args.min else 0
        for t in sorted(by_tier, key=lambda k: -by_tier[k]['rows']):
            v = by_tier[t]
            print('  tier %-18s %4d rows | mean share %.2f | %d below %.2f'
                  % (t, v['rows'], v['sum'] / v['rows'], v['below'], args.min))
        # A share below the line is only interesting once it is separated from its
        # two benign causes. If the index holds no cached SI text for the DOI the row
        # cites, the numbers may well be in an SI nobody landed (measured: the
        # ange.202015130 rows scoring 0/17 are on the manual sheet as "SI missing");
        # if it holds none for either kind, the quote itself came from a cache that is
        # gone, which is a durability bug rather than an audit finding.
        gap = {'no SI text cached': 0, 'no cached text at all': 0, 'SI text on disk': 0}
        sv_gap = dict(gap)
        for r in out:
            if not r['values'] or r['share'] >= args.min:
                continue
            has_main = bool(T.texts(r['doi'], T.MAIN))
            has_si = bool(T.texts(r['doi'], T.SI))
            if not has_main and not has_si:
                bucket = 'no cached text at all'
            elif not has_si:
                bucket = 'no SI text cached'
            else:
                bucket = 'SI text on disk'
            gap[bucket] += 1
            if r['paper_match'] == 'synthesis-verified':
                sv_gap[bucket] += 1
        print('  the %d rows below %.2f, split by what the corpus holds for them:'
              % (sum(1 for r in out if r['values'] and r['share'] < args.min),
                 args.min))
        for k in ('SI text on disk', 'no SI text cached', 'no cached text at all'):
            print('    %-22s %4d   (of which synthesis-verified %3d)'
                  % (k, gap[k], sv_gap[k]))
        worst = sorted((r for r in out if r['values']), key=lambda r: r['share'])
        for r in worst[:args.show]:
            print('  WORST  idx %-5s %-24s %-34s %2d/%-2d %.2f  %s'
                  % (r['idx'], (r['cof_name'] or '')[:24], r['doi'][:34],
                     r['present'], r['values'], r['share'], r['paper_match'] or ''))

    if args.emit_sv_mismatch:
        # The census's own work queue, and the subset the user asked to be split.
        # A row written as `synthesis-verified` whose cited document prints almost
        # none of the row's numbers has two benign-looking causes and one real one:
        # the SI nobody landed (excluded below, since these rows have SI text on
        # disk), the recipe sitting in the *article* rather than the SI, and the row
        # citing the wrong paper or merging two papers' recipes into one record.
        # Only a `--hunt` pass over exactly these indices separates them, and on
        # 2026-10-31 that pass was being assembled by hand from a printed list.
        sel = [r for r in out if r['doi'] and r['values'] and r['share'] < args.min
               and r['paper_match'] == 'synthesis-verified'
               and T.texts(r['doi'], T.SI)]
        json.dump(sel, open(args.emit_sv_mismatch, 'w', encoding='utf-8'),
                  indent=1, ensure_ascii=False)
        print('  wrote %s: %d row(s) already written as synthesis-verified, SI text '
              'on disk, document prints <%.2f of the stored values'
              % (args.emit_sv_mismatch, len(sel), args.min))

    report = args.out or os.path.join(
        DATA, '_condition_mismatch_%s.json' % time.strftime('%Y%m%d'))
    if not args.out and os.path.exists(report):
        # The default name is dated, not scoped to the run, so a two-row diagnostic
        # in the afternoon lands on the morning's gate-4 record and the queue that
        # record was evidence for has no file behind it. On 2026-10-31 a `--rows`
        # check did exactly that. A named `--out` is the operator choosing to
        # replace a file; the default is not.
        report = report.replace('.json', '__%s.json' % time.strftime('%H%M%S'))
    json.dump(out, open(report, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    if hunt_only:
        ranked = [r for r in out if r['corpus_top']]
        half = [r for r in ranked
                if r['corpus_top'][0]['found'] * 2 >= r['corpus_top'][0]['of']]
        print('\nrecipe hunt: %d rows with no candidate DOI, %d cached documents ranked'
              % (len(out), len(docs)))
        print('  any document prints a recipe value : %d rows' % len(ranked))
        print('  best document prints >= half       : %d rows' % len(half))
        for r in half[:args.show]:
            h = r['corpus_top'][0]
            print('    LEAD  idx %-5s %-28s %-34s %-5s %d/%d'
                  % (r['idx'], (r['cof_name'] or '')[:28], h['doi_stem'], h['kind'],
                     h['found'], h['of']))
        print('  verdict_hunt: %s' % ('leads' if half else 'no-lead'))
        print('wrote %s' % report)
        # a lead is not a write: the row still has to pass gate 1's name test, gate 2
        # and gate 3, and a hunt that ranked nothing measured nothing
        sys.exit(0 if out else 2)
    print('\ncondition check: %d row/document pairs, %d below --min %.2f'
          % (len(out), mismatch, args.min))
    print('  verdict_condition: %s' % ('mismatch' if mismatch else 'supported'))
    print('wrote %s' % report)
    if args.emit_queue:
        if not args.jobs:
            sys.exit('--emit-queue needs --jobs: there is no queue to trim')
        bad = {(r['idx'], r['doi']) for r in out if r['verdict'] == 'condition-mismatch'}
        jobs = json.load(open(args.jobs, encoding='utf-8'))
        if isinstance(jobs, dict):
            jobs = jobs.get('jobs', [])
        keep = [j for j in jobs
                if (int(j['idx']), j.get('doi') or j.get('paper_doi')) not in bad]
        json.dump(keep, open(args.emit_queue, 'w', encoding='utf-8'),
                  indent=1, ensure_ascii=False)
        print('  kept %d of %d jobs -> %s' % (len(keep), len(jobs), args.emit_queue))
        for j in jobs:
            if (int(j['idx']), j.get('doi') or j.get('paper_doi')) in bad:
                print('    dropped [%d] %s %s' % (j['idx'], j.get('doi'),
                                                  (j.get('quote') or '')[:60]))
        print('  verdict_queue_kept: %d of %d' % (len(keep), len(jobs)))
    sys.exit(1 if mismatch else 0)


if __name__ == '__main__':
    main()
