# -*- coding: utf-8 -*-
"""Which of the rows that carry no DOI at all are made by a paper we already hold.

The 1672 rows without `paper_doi` have never been matched to a document; they hold
a name, monomers, conditions and PXRD, and nothing else. Before queueing 1600
downloads, ask the cheap question first: is the material's own name present in one
of the ~800 DOIs whose text is already cached, and is it present *as something the
paper made*?

That second half is the whole point, and it is why this is not a grep. A name
occurring in a text means one of four things, and only the first two are leads:

  heading        `Synthesis of X and Y.` / `Under optimal conditions for X ...`
  product-clause `... to give X`, `X was obtained`, `yielded X`
  ingredient     `was added 100 mg of X`      - the paper *uses* X
  mention        a figure caption, a discussion, a comparison to someone else's X

`cut_si_jobs.py` already enforces exactly this distinction when packaging a quote
for one DOI; the same rule is applied here in reverse, from rows to the corpus. A
row whose name appears only as an ingredient or a mention is NOT evidence that this
paper made it - the standing rule is that an abstract sentence, a results paragraph
or a borrowed sample never earns a DOI.

Corroboration is scored on top of the role, because names collide: `COF-1` in one
paper is not `COF-1` in another. A candidate DOI is corroborated when the making
sentence also carries one of the row's own values - its temperature, its time, one
of its solvents, or one of its ligand abbreviations. That is a lead to chase with
`cut_si_jobs.py` and the three write gates, not a write in itself: nothing here
touches the database.

Two vetoes sit between a role and a lead, because a making sentence is not always
this paper talking about itself:

  cited-in-reference  the sentence lies at or after the document's reference
                      heading, or reads like a journal-year-volume citation
                      (`Chem. Commun. 2020, 132, 12260 - 12267 ... yielded sp2c-COF
                      quantitatively`). Someone else made it; the paper is quoting.
                      Same rule as write gate 2, borrowed from that module rather
                      than re-spelled, and it is what turned a name-match over the
                      reference list into a false lead here as well.
  defer               `synthesized according to the previously reported work`,
                      `following the literature procedure`. The material is made
                      but the recipe is not in this sentence, so the row's own
                      conditions cannot be corroborated against it.

    ROWS_FILE=... python 工作_si_main/scan_nodoi_corpus.py \
        --out 数据文件/_nodoi_corpus_scan_<date>.json
"""
import datetime
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import textindex as T                      # noqa: E402
import cut_si_jobs as CUT                  # noqa: E402  (role grammar, shared)
import verify_job_doi_identity as G        # noqa: E402  (reference-section veto, shared)
from audit_body_candidates import clean, DEFER  # noqa: E402

DB = os.environ.get('NODOI_DB') or os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
OUT = (sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv
       else os.path.join(ROOT, '数据文件', '_nodoi_corpus_scan.json'))
KIND_LABEL = {T.MAIN: 'main', T.SI: 'si'}

# `<journal> <year>, <volume>, <pages>` inside a sentence: the citation signature
# gate 2 looks for right before a DOI, read here as a property of the sentence,
# because the thing being quoted is a name rather than a DOI string.
CITED_SENT = re.compile(
    r'\b(?:1[5-9]|20)\d{2}\b[\s,()]{1,4}(?:vol\.?\s*)?[A-Za-z0-9.]{1,15}'
    r'[,\s]+(?:pp?\.\s*)?\d{2,6}(?:\s*[-–]\s*\d{2,6})?\b')

# Between the making verb and the name only an object may stand - a quantity, a
# colour, a yield. `matches well with the simulated PXRD pattern obtained by AA
# stacking model (Figure 1h) and Amorphous TAPT-PA` has a whole clause in there:
# `obtained` belongs to the pattern, not to the material, and cut_si_jobs does not
# need this test because a quote it cuts still passes two write gates, while a lead
# here goes straight to a person.
GAP_LIMIT = 60
GAP_BAD = re.compile(
    r'\b(?:by|which|that|shown|illustrat|Figure|Fig\.?|Table|Scheme|model|pattern|'
    r'simulated|experimental|calculated|according|described|similar|reported)\b', re.I)
