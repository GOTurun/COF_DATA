# -*- coding: utf-8 -*-
r"""Cut the paragraph that *makes* each row's material, and refuse one that only uses it.

Why this exists: `si_probe.py` scores a row by "its name plus its conditions in
one paragraph", and a two-step paper breaks that. In `10.1021/jacs.0c05970`'s SI
the procedure is

    Synthesis of GS-COF-1-COOH and GS-COF-2-COOH. To a solution of 3 mL concentrated
    H2SO4, 3 mL H2O and 1 mL glacial acetic acid was added 100 mg of GS-COF-1 or -2.
    The suspension was stirred at 105 °C for 48 h. ... to give GS-COF-1-COOH and
    GS-COF-2-COOH.

    Synthesis of H3PO4@GS-COF-1-COOH and H3PO4@GS-COF-2-COOH. To a 50 mL one-neck
    flask containing 25 mL of 12 M H3PO4 was added 100 mg of GS-COF-1-COOH or
    GS-COF-2-COOH. The suspension was stirred at 60 °C for 4 h. ...

Read loosely, the second block is excellent evidence for a row named
`GS-COF-1-COOH`: an amount, a temperature, a time, the name. But that row is the
**starting material** of it. Writing its conditions into `GS-COF-1-COOH` would be
the forbidden move - a later step's recipe pasted onto an earlier material - which
is why the four rows this batch wants to write could not be taken from the probe's
own quote and needed a step-aware cut.

The rule: a quote may only carry a row when the material is *made* in it. A name
counts as a product only when it sits

  1. in a procedure heading that names it (`Synthesis of X and Y.`, `Under optimal
     conditions for X synthesis, ...`), or
  2. after a making-verb (`to give`, `to produce`, `yielded`, `afforded`,
     `was dried to produce`).

Anywhere else - `was added 100 mg of X`, a figure caption, a characterisation
sentence - it is an ingredient or a mention, and the row is reported instead of
packaged.

A name is matched as a whole token, never as a piece of a longer one: `GS-COF-1` is
not a mention inside `GS-COF-1-COOH`, and `GS-COF-1-COOH` is not a mention inside
`H3PO4@GS-COF-1-COOH`. Those are adjacent steps, not this material.

One heading may legitimately serve several rows - when the paper makes two
materials in one operation both rows get the same quote and the same conditions
(the standing rule is "配方确实相同就各自写入这几条记录"), so nothing here
de-duplicates by paragraph. It de-duplicates nothing at all: it prints which rows
share a cut, and lets the reviewer see it.

    ROWS=878,879,2782,2783,2784,2785 DOI=10.1021/jacs.0c05970 SRC=si \
      python 工作_si_main/cut_si_jobs.py --out 数据文件/_audit_si_jobs_<tag>.json

Everything it rejects is printed with the reason and belongs on the human list -
that is where a `fix` verdict should end up. The jobs it writes still have to pass
gate 1 (`apply_body_audit.py`: verbatim, coverage >= 0.8, name in quote) and gate 2
(`verify_job_doi_identity.py`); this script is a cutter, not a gate.
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
from audit_body_candidates import clean, BANNER   # the typographic normalisation gate 1 uses
import textindex as T                     # noqa: E402

DOI = os.environ.get('DOI') or os.environ.get('SI_DOI')
SRC = (os.environ.get('SRC') or 'si').strip().lower()
ROWS = [int(x) for x in re.split(r'[,\s]+', os.environ.get('ROWS', '')) if x.strip()]
OUT = (sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv
       else os.path.join(ROOT, '数据文件', '_audit_si_jobs_cut.json'))
DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
MIN_QUOTE = int(os.environ.get('MIN_QUOTE', '120'))

# A sentence ends at punctuation followed by a capital/paren: "16.6 mg" is not a
# sentence boundary, and "Figure S14. FT-IR spectra..." is one.
BOUND = re.compile(r'(?<=[.!?])\s+(?=[A-Z(\d])')
HEAD_WORDS = (r'(?:\d+[.)]?\s*)?(Synthes(?:is|izing)|Preparation|Fabrication|'
              r'General procedure|Typical procedure|Under optimal conditions for)')
HEADING = re.compile(r'^\s*' + HEAD_WORDS, re.I)
# A section title has no period, so BOUND never fires on it and the recipe heading
# that follows lands mid-sentence: `Experimental Methods Synthesis of X A pyrex
# tube was charged with …` (main() squashes the text, so the line break that made
# it look like a heading is already gone). HEADING.match then misses it and the
# cutter reports the material as "appears only as mention - a procedure uses this
# material, none makes it", while the sibling heading that happened to open its
# own sentence is seen. Found 2026-10-31 on 10.31635/ccschem.024.202404867 row
# 2194 (NiSN3Por-PDAN-COF refused, NiN4Por-PDAN-COF accepted, same document).
# Sized by cut_heading_glue.py: 1378 of 4356 cached texts, 2771 headings, 50
# no-DOI rows named by one. Splitting needs a cue that survives squash, so this
# one is case-sensitive and requires `of`: prose says "the synthesis of", a
# heading says "Synthesis of".
HEAD_BOUND = re.compile(r'\s+(?=(?:\d+[.)]\s*)?(?:Synthesis|Synthesizing|Preparation|'
                        r'Fabrication)\s+of\s)')
PRODUCT_HEAD = re.compile(r'^\s*(?:\d+[.)]?\s*)?(Synthes(?:is|izing) of|Preparation of|'
                          r'Fabrication of|Under optimal conditions for)', re.I)
MAKING = re.compile(r'\b(?:to give|to afford|to produce|yielded|afforded|obtained|'
                    r'was dried(?:\s+to produce)?|dried under high vaccum to give|'
                    r'resulted in)\b', re.I)
# a sentence still belongs to the procedure while it carries quantities or work-up
PROCEDURAL = re.compile(r'\d|°C|stirred|sealed|heated|cooled|diluted|filtered|filtration|'
                        r'centrifugation|washed|dried|Soxhlet|vacuum|vortexed|sonicated|'
                        r'transferred|reflux|charged with', re.I)
NOT_PROCEDURAL = re.compile(r'^\s*(?:Figure|Table|Scheme|Equation|Methods?\b|'
                            r'General (?:methods|information)|Computational|'
                            r'Calculation|The \(a\)|Supporting Information)', re.I)
AMOUNT_BEFORE = re.compile(r'(?:\b(?:mg|mmol|μl|µl|mL|ml|g|equiv|M)\b[^.]{0,40}?\bof\s+)$')
# The mirrored passive (`X was prepared by the condensation of A and B`): the name
# is still the subject of a making verb, so the sentence *makes* X. Kept narrow on
# purpose - the verb must follow the name with nothing but an auxiliary and an
# adverb between them; `the turnover frequencies of X were obtained` has the name
# as object of the preposition and is a measurement, not a making.
MIRROR_AFTER = re.compile(r'^\s*(?:was|were|is|are|has been|have been)\s+'
                          r'(?:[\w-]+ly\s+)?(?:prepared|synthesi[sz]ed|obtained|'
                          r'constructed|produced|fabricated|made|formed|generated)\b', re.I)
# The bare heading (`TPB-TP-COF (1): A Pyrex tube … was charged with`,
# `T-COF 3. In a 20-cm-long Pyrex glass tube …`): a procedure block that names its
# product without the words "Synthesis of". It only counts when the name opens the
# sentence, is followed by a colon/period, and the rest of the sentence is procedural.
BARE_AFTER = re.compile(r'^\s*(?:\([^)]{0,30}\))?\s*[:.]\s')

# A layout extractor does not know that `Fig. 1.` opens a new block: it splits the
# sentence at the period after the number and glues the caption's own leader onto
# the tail of the recipe before it. Measured 2026-10-30, read back by an audit agent
# before the write: `... washed with tetrahydrofuran (THF, 3 × Fig.` was offered as
# the verbatim quote for row 2371. A caption leader is never part of a procedure, so
# the run stops before one and a leader stranded at the tail is cut off.
CAPTION_START = re.compile(r'^\s*(?:Fig|Figure|Scheme|Table|Chart|Tab)\.?\s*[A-Za-z0-9]')
# A caption's own enumeration is a block start too. Measured 2026-10-31 on row 645:
# the recipe sentence ended `... heated at 120 °C for 3 days by Figure 1.` and the
# next sentence opened `(a) Synthetic scheme of Tx-COF-2 ...`. `Figure 1.` was glued
# to the recipe, so CAPTION_START never saw it, and `(a)`, `(b)`, `(c)` ... each
# passed the procedural test (they contain "calculated", "showing"), so the run ran
# through eight panel captions and stopped only at the extractor's character limit,
# mid-word. One panel of a caption is not a recipe.
SUBCAPTION = re.compile(r'^\s*[\(\[]\s*(?:[a-z]|\d{1,3}[a-z]?)[\)\]]\.?\s')
# The bracket counts: an in-text pointer is `(Fig. 1a)`, so a quote that ends with
# `... Ni(OAc)2 (Fig.` lost its figure reference to the splitter and still has a
# balanced `(Ni(OAc)2)` in it. Removing the leader alone would leave a dangling `(`,
# which is why the opener goes with it. The identifier after the leader is part of
# the same leader: `... for 3 days by Figure 1.` leaks the caption's number, not the
# recipe's, so the strip reaches to the number too.
CAPTION_TAIL = re.compile(r'\s*(?:\b(?:by|as|in|of|and|with|see|from|to)\b)?\s*'
                          r'[\(\[{]?\s*(?:Fig|Figure|Scheme|Table|Chart|Tab)\.?[ \t]*'
                          r'(?:[A-Za-z]?\d+[a-z]?(?:[,-]\d+[a-z]?)?)?\.?\s*[\)\]]?\.?\s*$')

# Only a publisher's download stamp, an "S-14" page tag and a section number may sit
# between the start of a sentence and its product heading. Prose may not, or "the
# synthesis of X was reported by Smith" would become a making of X.
AFTER_BANNER = re.compile(r'\s*(?:S-?\d+\s*)?(?:\d+(?:\.\d+)*\s*)?'
                          r'(Synthes(?:is|izing) of|Preparation of|Fabrication of|'
                          r'Under optimal conditions for)', re.I)


def head_span(sent):
    r"""(start, end) of this sentence's product heading, or None.

    `end` is the first period at or after the heading - where the recipe's own
    prose begins. A name inside the span is the product the heading names; a name
    after it is prose. Searched from the heading and not from 0 because ACS glues
    its guest-download stamp, full stops and all, into the same sentence:
    "Downloaded from pubs.acs.org/... by guest on 26 October 2026 S-14 2.5
    Synthesis of COF-TpU and COF-TpTU Synthesis of COF-TpU." Anchoring the test at
    `^\s*` saw a banner, called every name in that sentence a plain mention, and
    refused a recipe that is in the document in full.
    """
    at = 0 if PRODUCT_HEAD.match(sent) else None
    if at is None:
        for m in BANNER.finditer(sent):
            h = AFTER_BANNER.match(sent, m.end())
            if h:
                at = h.start(1)
                break
    if at is None:
        return None
    stop = sent.find('.', at)
    return (at, len(sent) if stop < 0 else stop)


def squash(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def name_re(name):
    """The material as its own token, never as a piece of a longer one."""
    return re.compile(r'(?<![A-Za-z0-9@_-])' + re.escape(name) + r'(?![A-Za-z0-9@-])')


def sentences(text):
    """[(start, end, sentence)] over the squashed text, so a cut is a real substring."""
    bnds = [(m.start(), m.end()) for m in BOUND.finditer(text)]
    bnds += [(m.start(), m.end()) for m in HEAD_BOUND.finditer(text)]
    bnds.sort()
    out, pos = [], 0
    for s, e in bnds:
        if s < pos:
            continue
        out.append((pos, s, text[pos:s].strip()))
        pos = e
    if pos < len(text):
        out.append((pos, len(text), text[pos:].strip()))
    return [(s, e, t) for s, e, t in out if t]


def first_caption(text):
    """(start, sentence) of the first caption block *inside* a quote, or (None, '').

    One place decides what a caption looks like, because both the cutter and the
    packer have to refuse the same thing.
    """
    for (s, _e, t) in sentences(text)[1:]:
        if CAPTION_START.match(t) or SUBCAPTION.match(t):
            return s, t
    return None, ''


def trim_caption_leak(text):
    """End a quote where a caption block starts inside it, or (quote, False).

    The run-stop in `main()` keeps the cutter's own cuts clean, but a quote can
    reach a queue from the evidence scorer, which windows around the matched
    sentence and knows nothing about captions. Measured 2026-10-31 on row 645: the
    recipe ended "... heated at 120 °C for 3 days", the extractor glued "by Figure
    1." onto it, and eight panel captions followed to the end of the window, cut
    mid-word at "presence of var". The row would have been written with that as its
    verbatim synthesis evidence.

    The cut is a prefix, so it stays verbatim. A head shorter than MIN_QUOTE is not
    a recipe, so the text comes back unchanged and `leaked` says the caller must
    hold the row rather than ship either version.
    """
    at, _cap = first_caption(text)
    if at is None:
        tail = CAPTION_TAIL.sub('', text).rstrip()
        return (tail, True) if tail and tail != text else (text, False)
    head = CAPTION_TAIL.sub('', text[:at]).rstrip()
    if len(head) < MIN_QUOTE:
        return text, True
    return head, True


def roles(sent, name):
    """Where this sentence mentions the material: heading / product / ingredient."""
    r = name_re(name)
    found = list(r.finditer(sent))
    if not found:
        return []
    is_head = head_span(sent)
    kinds = []
    for m in found:
        i = m.start()
        if is_head and is_head[0] <= i <= is_head[1]:
            kinds.append('heading')
            continue
        tail = sent[:i]
        rest = sent[m.end():]
        if MAKING.search(tail):
            kinds.append('product-clause')
            continue
        if MIRROR_AFTER.match(rest):
            # X was prepared by ... - the name is the subject of the making verb
            kinds.append('mirrored-passive')
            continue
        if not tail.strip() and BARE_AFTER.match(rest) and PROCEDURAL.search(sent):
            # X: <procedure> - a block heading that names its product without
            # "Synthesis of"; only when nothing precedes the name in the sentence
            kinds.append('bare-heading')
            continue
        if AMOUNT_BEFORE.search(tail):
            kinds.append('ingredient')
            continue
        kinds.append('mention')
    return kinds


def main():
    if not DOI or not ROWS:
        sys.exit('set DOI= and ROWS=')
    rows = json.load(open(DB, encoding='utf-8'))
    stem = DOI.replace('/', '_')
    kind = T.SI if SRC == 'si' else T.MAIN
    files = T.texts(stem, kind)
    if not files:
        sys.exit(f'no {SRC} cache indexed for {DOI} - is the batch folder registered '
                 'in textindex.FOLDERS?')
    # Read the caches in the index's own priority order (`mu` > `docx` > `layout`)
    # and take the first one that can *make* a row. Longest-wins is wrong here:
    # on 10.1021/jacs.9b06219 the `layout` dump is the longest and reads
    # "the longer conjugated 18 3 tested by drop-casting ... backbone of g-C18N3-COF
    # leads to higher efficiency", while the `mu` dump of the same article has
    # "the target COF g-C18N3-COF was prepared by the reaction of TMTA" - two
    # columns interleaved are not more evidence, they are a broken sentence.
    order = []
    for path in files:
        t = squash(clean(open(path, encoding='utf-8', errors='ignore').read()))
        order.append((os.path.basename(path), t))
    want = [(r.get('cof_name') or '').split(' (')[0].strip() for r in
            (rows[i] for i in ROWS)]
    makers_in = lambda t: sum(1 for n in want if n and any(
        k in roles(sent, n) for _s, _e, sent in sentences(t)
        for k in ('heading', 'product-clause', 'mirrored-passive', 'bare-heading')))
    cache_name, text = order[0]
    best = makers_in(text)
    for name_, t in order[1:]:
        got = makers_in(t)
        if got > best:
            text, cache_name, best = t, name_, got
    sents = sentences(text)
    heads = [(s, e, t) for s, e, t in sents if HEADING.match(t)]
    print(f'{DOI} {SRC}: {len(text)} chars from {cache_name}; '
          f'{len(sents)} sentences, {len(heads)} procedure headings')

    jobs, rejected, shared = [], [], {}
    for idx in ROWS:
        r = rows[idx]
        name = (r.get('cof_name') or '').split(' (')[0].strip()
        mentions = [(s, e, t, roles(t, name)) for s, e, t in sents if roles(t, name)]
        # A heading that is *only* the name - `T-COF 3.` - is its own sentence
        # because the next one starts with a capital, so the roles() test above
        # cannot see the procedure it introduces. It counts when the sentence
        # right after it is procedural: the name still heads the block.
        lone = [k for k, (s, e, t) in enumerate(sents)
                if re.fullmatch(re.escape(name) + r'\s*[:.]?', t.strip())
                and k + 1 < len(sents)
                and not NOT_PROCEDURAL.match(sents[k + 1][2])
                and PROCEDURAL.search(sents[k + 1][2])]
        if lone:
            s, e, t = sents[lone[0]]
            mentions.append((s, e, t, ['bare-heading']))
        if not mentions:
            rejected.append((idx, name,
                             'this SI never names the material as its own token '
                             '(a longer or shorter name is a different step or a different material)'))
            continue
        MAKERS = ('heading', 'product-clause', 'mirrored-passive', 'bare-heading')
        makers = [m for m in mentions if any(k in MAKERS for k in m[3])]
        if not makers:
            kinds = sorted({k for _m in mentions for k in _m[3]})
            rejected.append((idx, name,
                             f'appears only as {" / ".join(kinds)} - a procedure uses this '
                             'material, none makes it; that quote belongs to the next step'))
            continue
        # prefer the maker whose block is actually the recipe. `heading` alone is
        # not enough: a Results-section sub-title (`Synthesis of NUS-14 and
        # NUS-15.`) matches HEADING, names the material, and is followed by prose,
        # so ranking headings first made the cutter ship a 31-char title instead
        # of the recipe it used to find (measured 2026-10-31, rows 603/646/647/
        # 1131). Run length decides; a heading wins only when the runs tie.
        def run_last(i):
            last = i
            for j in range(i + 1, len(sents)):
                s, e, t = sents[j]
                if HEADING.match(t) or CAPTION_START.match(t) or SUBCAPTION.match(t):
                    break
                if NOT_PROCEDURAL.match(t) or not PROCEDURAL.search(t):
                    break
                last = j
                if MAKING.search(t) and any(k in roles(t, name) for k in MAKERS):
                    break
            return last
        pos = {s: k for k, (s, e, t) in enumerate(sents)}
        makers.sort(key=lambda m: (sents[run_last(pos[m[0]])][1] - m[0],
                                   ('heading' in m[3]) or ('bare-heading' in m[3]),
                                   len(m[2])), reverse=True)
        start_s, start_e, start_t, _roles = makers[0]
        i = pos[start_s]
        last = run_last(i)
        raw_end = sents[last][1]
        quote = text[sents[i][0]:raw_end].strip()
        # a caption leader stranded at the tail, or a caption block that the
        # sentence window swallowed whole, belongs to the block after the recipe;
        # drop it and say so, rather than shipping the leak silently
        quote, caption_trimmed = trim_caption_leak(quote)
        if len(quote) < MIN_QUOTE:
            rejected.append((idx, name, f'the cut is only {len(quote)} chars'))
            continue
        if name_re(name).search(quote) is None:
            rejected.append((idx, name, 'the cut no longer contains the name'))
            continue
        shared.setdefault(quote, []).append(idx)
        jobs.append({'idx': idx, 'doi': DOI, 'src': SRC, 'quote': quote,
                     'caption_tail_trimmed': caption_trimmed,
                     'section': 'Supporting Information' if SRC == 'si' else 'body',
                     'name_role': makers[0][3][0],
                     'ingredient_mentions': sum(1 for m in mentions
                                                if 'ingredient' in m[3])})
    for idx, name, why in rejected:
        print(f'  [{idx}] {name}: REJECT - {why}')
    for job in sorted(jobs, key=lambda j: j['idx']):
        cut = shared[job['quote']]
        print(f"  [{job['idx']}] {rows[job['idx']].get('cof_name')}: {len(job['quote'])} chars "
              f"({job['name_role']}, {len(job['quote'].split('. '))} sentences)"
              + (f' - same procedure also serves {cut}' if len(cut) > 1 else ''))
    json.dump(jobs, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'jobs {len(jobs)}  rejected {len(rejected)}  distinct procedures {len(shared)} '
          f'-> {OUT}')


if __name__ == '__main__':
    # no argparse here, so `--help` was parsed as "no flags" and the script did
    # its real work - re-scanning, re-cutting, re-writing a queue - instead of
    # answering the question. Print the docstring and stop.
    if any(x in ('-h', '--help') for x in sys.argv[1:]):
        print(__doc__.rstrip())
        sys.exit(0)
    main()
