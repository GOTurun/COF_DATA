# -*- coding: utf-8 -*-
"""Package the quote-less rows' candidates into gate-1 jobs, optionally cut-checked.

`noquote_evidence.py` scored the rows with the canonical matcher; this turns the
statuses it is allowed to sell into the job format `apply_body_audit.py` reads
(`{"idx", "doi", "src", "quote", "section"}`), one job per row, and keeps the
rest on the human list. Default `--statuses auto`: `review`/`fix`/`conflict`/
`defer` are packaged only when a person says so, and when they are, the run tags
them so a log never confuses a promoted row with an auto one.

`--cut-check` is the two-step guard. `cut_si_jobs.py` answers a question the
scorer does not ask - is this material *made* in this document, or is it only the
ingredient the next step adds? - and a row whose document never makes it must not
inherit a recipe. For every DOI in the queue the canonical cutter is run as its
own process (env `DOI`, `SRC`, `ROWS`, `--out`); rows it refuses leave the queue
with its reason. Which paragraph it cut is reported as `relation` but is *not* a
veto: the cutter prefers the longest maker-run and often lands on a results
sentence, so disagreement with the scored window goes to the review table as
"两个候选段落", not to the reject pile.

Four conservative holds are applied to every packaged quote whether or not the
cutter ran: defer wording ("synthesized following a previous report", "studied in
literature", "a protocol from Vitaku et al." - the recipe lives in another paper,
and the canonical DEFER list misses those spellings), a publisher download banner,
a figure/table label immediately in front of a quote that is not itself a
procedure heading, and masthead text the two-column layout bled into the sentence.
Each sends the row to the human list; none can ever release one.

Read-only: it never writes the DB, and refuses `--apply`.

    python 工作_si_main/noquote_jobs.py --cands 数据文件/_noquote_candidates_20261029.json \
        --cut-check --out 数据文件/_noquote_jobs_20261029.json
    python 工作_si_main/noquote_jobs.py --statuses auto,review --cut-check \
        --out 数据文件/_noquote_jobs_probe.json
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import cofnames as C  # noqa: E402  doi_stem: the one place a DOI becomes a file-name stem
from apply_body_audit import squash  # noqa: E402  the normalisation gate 1 uses
from audit_body_candidates import clean, DEFER, BANNER as WATERMARK  # noqa: E402
# the cutter's own idea of where a caption begins - shared import so the packer and
# the cutter cannot drift apart on what a figure leader looks like
from cut_si_jobs import CAPTION_TAIL, first_caption, trim_caption_leak  # noqa: E402

CUTTER = os.path.join(ROOT, '工作_si_main', 'cut_si_jobs.py')
SECTION = {'body': 'Experimental section', 'si': 'Supporting Information'}

# Extra defer spellings, on top of audit_body_candidates.DEFER, that the corpus
# showed on 2026-10-29: "The TT-ETTA COF was synthesized following a previous
# report43" is a recipe that lives in another paper, and the canonical list only
# catches "following the previous". This set can only ever hold a row BACK -
# nothing here releases a row the scorer did not already call auto.
EXTRA_DEFER = re.compile(r"(following|as per|per)\s+(a|the|our|their)\s+previous\s+report"
                         r"|(synthesized|prepared)\s+following\s+(a|the)\s+previous"
                         r"|according to our previous report|according to (the|a) report \d+"
                         r"|(with|under) (the )?(previously )?reported (procedure|conditions)"
                         # 2026-10-29, rows 2804/2805: "TFB-PA and TFB-BD have been
                         # widely studied in literature.6,14-16 The synthesis was
                         # carried out at 70 °C ... for three days.17 A washing
                         # protocol from Vitaku et al." - the recipe is the cited
                         # papers', restated here, so this paper is not its source
                         r"|studied in (the )?literature|protocol from [A-Z][a-z]+ et al"
                         r"|(reported|described) (by|in) [A-Z][a-z]+ et al",
                         re.I)
# a publisher download banner inside the stored quote is boilerplate, not the
# authors' prose; the row goes back for a re-cut rather than a silent trim. The
# pattern is `audit_body_candidates.BANNER` - the scorer and the cutter have to
# agree on where the stamp ends, so it is spelled once.
# two-column layout bleeds the masthead into a body sentence; the string is still
# verbatim, but "…71% isolated Received: March 14, 2016 Published: April 24, 2016
# Scheme 1. Schematic Representation…" is not a paragraph to hand a reviewer
LAYOUT = re.compile(r'\b(?:received|published|accepted|revised)\s*:\s*'
                    r'(?:\d{1,2}\s+\w+|[A-Za-z]{3,9}\s+\d{1,2})'
                    r'|\bcite this\s*:|https?://doi\.org/\S+ \(\d{4}\)', re.I)


def relation(quote, cut):
    """Is the scored paragraph the same operation the cutter cut? (advisory only)

    `same-or-contained` - one run sits inside the other.
    `overlapping` - they share a sentence but run on.
    `different-paragraph` - the cutter chose a different passage. This is NOT a
    veto: the cutter optimises for the longest maker-run and regularly lands on a
    results sentence ("The as-synthesized M-Salphen-COFs were obtained in high
    yields...") while the scorer's window is the actual per-material procedure.
    It is reported so a reviewer sees which rows have two candidate paragraphs.
    """
    q, c = squash(clean(quote or '')), squash(clean(cut or ''))
    if not q or not c:
        return 'no-cut-text'
    if q in c or c in q:
        return 'same-or-contained'
    qs = set(re.split(r'(?<=\.)\s+', q))
    cs = set(re.split(r'(?<=\.)\s+', c))
    if qs & cs:
        return 'overlapping'
    return 'different-paragraph'


def hold_reason(j):
    """A quote that cannot be stored as it stands, whatever the score said.

    Three holds, all conservative (they only ever remove a row from the queue):
    the paragraph points at another paper's recipe (defer), it carries the
    publisher's download banner, or it is a figure/table caption whose bracketed
    conditions the scorer read as a recipe. In every case the row goes to the
    review table with the offending string, because the fix is a different cut,
    not a different judgement.
    """
    quote = j['quote']
    m = DEFER.search(quote) or EXTRA_DEFER.search(quote)
    if m:
        return ('defer(引文自述参照前人，配方在另一篇里)', m.group(0))
    m = WATERMARK.search(quote)
    if m:
        return ('水印(引文含出版社下载横幅，需重切)', m.group(0))
    m = LAYOUT.search(quote)
    if m:
        return ('排版串扰(引文混入 Received/Published/Scheme 报头，需重切)', m.group(0))
    m = CAPTION_TAIL.search(quote)
    if m:
        # 2026-10-30, row 2371: `… washed with tetrahydrofuran (THF, 3 × Fig.` - the
        # layout extractor splits `Fig. 1.` at the number, so the caption's own leader
        # is glued to the tail of the recipe before it. The string is verbatim in the
        # cache and the recipe is intact without it, so this is a re-cut, not a
        # different judgement - and the regex is the cutter's, not a second one.
        return ('图注尾巴(引文以 Fig./Scheme/Table 报头收尾，排版把图注首词吸进来了，需重切)',
                m.group(0))
    _at, cap = first_caption(quote)
    if cap:
        # 2026-10-31, row 645: the evidence scorer windows around the matched
        # sentence, so a recipe that ends `... heated at 120 °C for 3 days` came
        # packaged with eight panel captions after it, ending mid-word. `main()`
        # trims that away; a trim short of MIN_QUOTE is not a recipe, and shipping
        # the untrimmed block would store a caption as synthesis evidence.
        return ('图注整段串入(引文里有一段以 Figure/(a) 开头的图注且切不掉，需人重划窗口)', cap[:120])
    if j.get('context_caption') and not j.get('quote_is_procedure_heading'):
        # a "Figure 3." / "Scheme 1." label right in front, and the quote opens with
        # descriptive prose: the conditions are inside a caption or a scheme-driven
        # results narrative, which the skill lists as a live false positive (CAPTION)
        # rather than a synthesis paragraph
        return ('图表标签(引文紧跟 Figure/Scheme 标签，是图注还是合成段需人确认)',
                f'{j["context_caption"]!r} 紧接引文之前')
    return None


def run_cutter(doi, src, rows, out):
    """Ask the canonical cutter which of these rows their paragraph actually makes.

    Returns {idx: {'verdict': ..., 'reason': ..., 'cut': ...}}. A cutter run that
    dies is never read as a pass: on 2026-10-29 `cut_si_jobs.py` line 170 raises
    `NameError: name 'm' is not defined` exactly in its `if not makers:` branch -
    the refusal print - so a crash kills the rest of the group's verdicts. Each
    crashed group is therefore re-run one row at a time, and a row whose solo run
    also crashes on that line is recorded as a refusal of the ingredient/mention
    class (the branch proves the name is never a product in that document), while
    a crash anywhere else is recorded as `unverdictable` and goes to a human.
    """
    env = dict(os.environ, DOI=doi, SRC=src, ROWS=','.join(str(r) for r in rows))
    p = subprocess.run([sys.executable, CUTTER, '--out', out], env=env,
                       capture_output=True, text=True, encoding='utf-8', errors='ignore')
    if p.returncode == 0:
        return parse_cutter(p.stdout or '', load_cut(out))
    solo = {}
    for r in rows:
        out2 = f'{out}.{r}.solo.json'
        e2 = dict(env, ROWS=str(r))
        q = subprocess.run([sys.executable, CUTTER, '--out', out2], env=e2,
                           capture_output=True, text=True,
                           encoding='utf-8', errors='ignore')
        if q.returncode == 0:
            solo.update(parse_cutter(q.stdout or '', load_cut(out2)))
        elif 'NameError' in (q.stderr or '') and 'line 170, in main' in (q.stderr or ''):
            solo[r] = {'verdict': 'refused',
                       'reason': 'cut_si_jobs.py reached its no-makers branch (the name is'
                                 ' only an ingredient/mention there) and its refusal print'
                                 ' raises NameError at line 170 - tool defect, reported'}
        else:
            solo[r] = {'verdict': 'unverdictable',
                       'reason': 'cutter exited %d: %s' % (
                           q.returncode, (q.stderr or q.stdout or '').strip()[-160:])}
    return solo


def load_cut(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return []


def parse_cutter(stdout, cut_jobs):
    """{idx: verdict} from one clean cutter run: REJECT lines + emitted jobs."""
    rej = {}
    for m in re.finditer(r'\[(\d+)\] (.*?): REJECT - (.*)', stdout):
        rej[int(m.group(1))] = m.group(3).strip()
    out = {int(j['idx']): {'verdict': 'accepted', 'cut': j.get('quote', ''),
                           'role': j.get('name_role')} for j in cut_jobs}
    for i, why in rej.items():
        out[i] = {'verdict': 'refused', 'reason': why}
    return out


def main():
    if '--apply' in sys.argv:
        sys.exit('noquote_jobs.py only builds a queue; writing is apply_body_audit.py')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cands', default=os.path.join(
        ROOT, '数据文件', '_noquote_candidates_20261029.json'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--statuses', default='auto',
                    help='comma list of candidate statuses to package')
    ap.add_argument('--cut-check', action='store_true',
                    help='drop rows the step-aware cutter will not make')
    ap.add_argument('--cut-dir', default='',
                    help='where the cutter job files go (default: beside --out)')
    ap.add_argument('--no-holds', action='store_true',
                    help='DIAGNOSTIC ONLY: package everything the statuses ask for and '
                         'skip the cutter/defer/watermark filters, so gate 1 can be asked '
                         'what it thinks of candidates that will never be written. The '
                         'queue this writes is not a write queue.')
    ap.add_argument('--cut-report', default='',
                    help='write the per-row cutter verdicts here so the review table '
                         'can cite them instead of re-running the cutter')
    ap.add_argument('--held', default='',
                    help='write every row that left the queue - cutter refusal or one '
                         'of the conservative holds - with its reason and its quote. '
                         'A human task that only exists in a terminal is not a list.')
    ap.add_argument('--only-rows', default='',
                    help='comma list of row indices to package; empty means every row '
                         'the statuses ask for. A matcher change re-scores the whole '
                         'population at once, but a write is approved per batch, so the '
                         'queue has to be narrowable to the rows actually being written')
    a = ap.parse_args()

    cands = json.load(open(a.cands, encoding='utf-8'))
    want = {s.strip() for s in a.statuses.split(',') if s.strip()}
    only = {s.strip() for s in a.only_rows.split(',') if s.strip()}
    jobs, dropped = [], []
    for idx, rec in sorted(cands['rows'].items(), key=lambda kv: int(kv[0])):
        if only and idx not in only:
            continue
        if rec.get('status') not in want or not (rec.get('quote') or '').strip():
            continue
        if not rec.get('doi'):
            dropped.append((int(idx), rec.get('cof_name'), 'candidate carries no DOI'))
            continue
        jobs.append({'idx': int(idx), 'doi': rec['doi'], 'src': rec.get('src', 'body'),
                     'quote': rec['quote'],
                     'section': rec.get('section') or SECTION[rec.get('src', 'body')],
                     'status': rec['status'], 'score': rec.get('score'),
                     'cond_hits': rec.get('cond_hits'),
                     'text_file': rec.get('text_file'),
                     'context_caption': rec.get('context_caption', ''),
                     'quote_is_procedure_heading': rec.get('quote_is_procedure_heading')})
        if rec.get('defer_internal'):
            # The paper states this material's recipe by pointing at another one in
            # the same document. The quote is verbatim and the material really is
            # made here, but the conditions this row stores are inherited, not
            # printed - so the row carries that fact instead of looking like a
            # recipe the scorer read off the page. A rule, not a hand-written note,
            # because every such row needs the same one.
            jobs[-1]['note'] = ('配方由同文档内部互引给出（similar procedure / same conditions 一类），'
                                '本行逐字记录的只有差异项与产率；温度、时间等继承自被引用的那个材料，'
                                '未在本文对本材料单独印出')

    cut = {}
    if a.cut_check and not a.no_holds:
        cdir = a.cut_dir or os.path.join(os.path.dirname(a.out),
                                         '_noquote_cut_20261029')
        os.makedirs(cdir, exist_ok=True)
        # rows sharing a DOI and a document kind go in one cutter call: that is how
        # cut_si_jobs.py is meant to be driven
        groups = {}
        for j in jobs:
            groups.setdefault((j['doi'], j['src']), []).append(j['idx'])
        for (doi, src), rws in sorted(groups.items()):
            out = os.path.join(cdir, f'{C.doi_stem(doi)}__cut_{src}.json')
            for i, v in run_cutter(doi, src, rws, out).items():
                cut[i] = v
            for i in rws:
                v = cut.setdefault(i, {'verdict': 'unverdictable',
                                       'reason': 'cutter never answered this row'})
                if v['verdict'] == 'accepted':
                    v['relation'] = relation(
                        next(j['quote'] for j in jobs if j['idx'] == i), v.get('cut', ''))
                print(f"  cutter [{i}] {doi} {src}: {v['verdict']}"
                      + (f" / {v.get('relation')}" if v.get('relation') else '')
                      + (f" - {v.get('reason','')[:90]}" if v.get('reason') else ''))

    kept, cut_dropped = [], []
    for j in jobs:
        v = cut.get(j['idx'])
        if a.no_holds:
            kept.append(j)
            continue
        if v and v['verdict'] != 'accepted':
            # the name is never a product in that document, or the cutter could
            # not say - either way the row is a human call, not a write
            cut_dropped.append({'idx': j['idx'], 'doi': j['doi'], 'src': j['src'],
                                'cof_name': cands['rows'][str(j['idx'])].get('cof_name'),
                                'quote': j['quote'][:400],
                                'check': 'cut_si_jobs(产物身份)',
                                'verdict': v['verdict'],
                                'relation': v.get('relation'),
                                'reason': v.get('reason') or 'cutter gave no verdict'})
            continue
        if v:
            j['cut_role'] = v.get('role')
            j['cut_relation'] = v.get('relation')
        head, leaked = trim_caption_leak(j['quote'])
        if leaked and head != j['quote']:
            # a prefix of the scored window, so it stays verbatim: what goes is the
            # caption the layout extractor glued onto the end of the recipe
            j['caption_trimmed'] = True
            j['quote'] = head
        why = hold_reason(j)
        if why:
            cut_dropped.append({'idx': j['idx'], 'doi': j['doi'], 'src': j['src'],
                                'cof_name': cands['rows'][str(j['idx'])].get('cof_name'),
                                'quote': j['quote'][:400], 'check': why[0],
                                'verdict': 'held', 'relation': j.get('cut_relation'),
                                'reason': why[1]})
            continue
        kept.append(j)

    if a.cut_report:
        json.dump(cut, open(a.cut_report, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    if a.held:
        # every row that left the queue, with the check that stopped it and the
        # quote it would have used: the printed list cannot be read back, and a
        # human row that only exists in someone's terminal is not a to-do item
        json.dump(cut_dropped, open(a.held, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('  held rows ->', a.held)
    json.dump(kept, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'verdict_noquote_jobs: {len(kept)}')
    print(f'  packaged statuses {sorted(want)} from {a.cands}')
    print(f'verdict_noquote_jobs_held_for_human: {len(cut_dropped)}')
    print('  held by check', dict(Counter(d['check'] for d in cut_dropped)))
    if a.cut_report:
        print('  by cutter verdict',
              dict(Counter(v['verdict'] for v in cut.values())))
        print('  by paragraph relation',
               dict(Counter(v.get('relation') for v in cut.values()
                            if v.get('relation'))))
    if dropped:
        print('  dropped (no DOI):', dropped)
    # `cut_dropped` is every row that left the queue, and the checks are not one
    # thing: the cutter refused some, the defer/banner/figure-label holds caught
    # others. Calling the whole list "cut-rejected" made a deferred row look like
    # a material that was only mentioned, which is a different human task.
    print('  rows held for a person', [d['idx'] for d in cut_dropped])
    trims = [j['idx'] for j in kept if j.get('caption_trimmed')]
    print('  quotes cut where the extractor glued a caption onto the recipe: %d %s'
          % (len(trims), trims or ''))
    if cut_dropped:
        json.dump(cut_dropped, open(a.out.replace('.json', '_cutrejected.json'), 'w',
                                    encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"  doi count {len({j['doi'] for j in kept})}, src",
          {s: sum(1 for j in kept if j['src'] == s) for s in {j['src'] for j in kept}})
    print('wrote', a.out)


if __name__ == '__main__':
    main()