# cut_si_jobs' MAKING list is past-tense only; a parenthetical `... (giving X)` and
# a present participle are the same product clause, and they are common in SI prose.
MAKING_EXTRA = re.compile(r'\b(?:giving|producing|forming|yielding|furnish(?:ed)?|'
                          r'provid(?:ed|es|ing))\b', re.I)
# `X was obtained by the condensation of A and B` - the material is the subject, so
# the verb sits after it. Same product claim, mirrored.
PASSIVE_AFTER = re.compile(r'^\s*(?:was|were)\s+(?:then\s+|finally\s+|successfully\s+)?'
                           r'(?:obtained|synthesized|synthesised|prepared|collected|'
                           r'isolated|produced|formed|yielded|fabricated|created)\b', re.I)
# `afforded two COFs named A and B` - the list member two steps down is still a
# product of the verb, and the naming word is what marks the list as products.
NAMED_BEFORE = re.compile(r'(?:named|termed|designated|denoted|referred to as|'
                          r'called|so-called|aka)\s*$', re.I)
# The passive only reads as "this material was made" while the name is still in
# subject position; `the turnover frequencies for CO production of FECO of
# TAPP(Co)-B18C6-COF were obtained` has a different subject, so the verb is not
# about making the COF at all.
PASSIVE_TAIL_LIMIT = 45
# Publisher download watermarks sit inside the extracted text and can carry both a
# name and a verb (`Downloaded from pubs.acs.org ... COF-X was obtained` is not a
# sentence the authors wrote); gate 2 treats the ACS stamp as an identity mark, but
# here it would be packaged as a synthesis quote.
BOILERPLATE = re.compile(r'(downloaded from|terms and conditions|onlinelibrary\.wiley|'
                         r'pubs\.acs\.org|check for (permissions|updates)|this article is '
                         r'protected|artificial intelligence|view online|export date|'
                         r'copyright (line|statement)|supplementary information for)', re.I)


def makes(tail):
    """Does the tail end in a making verb that governs the name coming next?"""
    found = list(CUT.MAKING.finditer(tail)) + list(MAKING_EXTRA.finditer(tail))
    for m in found:
        gap = tail[m.end():]
        if len(gap) <= GAP_LIMIT and not GAP_BAD.search(gap):
            return True
    return False


def passive_making(sent, end, tail):
    return (len(tail) <= PASSIVE_TAIL_LIMIT
            and bool(PASSIVE_AFTER.match(sent[end:])))


def flex(name):
    """The row's name as it may be written: separators optional, never a piece of
    a longer material name (the same whole-token rule cut_si_jobs uses)."""
    parts = [re.escape(p) for p in re.split(r'[\s\-_]+', str(name).strip()) if p]
    body = r'[\s\-_]?' + r'[\s\-_]?'
    return re.compile(r'(?<![A-Za-z0-9@_-])' + body.join(parts) + r'(?![A-Za-z0-9@-])',
                      re.I)


def row_values(row):
    """The row's own condition values and ligand abbreviations, as regexes."""
    out = []
    cond = row.get('synthesis_conditions') or {}
    t = (cond.get('temperature') or {}) if isinstance(cond.get('temperature'), dict) else {}
    if t.get('value') is not None:
        v = ('%g' % float(t['value'])) if str(t.get('value')).replace('.', '', 1).isdigit() \
            else str(t.get('value'))
        out.append(('temperature', re.compile(re.escape(v) + r'\s*(?:°C|℃|oC)')))
    tm = cond.get('time') or {}
    if isinstance(tm, dict) and tm.get('value') is not None:
        unit = str(tm.get('unit') or '').lower()
        suf = r'(?:h|hours?)' if unit.startswith('h') else r'(?:d|days?|h|hours?)'
        out.append(('time', re.compile(re.escape(str(tm['value'])) + r'\s*' + suf)))
    for s in (cond.get('solvents') or []):
        nm = (s or {}).get('name')
        if nm and len(nm) >= 3:
            out.append(('solvent', re.compile(r'(?<![A-Za-z])' + re.escape(nm) + r'(?![A-Za-z])', re.I)))
    cat = cond.get('catalyst') or {}
    if isinstance(cat, dict) and cat.get('name') and len(str(cat['name'])) >= 3:
        out.append(('catalyst', re.compile(re.escape(str(cat['name'])), re.I)))
    for lg in (row.get('ligands') or []):
        nm = (lg or {}).get('name') or ''
        for ab in re.findall(r'\(([A-Za-z0-9][A-Za-z0-9\-]{1,15})\)', nm):
            out.append(('ligand', re.compile(r'(?<![A-Za-z0-9])' + re.escape(ab) + r'(?![A-Za-z0-9])')))
    return out


def role(sent, rx):
    """Heading / product-clause / ingredient / mention for one sentence."""
    m = rx.search(sent)
    if not m:
        return None
    kinds = []
    for m in rx.finditer(sent):
        i = m.start()
        if CUT.PRODUCT_HEAD.match(sent) and i <= (sent.find('.') if sent.find('.') > -1 else len(sent)):
            kinds.append('heading')
            continue
        tail = sent[:i]
        if makes(tail) or NAMED_BEFORE.search(tail) or passive_making(sent, m.end(), tail):
            kinds.append('product-clause')
            continue
        if CUT.AMOUNT_BEFORE.search(tail):
            kinds.append('ingredient')
            continue
        kinds.append('mention')
    best = ['heading', 'product-clause', 'ingredient', 'mention']
    return sorted(kinds, key=best.index)[0]


def best_text(stem, kind):
    paths = T.texts(stem, kind)
    if not paths:
        return ''
    return CUT.squash(clean(open(paths[0], encoding='utf-8', errors='ignore').read()))


def veto(sent, start, ref_start):
    """Why this sentence may not name a making, or None when it may."""
    if ref_start is not None and start >= ref_start:
        return 'cited-in-reference'
    if CITED_SENT.search(sent):
        return 'citation-tail'
    if BOILERPLATE.search(sent):
        return 'publisher-boilerplate'
    if DEFER.search(sent):
        return 'defer'
    return None


def doc_tokens(text):
    """alnum runs lowercased; also accepts the separator-free spelling as one token,
    so a paper that writes `TpPa1` still yields the row named `TpPa-1`."""
    return frozenset(t.lower() for t in re.findall(r'[A-Za-z0-9]{2,}', text))


def main():
    rows = json.load(open(DB, encoding='utf-8'))
    want = {i for i, r in enumerate(rows)
            if not (r.get('paper_doi') or '').strip() and r.get('cof_name')}
    todo = [(i, rows[i]) for i in sorted(want)]
    print('rows without a DOI:', len(todo), '| distinct names:',
          len({r['cof_name'] for _i, r in todo}))

    # per-row lookup data. `tokens` is the cheap prefilter (every alnum run of the
    # name must be in the document), `joined` catches the separator-free spelling
    # ("TpPa1" for "TpPa-1") the way name_join.py did in the 1022 round.
    info = {}
    for i, r in todo:
        nm = str(r['cof_name'])
        toks = [t.lower() for t in re.findall(r'[A-Za-z0-9]{2,}', nm)]
        if len(re.sub(r'[^0-9a-z]', '', nm.lower())) < 4:
            continue
        info[i] = {'name': nm, 'tokens': toks, 'joined': re.sub(r'[^0-9a-z]', '', nm.lower()),
                   'rx': None, 'vals': None}

    T.build(force=True)
    docs = sorted({(stem, kind) for (stem, kind) in T.build()})

    # Two passes. The first counts how many documents use each token, so a name can
    # be indexed by its *rarest* token instead of by "cof" - a corpus-wide scan that
    # keys on the common token checks every row against every paper, which is 1.3M
    # candidate tests for nothing.
    df = {}
    doc_cache = {}
    for stem, kind in docs:
        text = best_text(stem, kind)
        if len(text) < 200:
            continue
        doc_cache[(stem, kind)] = text
        for t in doc_tokens(text):
            df[t] = df.get(t, 0) + 1
    by_key = {}
    for i, d in info.items():
        key = min(d['tokens'] + [d['joined']], key=lambda t: df.get(t, 10 ** 9))
        by_key.setdefault(key, []).append(i)
    print('documents read:', len(doc_cache), '| name keys:', len(by_key))

    hits = {}
    mentions = {}
    row_veto = {}
    vetoed = {'cited-in-reference': 0, 'citation-tail': 0,
              'publisher-boilerplate': 0, 'defer': 0}
    scanned = 0
    for (stem, kind), text in doc_cache.items():
        scanned += 1
        dtoks = doc_tokens(text)
        cand = [i for k in dtoks for i in by_key.get(k, ())]
        cand = [i for i in set(cand)
                if info[i]['joined'] in dtoks or all(t in dtoks for t in info[i]['tokens'])]
        if not cand:
            continue
        sents = CUT.sentences(text)
        ref_start = G.ref_section_start(text)
        for i in cand:
            d = info[i]
            rx = d['rx'] or flex(d['name'])
            d['rx'] = rx
            clean_sents = []
            for a, _b, sent in sents:
                if not rx.search(sent):
                    continue
                why = veto(sent, a, ref_start)
                if why:
                    vetoed[why] += 1
                    per_veto = row_veto.setdefault(i, {})
                    per_veto[why] = per_veto.get(why, 0) + len(rx.findall(sent))
                    continue
                clean_sents.append((a, sent))
            occ = sum(len(rx.findall(s)) for _a, s in clean_sents)
            if not occ:
                continue
            vals = d['vals'] if d['vals'] is not None else row_values(rows[i])
            d['vals'] = vals
            best = None
            best_mention = None
            for a, sent in clean_sents:
                rl = role(sent, rx)
                rec = {'role': rl, 'occ': occ, 'kind': KIND_LABEL.get(kind, kind),
                       'stem': stem, 'at': a,
                       'unattributed': not stem.startswith('10.'),
                       'corrob': sorted({k for k, v in vals if v.search(sent)}),
                       'quote': sent[:400 if rl in ('heading', 'product-clause') else 300]}
                if rl in ('heading', 'product-clause'):
                    if best is None or len(rec['corrob']) > len(best['corrob']):
                        best = rec
                elif best_mention is None or len(rec['quote']) > len(best_mention['quote']):
                    # keep the mention with the most prose around it: it is the one
                    # a person can actually judge, and a mention is only ever a
                    # pointer to a paper to go and read, never a write
                    best_mention = rec
            per = hits.setdefault(i, {})
            if best is not None:
                cur = per.get(stem)
                if cur is None or len(best['corrob']) > len(cur['corrob']):
                    per[stem] = best
            if best_mention is not None:
                m = mentions.setdefault(i, {})
                cur = m.get(stem)
                if cur is None or len(best_mention['quote']) > len(cur['quote']):
                    m[stem] = best_mention
            if best is None:
                per.setdefault('__mention__', 0)
                per['__mention__'] += occ
                continue

    def made_dois(i):
        return {k: v for k, v in hits.get(i, {}).items()
                if k != '__mention__' and not v.get('unattributed')}

    def made_unattr(i):
        return {k: v for k, v in hits.get(i, {}).items()
                if isinstance(v, dict) and v.get('unattributed')}

    made = [i for i in hits if made_dois(i)]
    strong = [i for i in made if any(v['corrob'] for v in made_dois(i).values())]
    multi = [i for i in strong if len(made_dois(i)) > 1]
    unattr_only = [i for i in hits if not made_dois(i) and made_unattr(i)]

    def mention_dois(i):
        """Which documents mention this row without making it.

        A mention is never evidence that the paper synthesised the material - that
        is the whole reason these rows are still unsourced - but it is a pointer to
        a paper worth fetching and reading, so the queue builder takes the DOI from
        here and nothing does.
        """
        return {k: v for k, v in mentions.get(i, {}).items()
                if not v.get('unattributed')}

    mention_only = [i for i in hits if i not in made and i not in unattr_only]
    m_dois = {i for i in mention_only if mention_dois(i)}
    all_m_dois = {k for i in mention_only for k in mention_dois(i)}
    out = {
        # the wall-clock date of this run, not the date the rule was written: a
        # report stamped a day it was not measured on is how a stale count gets
        # read as a fresh one.
        'at': datetime.date.today().isoformat(),
        'db': DB,
        'rule': 'a DOI counts as a lead only where the name is the product of the '
                'sentence (procedure heading, making-verb before the name, or the '
                'name as the subject of "was obtained/synthesized") AND the sentence '
                'is not inside the reference list, not a journal-year-volume citation, '
                'not publisher download boilerplate and not a "according to the '
                'previously reported procedure" defer; caches whose stem is not a DOI '
                'are counted separately - they cannot hand a row a DOI',
        'rows_without_doi': len(todo),
        'documents_scanned': scanned,
        'caches_without_a_doi': len({k[0] for k in doc_cache if not k[0].startswith('10.')}),
        'making_sentences_thrown_away_by_the_veto': vetoed,
        'rows_with_a_making_hit': len(made),
        'rows_made_only_in_an_unattributed_cache': len(unattr_only),
        'rows_with_making_and_corroboration': len(strong),
        'rows_corroborated_by_2_plus_dois': len(multi),
        'rows_mentioned_only': len(mention_only),
        'rows_mentioned_only_with_a_doi': len(m_dois),
        'unique_mention_dois': len(all_m_dois),
        'rows_absent_from_the_corpus': len(todo) - len(set(hits) | set(row_veto)),
        'detail': [{'idx': i, 'cof_name': rows[i].get('cof_name'),
                    'status': ('corroborated' if i in strong else
                               'made-uncorroborated' if i in made else
                               'unattributed-cache' if i in unattr_only else
                               'vetoed-only' if i not in hits else 'mention-only'),
                    'dois': [made_dois(i)[k] for k in sorted(made_dois(i),
                           key=lambda k: -len(made_dois(i)[k]['corrob']))],
                    'unattributed': [made_unattr(i)[k] for k in sorted(made_unattr(i))],
                    'mentioned_in': [mention_dois(i)[k] for k in sorted(
                        mention_dois(i), key=lambda k: (-mentions[i][k]['occ'], k))],
                    'veto': dict(sorted(row_veto.get(i, {}).items())),
                    'mention_occurrences': hits.get(i, {}).get('__mention__', 0)}
                   for i in sorted(set(hits) | set(row_veto))],
    }
    json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('making sentences thrown away by the veto:',
          ' | '.join(f'{k}: {v}' for k, v in vetoed.items()))
    for k in ('rows_without_doi', 'documents_scanned', 'caches_without_a_doi',
              'rows_with_a_making_hit', 'rows_made_only_in_an_unattributed_cache',
              'rows_with_making_and_corroboration', 'rows_corroborated_by_2_plus_dois',
              'rows_mentioned_only', 'rows_mentioned_only_with_a_doi',
              'unique_mention_dois', 'rows_absent_from_the_corpus'):
        print(f'{k}: {out[k]}')
    print('wrote', OUT)


if __name__ == '__main__':
    # no argparse here, and this script scans 1400+ documents and then overwrites
    # OUT - so "--help" used to be a full run, not a question. Answer it first.
    if any(a in ('-h', '--help') for a in sys.argv[1:]):
        sys.stdout.write(__doc__.rstrip() + '\n')
        sys.exit(0)
    main()
