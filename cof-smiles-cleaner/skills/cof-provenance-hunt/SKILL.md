---
name: cof-provenance-hunt
description: Find the papers behind COF database rows that carry no provenance at all (no DOI, no title — only a name, monomers and conditions). Searches the corpus already on disk for documents that make the material as a product, packages what passes the three write gates as a queue, and turns rows that are merely mentioned into a fetch list by resolving their citation markers through Crossref. Use when unsourced rows need provenance, when a no-DOI backlog must be triaged, or when deciding whether a corpus lead may be written. Not for re-auditing rows that already name a paper (cof-body-audit) or for fetching SI of a known DOI (cof-si-fetcher).
---

# COF Provenance Hunt

A row with no DOI cannot be re-checked: there is nothing stored to check against.
It has to be **searched**. Two searches exist, and they are not equally strong.

1. **Who makes it** — a cached paper's own sentence names the material as the
   product of a synthesis. That is a real lead and can reach the database.
2. **Who mentions it** — the name appears as someone else's starting material, a
   comparison, or a figure caption. That is **never** a lead for a write; its only
   use is that the mentioning paper cites the paper that made it.

Everything else — the 945 rows (measured 2026-10-29) whose name appears in no
cached document — needs a new batch of papers, not more searching.

Canonical code lives in `工作_si_main/` (repo twin `_repo/cof-smiles-cleaner/scripts/audit/`),
not in this file.

## The one command

```
python 工作_si_main/nodoi_hunt.py --date <YYYYmmdd> [--crossref] [--fetch] [--write]
```

| step | script | writes |
|---|---|---|
| 1 scan the corpus | `scan_nodoi_corpus.py` | report only |
| 2 pack the leads | `build_nodoi_jobs.py` | job file + review table |
| 3 gate 1 dry | `apply_body_audit.py` | log |
| 4 gate 2 identity | `verify_job_doi_identity.py` | verdict JSON (exit 1 = some DOI has no identity mark, that is the gate working) |
| 5 re-pack reading gate 2 | `build_nodoi_jobs.py --gate2` | job file, refusals printed |
| 6 gate 1 dry again | `apply_body_audit.py` | the queue a person approves |
| 6s shortlist (`--shortlist`) | `nodoi_shortlist.py` → `noquote_evidence.py` → `noquote_jobs.py` → gates 1-2 per rank → `reader_batches.py --reader-queue` | ranked pairs `_..._pairs_<date>_rN.json`, `_..._cands_..._rN.json`, `_..._jobs_..._rN.json`, gate-2 verdicts, reader batches + brief, and `_..._jobs_<date>_shortlist.json` — from there steps 6a/6b/7/13 work on that merged queue |
| 6b independent read | `audit_verdict_filter.py --jobs --verdicts ... --out` | the queue a *write* may use, + review table |
| 7 write | `apply_body_audit.py --apply` + `rowdiff_backup.py` | **only with `--write` AND `--audit`**; backs itself up, then gate 3 diffs by row index |
| 8 mention trail | `build_nodoi_mention_queue.py [--crossref]` | queue + review table + fetch list |
| 9 fetch | `fetch_elsevier.py` / `fetch_springer_nature.py` via `SI_QUEUE` | files into `工作_si_main/pdf/` under `cofnames` names |
| 9b entitled batch | `entitled_pdf_batch.py --js` → `--js-poll` → `--ingest <report> --install --apply` | the pile only an institutional session reaches; see "An entitled browser session" |
| 10 intake rename | `normalize_names.py --dirs 工作_si_main/pdf --as SI --apply` | canonical names + timestamped manifest |
| 11 extract | `extract_new.py --write` | caches for documents that had none |
| 12 re-scan + diff | `scan_nodoi_corpus.py` again, then `scan_diff.py` | report + `_..._scan_diff_....txt` |
| 13 certify | `spotcheck_rows.py` + `naming_regression.py` | `_..._spotcheck_....txt` + `_..._regression_....json` |

Steps 1-6 and 8 are read-only by construction. Nothing anywhere in this chain
queries a shadow library: paywalled prefixes come back as a browser list for a
person (`_browser_queue_<tag>_<date>.json`).

Steps 10-13 exist because a download is not a result. The driver has to answer
"what did this batch buy?" inside the same run that made the download; leaving
that question to a later ad-hoc comparison is how a null result quietly becomes
an unreported one. Step 13 exists for the same reason one level up: on 2026-10-30
the certification a batch carried was a `cp` of an older regression report — byte
identical, and nothing inside the guard could tell, because its `at` field was a
constant (the day the naming scheme was written, not the day it ran) and its default
output path was not dated by the run. `at` is now the run date, the default report
path carries today's date, and the driver runs the read-back and the guard as steps.
**"Verified" has to be produced by the run that made the change, not asserted beside
it** — the copied file is still in the repo as `_audit_note_copied_regression_20261030.json`,
under a name that cannot be mistaken for a guard report.

**Documents a person hands over enter at the other end.** An unnamed zip is not a
fetch result: `intake_identity.py --identify` → `browser_intake.py --doi X --name f.pdf
--apply` → `extract_new.py --write` → re-scan + `scan_diff.py` →
`manual_download_sheet.py` (which is where the SI those bodies still owe gets
reported). See "A manual batch of unnamed PDFs".

## Broad first, narrow second: `nodoi_shortlist.py` + `reader_batches.py`

The corpus scan answers "which of the ~1100 papers we already hold makes this
material?" It cannot answer "which paper in the literature makes this?", and on
the 1561 rows with no DOI and no title that second question is the whole job. A
row is therefore allowed to hang **several** candidate DOIs, ranked by the tier
that proposed each one — `same-name-row` 5 (another row of the DB with this exact
name already has a DOI), `corpus-making` 4, `citation-trail` 2, `monomer-pair` 1,
then `crossref` / `openalex` / `epmc` at 0 — and each candidate is scored on
evidence it can print: the name in the title 6, the name in the abstract 3, the
abstract mentioning COFs at all 2, a review-shaped title −4, monomer agreement
capped at +4.

Then the ranks are *read* in order, not browsed. Measured 2026-10-31 over the
offline tiers: 356 of the 1561 rows got at least one candidate, 355 of them a
candidate whose text is already on disk, and the readable pairs were 355 / 67 / 24
by rank. `_..._pairs_<date>_r1.json` goes
through the canonical matcher (`noquote_evidence.py`), what survives is packaged
(`noquote_jobs.py --cut-check`), gate 1 dry, gate 2, and only the gate-2-verified
DOIs are handed to readers. Rank 2 is the rows rank 1 could not sell, rank 3 the
rows rank 2 could not. The fine pass returned `auto` for 62 / 3 / 0 of them —
i.e. **65 rows found a recipe inside a document the disk already held, before any
download**; the packer's own holds (the product-identity cutter, the
defer/banner/caption holds) kept 45 of rank 1 and 2 of rank 2, and the rest went
to the human list with the reason beside each row. The
write path stays one DOI per row (gate 1 still takes a single `doi` per job);
"multiple candidates" is a search shape, not a database shape. Rows that already
carry a DOI are skipped outright — a DOI is the user's to withdraw, never a tool's
to overwrite.

`--network` adds Crossref / OpenAlex / Europe PMC, one answer cached per COF name
in `数据文件/_nodoi_shortlist_queries.json` together with the sources that answer
covered, so widening `--sources` later re-asks only what was never asked
(`hits_of`/`_covered` read both the old bare-list shape and the new
`{sources, hits}` shape; a run started before that change is not silently
re-queried from scratch). It is slow — measured ~3.6 s per name for 1485 names —
and it shares Crossref's polite pool with gate 2, so it is not run while a gate-2
pass is wanted.

What no rank could read because the corpus holds no text for it is the *residue*:
`--download` writes `_..._download_<date>.txt`, one DOI and its row count per line
(11 DOIs covering 50 row-mentions on 2026-10-31, the two largest 18 rows each). That file is the
mirror image of the fine pass, and `nodoi_hunt.py --fetch` reads it too, so the
open prefixes in it reach a fetcher instead of dying in a report.

`reader_batches.py` is the split an independent reader is handed. It drops the
jobs whose DOI gate 2 blocked (and prints them, rather than hiding them), groups
what is left by DOI so one document is judged by whoever opened it, writes
`_reader_batch_<k>_<tag>.json` plus a `_reader_brief_<tag>.md` carrying the exact
idx list per batch, and with `--reader-queue` writes the one file the writer may
later be pointed at — so a queue cannot grow a row between the reading and the
writing. That tool exists because on 2026-10-30 two readers reported verdicts for
indices outside the batch they were given, and on 2026-10-31 a hand-made batch
would have fed a reader six DOIs that gate 2 had already refused.

Two lessons from the same afternoon are in the code, not in a note:

* **A Crossref title is markup, not text.** `crossref.plain_title()` strips JATS
  (`H<sub>2</sub>O<sub>2</sub>`, pretty-printed with newlines) before any
  comparison, on read as well as on write. Measured: 22 of the 79 cached titles
  carried markup, and gate 2's third signal scored
  `10.1002/anie.202218868` at 0.71 while its SI cover reprinted exactly that
  title — the literal word `sub` counted as a title word no publisher prints.
  With the fix the rank-1 pass went 20 verified → 29 of 35 DOIs.
* **A failed external check is not a negative finding.** `crossref._get()` now
  backs off and retries on 429/403/5xx, and gate 2 records the reason
  (`crossref-unavailable(HTTP Error 429: Too Many Requests)`) beside the verdict,
  because "could not ask" has to be re-runnable while "asked, and the document
  names nothing" is a real block. The 6 rank-1 DOIs left in that state are
  re-gated, not written.

## The rules that make a hit honest

A sentence gives a lead only when the name is the **product**: a procedure heading
(`Synthesis of X:`), after a making verb (`to give`, `yielded`, `afforded`,
`giving`, `producing`), or as the subject of a passive (`X was obtained by the
condensation of A and B` — and then the name must still sit within 45 characters
of the verb, or it is `the turnover frequencies ... of X were obtained`, which is
about a TOF, not about X). Whole-token matching: `GS-COF-1` does not match inside
`GS-COF-1-COOH`.

Then four sentence vetoes, each one a false positive that was live:

- `cited-in-reference` — after gate 2's `ref_section_start` (same rule, shared import, cannot drift).
- `citation-tail` — a `<journal> <year>, <vol>, <pages>` inside the sentence means the paper is reporting someone else's result (`... 2020, 132, 12260-12267 ... yielded sp2c-COF quantitatively`).
- `publisher-boilerplate` — ACS/Wiley download watermarks are not author prose (`Downloaded from pubs.acs.org ... was obtained`). Gate 2 *uses* that stamp as an identity mark; the scan rejects it as evidence. Same string, two different jobs.
- `defer` — `according to the previously reported procedure` (`TpPz`): the recipe is in another paper.

The scan is deliberately stricter than the SI cutter because a scan lead goes
straight to a person instead of through two more gates. Measured cost: 854
sentences thrown away, 231 product hits instead of the naive 247, and 101
corroborated rows instead of the naive 83 — corroboration means the sentence also
carries a value the row itself stores (temperature, time, solvent, catalyst,
ligand abbreviation).

## What a queue must survive before it is offered

`build_nodoi_jobs.py` replays gate 1's own tests (verbatim in cache, length ≥ 80,
literal `cof_name.split(' (')[0]` inside the quote, coverage ≥ 0.8) and refuses a
row whose DOI gate 2 called `no_identity_mark` or `no_cache`. Measured 2026-10-29:
101 corroborated rows → **78 queued across 62 DOIs, 23 refused and printed with
the reason**. 58 of the 78 rest on a DOI printed inside the document; 20 rest on
Crossref alone, because these rows have no `paper_title`, so gate 2's title signal
is always `title-unusable`. Report that split, never fold it into one number.
Written with the user's go-ahead: 78 rows, 5 fields each, 0 rows whose existing DOI
was replaced, verified 703 → 781, verbatim quotes 272 → 369.

Re-measured 2026-10-30, with those 78 rows already carrying a DOI: the same replay
queued **40 jobs across 23 DOIs and refused 27** (the refusals are in
`_nodoi_jobs_<date>.json.log`, mostly `COF name absent from quote` and `quote too
short`, one `gate 2: no_identity_mark`). The queue shrinking by about what the
previous write removed is the sign the replay is honest rather than a coincidence
of wording; a queue that never shrinks would mean the tool re-offers rows the
database already settled.

**Three gates do not read the quote, and one of them has to.** Measured 2026-10-30:
gate 1's own tests are *substring* tests, so a quote that runs past the end of the
procedure passes them at cov=1.0 — row 2371 was queued with
`... washed with tetrahydrofuran (THF, 3 × Fig.`, where `Fig.` is the first word of
the figure caption the layout extractor glued on. Nothing in the chain asks where a
quote **stops**. Two changes, both rules rather than edits: `cut_si_jobs.py` gained
`CAPTION_START` (accumulation stops at a caption leader) and `CAPTION_TAIL` (a leader
stranded at the end is cut off, and the job carries `caption_tail_trimmed` so the trim
is visible); `noquote_jobs.hold_reason()` grew a **fourth** conservative hold from that
same imported regex, so such a row goes to the review table with the offending string
instead of into the database. Pack again after the rule lands: **7 queued, 10 held**
(held by `cut_si_jobs(产物身份)` 6 / `图注尾巴` 1 / `defer` 3), and that single row is why.
The reusable move is to send the queue to an **independent agent read** before asking
the user to approve a write — hand it the jobs file, the row indices, and these five
questions (verbatim / product-not-mention / same whole-token material and no
contradicted stored value / right step / identity tier), and tell it to be adversarial.
It costs minutes and it is the only check that reads the sentence as a person would.

**That read is now step 6b, and `--write` refuses to run without it.** The rule only
survives if it is in the driver, so `nodoi_hunt.py --audit <verdicts.json>` (repeatable,
one file per reader) filters the queue through `audit_verdict_filter.py` and writes from
the filtered file. A verdict file is a JSON list of `{"idx", "verdict":
PASS|HOLD|FAIL, "reason"}`; what the reader said is kept verbatim in the review table,
because a caveat inside a PASS (`1457`: the paper prints *reflux* and never a
temperature) is a separate fix list, not a reason to drop the write. The filter is not a
transcription: it **re-runs gate 1's verbatim test** on every PASS, never writes a row no
reader judged (`unjudged`, not `passed`), and **holds a whole sibling group when the
readers split it** - `1466` and `2151` are the same sentence about TTT-DTDA COF in the
same SI, one reader held it and the other passed it, and choosing by row order would
have hidden the disagreement instead of surfacing it.

Measured 2026-10-30 on that 40-row queue: readers returned **30 PASS / 5 HOLD / 5 FAIL**,
the filter wrote **29** (one PASS fell with its sibling) after `accepted=29 rejected=0`
at gate 1 and **17 DOIs verified** at gate 2 - **16 resting on a DOI printed in the
document before its reference list, 1 (`10.1021/jacs.4c14971`, row 2290) on Crossref
title alone at frac 0.80**. Report that split. Gate 3: `rows changed 29, existing DOI
replaced 0, newly given a DOI 29, verdict_fail no`; read-back `29/29 clean`; database
`with a DOI 1360 -> 1389`, `without 1594 -> 1565`, `synthesis-verified 781 -> 810`.
What the readers caught, none of which a substring test can see: a **measurement**
offered as a synthesis (`2663`/`2666` - "Nyquist plots were obtained ... for the
TAM-BFBIm-iCOF membrane"); the row's material as **starting material** (`1820`, where
the product of the quoted step is `iCOF-TMPT` and the real sentence sits one before the
quote); the **right paper with the wrong numbers** (`105`/`638` - that ACA route is
p-toluenesulfonic acid, grinding, 24 h, while the row stores 8 M AcOH and 3 days, and
its values match another row's DOI entirely); and a procedure that lives only in an **SI
nobody downloaded** (`1224`).

**A second reader is not a repeat of the first one's test.** On the 2026-10-30 hunt-6
queue, reader 1 passed `105`/`638` on the five questions above — the quote is verbatim,
it makes the row's DaTp, the identity mark holds. Reader 2 failed them, and the reason was
not in the quote: the row's stored recipe (Da 62.4 mg / 0.3 mmol, Tp 42 mg / 0.2 mmol,
1 mL mesitylene + 1 mL dioxane, 0.2 mL 8 M AcOH, 120 °C for 3 days, PXRD 3.5°/6.3°/26.7°,
cell `a=b=29.833 Å`) is printed by `10.1002/anie.201607812`'s SI, while the candidate
`10.1016/j.aca.2022.340040` makes DaTp by grinding with p-toluenesulfonic acid and 24 h.
`audit_verdict_filter.py`'s FAIL-wins rule held both rows — the conservative outcome — and
that is the only reason the error did not land. The general hole: "this quote makes this
material" and "this document printed these numbers" are **two different criteria**, and
only the second is what a DOI on a row actually claims.

That fourth question is now a tool, not a reader's memory:

```
python 工作_si_main/condition_mismatch.py --jobs <round jobs.json>   # every pair in a queue
python 工作_si_main/condition_mismatch.py --rows 105 --doi <candidate> --hunt 6
```

Each number+unit the row stores is searched in the candidate's cached text, and the answer
is a share: the four rows that were written score **0.75**, `105`/`638` score **0.26 /
0.25**, `1224` scores **0.00** (its recipe is in an SI nobody downloaded) and `1820`
**0.12**; `--hunt` then ranks the whole corpus and puts
`10.1002_anie.201607812 [SI] 12/19` first for row 105 — reader 2's eye, reproduced by one
command in 61 s. Two rows in the same paper that failed on *other* grounds still score
**0.67 / 1.00** (`2663`/`2666`), which is the point: the fourth question passing is not the
first three passing, and neither is it sufficient. Read it as a hold-list generator, not a
writer: `verdict_condition: mismatch` sends a row to a reader, it never sends a DOI to the
database.

`--verified` runs the same test as a census instead of a queue - all 1393 rows that
already carry a DOI, 53 s: mean share **0.71** for the `synthesis-verified` tier (800
rows, **148 below 0.50**), **0.37** for `abstract` (456 rows) and **0.13** for `title`
(78). The ordering says the signal is real, and the 148 says how much of it the three
gates cannot see. Read that list as a review queue, not a retraction: a DOI already in the
database is withdrawn only by the person who owns it, and a low share has two benign
explanations - the SI was never landed, or the row merges two papers - which `--hunt` has
to separate before anything is called wrong. The census does that split itself, by asking
the index what it holds for each low-scoring DOI: of the 148, **65** have SI text on disk
(the document really does not print the values - a reader's job), **79** have no SI cached
(the values are probably in an SI nobody landed - a fetcher's job), and **4** have neither
a document nor a cache for the DOI they cite. Those four (idx 2750/2861/2862/2863, all
`10.1007/s40843-026-4165-1`) store an empty `paper_evidence`: they are
`synthesis-verified` with no quote at all, the family `noquote_rows.py` already owns, and
`repo_lint.py --strict` cannot see them because it only checks rows that *name* a cache.
The reusable move: when a new measurement finds rows an existing guard is blind to, say
which guard and why, rather than assuming the two coverage sets are the same.

**A tail rule has to be applied by every producer of quotes, not by the last one.** The
`(Fig.` fix above landed in the cutter and the packer; the reverse-scan packer
`build_nodoi_jobs.py` kept shipping tails like `... by the addition of Ni(OAc)2 (Fig.`,
and rows 1554/2708 were written with them. Three tool changes closed it: `CAPTION_TAIL`
now also swallows the **opening bracket** (deleting only the leader strands a `(`), the
reverse-scan packer applies the same regex, and it **refuses** a quote that would be left
with unbalanced brackets (`2446` - the reason is printed, not swallowed). Re-packing the
same scan then repaired 3 quotes, and the queue moved 40 -> 39 because a 4th (`416`,
already a reader FAIL on a morphology sentence) dropped under the 80-char floor once its
tail was cut. The repair write for the two stored rows carried **no note**: the filter
now drops a `note` the row already contains, because gate 1 *appends* and a re-cut round
would otherwise store the same sentence twice.

**The scan date was a claim inside the database.** `_nodoi_scan_<date>.json` was written
at 16:47 with the pre-fix frozen `'at': '2026-10-29'`, so all 29 rows inherited
`audit_notes` beginning "2026-10-29 反向扫描候选" - a measurement date that was not the
measurement. `repair_note_stamp.py --jobs <round> --from --to [--apply]` re-dates **only**
that template's leading token, refuses any note that is not the reverse-scan shape, takes
its own backup, and gate 3 confirmed `fields changed: {audit_notes: 29}` with no DOI or
evidence moved. It is deliberately absent from `naming_regression.PRODUCERS`: it names no
file, so section H cannot certify it and does not pretend to.

**The on-disk corpus is now exhausted for this route.** Re-scanning after the write
(1272 documents, **1565 rows without a DOI**) packs **10 rows**, and those 10 are exactly
the rows the two readers held or failed - `verdict_audit_filter: 0 of 10 may be written`.
The remaining 1565 need new documents: the mention trail still asks for **16 DOIs** (285
already on disk), and the 242 institution-login DOIs wait for a person. One reporting
caveat, measured: the same scan run **without `--crossref`** prints `rows with a Crossref
trail: 0` and `to fetch: 2` instead of 34 and 16, so never quote the trail numbers
without saying the flag was on.

## The mention route (and why it is a fetch list, not a write)

`build_nodoi_mention_queue.py` takes the 472 rows that are only mentioned and, per
row, records which documents mention them and with what sentence. Measured:
mentioning papers are **already on disk** (243 DOIs, all cached), so fetching them
buys nothing. The value is the pointer: the mention carries `[12]`, and the cited
paper lives in that reference entry.

- Offsets must be recomputed in `squash(clean(text))` — the same pipeline the scan
  used. Reading the raw cache slides every window and silently finds no trail.
- Reference entries are read only from `ref_section_start` onward, and a marker is
  taken from the last 70 characters of the sentence.
- An entry rarely prints a DOI, so `crossref.search_bib()` resolves it by
  bibliographic query. **Accept a hit only when year, volume and the FIRST author's
  surname are all PRESENT in the hit and equal to the entry**: matching any author let
  `Online legal driving behavior monitoring for self-driving vehicles` through as a COF
  reference because a "Wang" sat third on its author line. **An absent field is not
  agreement** — `if vol and hit.get('volume') and hit['volume'] != vol` accepted a
  volume-less record, which sent `J. Colloid Interf. Sci. 2023, 629, 750-762` to
  `10.2139/ssrn.4437970` (an SSRN preprint: right author, right year, no volume, no
  journal) and queued two ACS SI-object DOIs (`…c02484.s001`) as if they were papers.
  A `.s00N` DOI is the Supporting Information *of* an article: fold it onto the article
  and print how many were folded, never drop it silently.
- Answers are cached in `数据文件/_crossref_bibsearch.json` and committed, so a
  later run reproduces offline. Errors are never cached (they are retried).
- Wiley prints one paper as two DOIs (`anie`/`ange`); collapse before queueing or a
  person downloads the same PDF twice.
- A DOI capture cut short by the regex (`10.1002/anie.202`, `10.1021/acs.nanolett.5`)
  is not a DOI: require a run of four digits in the suffix before queueing.

Yield measured 2026-10-29: 37 rows with a resolved citation, 34 with a Crossref
trail, **28 DOIs to fetch** (7 of them open-channel; the rest are a person's job).
Re-running the whole chain later the same day (`--date 20261029d`, 12 steps, 0 failed)
moved `on disk` 246 → **252** — the six documents that batch landed are now counted as
holding, not as work to do — leaving **22 to fetch: 1 open-channel
(`10.1016/j.desal.2020.114312`, which Elsevier still answers `no mmc found` for) and 21
paywalled**. That run's steps 10-12 measured `counters that moved: 0` and
`verdict_gain: no`: nothing new landed, because nothing new was fetchable.

Re-measured 2026-10-30 on the exhausted corpus (`_nodoi_scan_20261030h.json`, offline:
72 Crossref answers served from the committed cache): 518 rows queued, 273 mentioning
DOIs, 39 with a resolved citation, 34 with a Crossref trail, **35 trail DOIs, 14 to
fetch, 285 already on disk** — the fall from 38/16 is the resolver rule above removing
3 non-papers and folding 2 SI objects onto their articles. **A fetch list is read by a
person, so its own shape is a defect class**: the review table caps its download list at
200 rows and now prints `本表只列前 200 个, 其余 N 个在队列文件里` — a silent truncation is
how a lead disappears, and two of the bogus DOIs were invisible only because the cap hid
them. One lead is left deliberately unpoliced: `10.1529/biophysj.107.114181` is a DOI
*printed* in a citing SI (not a Crossref guess) outside chemistry and points at 1 row —
a publisher allowlist would also cut `10.26434/chemrxiv` preprints, which are real
leads, so no rule is invented for an unmeasured pattern and the row stays a human call.

Re-measured 2026-10-30 on the enlarged corpus (1272 documents, `--date 20261030f
--crossref`, 9 steps, 0 failed): **518 rows only-mentioned across 273 DOIs, 39 with a
resolved citation, 34 with a Crossref trail, 38 trail DOIs, 16 left to fetch, 285
already on disk**. The same day the 44 open-channel DOIs that the gap survey said a tool
could reach were asked for directly: Elsevier answered `no PII`/`no mmc found` for every
one it recognised, Springer/Nature gave `no-esm` or 404 for 5, Europe PMC timed out on 8
MDPI titles and returned `zip-500` for 2 — **downloaded 0, ok=0, bad=11**. Those three
logs are committed (`4ebe830`) as the batch's receipt: a null result that is not written
down is re-asked next week and counted as progress. MDPI headless is still not a channel;
it is a person's click.

**A fetch is allowed to return nothing, and that has to be measured rather than
assumed.** Of the 7 open-channel DOIs, Springer/Nature landed one SI set and Elsevier
answered `no mmc found` for six — a fact about those papers, not a fetcher failure.
Re-scanning after the landing changed `documents_scanned` (1128 → 1134) and **every
row record zero times**: the paper twenty rows' citations pointed at does not make any
of our materials. Two rules follow from doing it: report the re-scan delta, and delete
an extraction that yields a 0-byte cache instead of leaving a file that looks like
evidence (one SI volume of that set is images only).
The delta is measured by `scan_diff.py`, not by eye: it ignores the wall-clock `at`
field, lists rows appearing/dropping/changing and the documents only the newer report
cites, and prints `verdict_gain: no - the batch changed no row record`.

## Every measurement is a tool

The rule the user set: **a number that was produced by a throwaway snippet is not a
verifiable number.** Any code written to measure something in this line has to end up
in `工作_si_main/` with a repo twin in `scripts/audit/`, be callable again with
arguments, and print a verdict line. Seven tools exist because of it, and each one
replaced a hand-run comparison:

- `scan_diff.py` — what did this batch buy (above).
- `parity_compare.py` — the clone-vs-machine assertion. It auto-detects which guard
  produced a report, compares only the fields that carry a verdict, and **excuses with
  a stated reason** the counters that depend on local working copies; `verified_rows`,
  `verbatim_found`, the cache corpus totals (DOIs / main / SI) and the three regression
  verdicts must be equal or it exits 1. A parity table a human reads is not a gate.
- `spotcheck_rows.py` — reads rows back **after** a write through the verifier's own
  `named_text()` resolver, so the check cannot drift from the thing it checks. Rows a
  rehearsal deliberately left unwritten count `unwritten`, never failed.
- `index_ls.py` — "what does the index hold for this DOI?" through `textindex` alone:
  sizes, 0-byte caches, `__SI-n` documents that have no cache of that part.
- `check_landed()` inside `entitled_pdf_batch.py --install` — the bytes are right and
  the document is wrong. A batch that passes header, size and SHA-256 can still install
  a frontispiece under the DOI it was asked for, so each file the batch lands is read
  back through `intake_identity.py --pages 2 --offline` and any verdict that is not
  `self-agrees`/`unproven` is printed with `verdict_identity`. Same call over a folder is
  the naming census: 143 documents → 112 self-agree / 10 unproven / 21 name-wrong.
- `condition_mismatch.py` — the fourth question (above): it turns each value the row
  stores into a number+unit pattern, asks a candidate document for it, and reports
  `present/total`; with `--hunt` it ranks the whole cached corpus for the values that the
  candidate does not print. Registered in `PRODUCERS` as a reader of `T.read_texts`.
- `fix_doc_ext.py` — a name is not a container. Section A of the regression opens
  every named document and compares its first bytes with `cofnames.MAGIC_BY_EXT`
  (`document_magic_checked` / `document_magic_mismatch`: 1369 checked, 4 mismatched
  on 2026-10-30 — Wiley SI published as DOCX and downloaded as `.pdf`, so 21 rows
  sat behind a file no extractor could read, and 8 of the 14 auto rows in that
  round came from the four that were repaired). The repair renames through
  `assert_canonical` and writes `_relabels_<date>_<hhmmss>_docext.json` with
  ROOT-relative `moves`, so section B counts those files as moved on, not deleted.

A read-back tool has to be registered in `naming_regression.PRODUCERS` exactly like a
writer — otherwise section H proves the writers while the tools that certify them
stay unproved (H is at **41 producers**: the 17, the durability trio, the eight
scripts that actually put files on disk — `fetch_elsevier.py`, `fetch_epmc_si.py`,
`fetch_springer_nature.py`, `normalize_names.py`, `fix_cache_doi.py`, `relabel_si.py`,
`check_zip_dupes.py`, `fix_doc_ext.py`, and the two outside-corpus doors
`epmc_name_candidates.py` / `intake_identity.py`. Those eight sat outside the contract while it
was being enforced, which is exactly how a file can wear the wrong extension for a
week and no gate notice).

**One producer can now have more than one required call** — the value may be a tuple,
and every name in it must appear. A single marker let a tool satisfy the contract with
`C.name_for` while it also walked a folder to answer "do we already hold this?":
`manual_download_sheet.py` is `('C.name_for', 'T.texts')` and `intake_identity.py` is
`('C.plausible_doi', 'T.texts')`.

**Present is not the same as readable.** Every guard so far asks whether a quote is
verbatim in a cached text; none of them asked whether someone holding only the
repository can open that file. Three tools own that question, and a batch ends with
the first of them:

- `repo_lint.py --strict` — the durability gate. Counts apart: untracked inside
  `_repo`, **a cache a written row names that the repo does not contain** (the only
  hard failure: gate 1 passes on your machine and reads as a missing file everywhere
  else), artefacts with no repo copy at all, commits not on a remote, and an
  empty-cache census. `clone_parity.sh` runs it as step 0 under `set -euo pipefail`,
  so the harness dies before cloning rather than reporting a short corpus afterwards.
- `repo_land.py [--apply] [--documents] [--caches]` — the repair. Never overwrites a tracked
  name, never invents one (`cofnames.parse_name` routes it), text caches land as
  plain git objects under `si_text|paper_text/working_backlog_<date>`, documents only
  when asked because they route through LFS; sha256-checked per file, `verdict_landed`.
  `--caches` is the fourth thing a batch can leave behind: the standing **answer**
  caches (`_crossref_bibsearch.json`, `_crossref_titles.json`, `_epmc_lookup.json`,
  `_epmc_namesearch.json`, `_epmc_si_manifest.json`) have no date in their name, so
  `--artefacts` cannot see them, and a "cached so it runs offline" promise is worth
  nothing in a clone that got the old answer set. They land at the path the repo
  already holds that name at (never a second copy beside the first) and are the one
  family `repo_land.py` may **overwrite** — a cache's newest copy is the union of the
  earlier ones, and the git log is its history. Forward-only: if the repo holds more
  answers than this machine, the item prints `REFUSED` and the run exits 1.
- A document landed twice is still one document. `repo_land.py --documents` put 21 SI files on the shelf **both**
  flat (`si/<doi>__SI.docx`) and inside a folder (`si/<doi>/<same name>`), and section A could not see it because its
  slot key contains the folder. It now counts per **shelf** (`document_in_two_places`, gated — `si_flatten.py --apply`
  is the repair: 2 moves + 21 dedupe + 0 conflicts) and reports, without gating, `document_on_two_shelves` = **84**
  documents that live in `papers/` and in `si/` at the same time — pre-flatten debt that needs a byte-compared
  manifest, not a verdict flipped in a guard run. Two lessons inside that repair: `si_flatten.py` re-planned its own
  `_intake_notes/` paperwork into `_intake_notes/_intake_notes/`, and `git rm` **refuses a file whose only record is
  the index** (`changes staged in the index`) — the answer is `os.remove` + `git rm --cached`, never `-f`.

- `retire_caches.py [--apply] [--undo --manifest <file>]` — deletion with a receipt.
  An empty cache is worse than none (it counts in the index and looks like evidence),
  so removal goes through here: it refuses any name a row cites, writes
  `_cache_retirements_<date>.json`, and section B of the regression counts a recorded
  retirement as "absent and accounted for" (`retired_by_a_manifest`) while a silent
  `rm` still turns `nothing_deleted` red.

## Where new documents can come from — and the two doors already measured dry

The corpus scan is spent (measured 2026-10-30: a re-scan left 10 queue rows,
`audit_verdict_filter.py` wrote `0 of 10 may be written`; the mention trail's 14
leads landed 0 bodies). The remaining 1565 rows / 1404 names need documents nobody
has, and there are exactly two unblocked outside doors.

**Door 1 — `epmc_name_candidates.py`: search Europe PMC's full text for the name.**
It is a front door, not an evidence step: EPMC answers "the string is inside", and a
mention is never a make. Only the `title-names-it` tier queues; `full-text-only` does
not unless `--include-fulltext`. Two things made the first version useless and both
are now rules of the tool:

- **the question has to match the name's shape.** Half of these "names" are whole
  descriptive sentences with a code inside them. `is_code()`/`code_blob()` classify
  every pool name as `label` (1184 names / 1308 rows), `core-token` (202 / 238 — ask
  only the longest adjacent code run, not the sentence) or `unsearchable` (18 / 19 —
  say so instead of querying). `--shape-census` prints that split before any network
  call, and it is the only mode that does not need `--out/--list/--review`.
- **the cache is keyed by the query, not the name**, and an ask counts as asked only
  when both halves (`hit_count` open + `hit_count_all` unfiltered) have answers. A
  `--dry` run writes no errors, and a raised exception returns
  `('raised %s' % type(e).__name__)` so one `SSL_ERROR_SYSCALL` against
  `www.ebi.ac.uk` cannot stop a 70-name batch.

Measured, 70 queries: 7 OA records, **0 queued**, 2 closed-source pointers, and
`labels EPMC returns zero hits for, open or closed: 62 of 70`. **Read that line before
spending another batch on this door** — EPMC simply does not know most of these codes.

**Door 2 — `epmc_si_lookup.py`: ask EPMC, per DOI, whether the SI is open.**
`fetch_epmc_si.py` has always taken its todo from `数据文件/_epmc_lookup.json`, and no
script produced that file, so the open SI channel could only ever re-fetch the DOIs
someone had looked up by hand. The lookup tool writes it (`pmcid / isOpenAccess /
inEPMC / hasSuppl`), classifies each answer as `fetchable (EPMC has the SI zip) /
in EPMC, no SI on it / indexed but not open / not in EPMC at all`, and never caches a
failed ask. Measured 2026-10-30 over 20 leads (14 mention-trail + 6 new bodies):
**0 fetchable**, 8 absent from EPMC, 11 indexed-not-open, 1 in EPMC without SI;
lookup 424 → 444 entries. `epmc_si_lookup.py` is deliberately *not* in `PRODUCERS`: it
names no corpus file and reads no text cache — registering it would dilute the contract.

## A manual batch of unnamed PDFs — identify before you land, and land before you report

When a person hands over `人工.zip` / `论文.zip`, the files have WeChat names, no DOI,
and `intake_identity.py`'s plain mode refuses them. `--identify` reads the document
instead of the filename, then `browser_intake.py --doi X --name f.pdf` pairs install
what is identified. The chain, each rung added because this batch broke it:

- **body floor** (`pdf_shape()`, ≥3 pages and ≥5000 characters) — a 1-page Wiley
  **preview sheet** prints its own DOI *and* its own title and passed every old test.
  It landed, was extracted, and only then was caught: same class as
  `wechat-wiley-chem.pdf`. Retract through `browser_intake.py --retract --doi … --apply`
  (takes the claim out of the ledger and deletes the installed copy; the person's
  original stays in the batch folder), then retire the cache through
  `retire_caches.py --name … --apply` — never `rm`, so section B sees a receipt.
- **the printed DOI must agree with the file's own article code**, then be strict
  (`plausible_doi`, imported so the two judges cannot drift): `10.1002/pen` is a regex
  cut short, `10.1039/b000000x` is an RSC template placeholder.
- **fold the Wiley double DOI before the external check**, so the identifier asserted
  and the identifier verified are the same one (`ange.` → `anie.`).
- **a 429 is not a disagreement.** Retry ladder `(0,4,9,18)s`, Europe PMC as a second
  index, and a dedicated `identity-unverified` verdict, so a caller-side rate limit is
  never reported as a document fault.
- **recover a spaced title from the text** when the filename ate the spaces
  (`two-dimensionalphthalocyanine`, `frameworkas`): compare letters+digits only, and
  fall back to a `TITLE:word AND word` query. That resolved the last two files.
- **`holding()` is per part** (`main`/`si`) through `textindex`: two of the "already
  here" DOIs held only the SI, so their bodies were new.

Measured: 21/21 identified (`identity-printed 17`, `identity-by-title 2`,
`front-matter-only 2`, `verdict_identity: yes`) → 7 installable → 7 landed, 0 refused
→ 7 extracted → **1 retracted**, 6 kept; 14 needed no landing. `scan_diff.py` says
what it bought: `documents_scanned 1272 → 1278`, `unique_mention_dois 273 → 274`,
one row changed (`[131] COF366-Zn`: 0 → 1 *mention*), `verdict_gain: yes` — and
`rows_with_a_making_hit` stayed **193**, so the batch wrote nothing: a mention is a
trail, and all 13 rows citing these DOIs already carry verbatim quotes.

**Answering "what still needs a person" is the sheet's job, and two of its own
outputs were invisible to it.** `manual_download_sheet.py` reads the intake ledgers as
a fifth source and asks `textindex` whether each landed body has an SI; if not the DOI
appears as `the body arrived by hand; this paper's SI has never been obtained`. It
could not appear before, because `gap_survey.py` only queues DOIs it had already failed
on. Measured: sheet 309 → **313 lines** (body 174 / SI **110** / CIF 29), **599 rows**
waiting, Wiley 152 / RSC **55** / ACS 49; the 4 new lines are this batch's RSC bodies.

The same argument applies to the sheet itself: `nodoi_hunt.py` writes
`_browser_queue_<tag>_<date>.json` and `nodoi_body_intake.py` writes
`_nodoi_body_intake_<date>.json`, and **neither was a source** — so a run could name 45
leads for a person while the sheet reported 242 of a completely different kind. A
reader comparing the two numbers would have concluded the trail work was already
booked. `load_trail()` is the sixth source and splits by the run's own status: `blocked`
(every open channel answered nothing) becomes a 正文 line in the main table;
`suspect-trail` (Crossref's title for that DOI has no COF context, so the DOI may name
the wrong paper) goes in **its own table**, `先核对，再花这一次点击`, carrying
`rows_pointed_at` and the title Crossref printed — a decision a person makes is not
booked as a download. Whether the lead still costs anything is asked through
`build_nodoi_mention_queue.holding()`, the same call the trail builder uses, so no two
tools answer "do we have this paper?" differently; a DOI whose body is on disk closes
itself. Measured: **45 named → 34 on the sheet** (26 blocked bodies + 8 to verify), 11
closed, sheet **313 → 333 lines** (body 194 / SI 110 / CIF 29); rows waiting stays 599
because a trail line carries a *count* of rows pointing at it, never row indices, and
the two are not summed. `verdict_trail_listed: no` with the missing DOIs exits 1.

## An entitled browser session: `entitled_pdf_batch.py`, and the traps in it

When a person has logged in through the institution's SAML, "can we get it" becomes
"which URL". Measured on Wiley with a live PolyU session: `/doi/pdf/<doi>`,
`/doi/pdf/<doi>?download=true` and `/doi/epdf/` all return the **viewer wrapper** —
51139 / 72301 B of `text/html` — even when entitled, while only
`/doi/pdfdirect/<doi>` returns `application/pdf` starting `%PDF-1.6`. Ask the link the
viewer itself loads, not the link the page prints.

The route is four commands, and each exists because the shorter version failed:

```
python 工作_si_main/entitled_pdf_batch.py --sheet <sheet.json> --kind main --publisher Wiley --limit 12 --js
#   paste it into the connected browser on a page of that publisher, then:
python 工作_si_main/entitled_pdf_batch.py --js-poll      # read the report back, save it
python 工作_si_main/entitled_pdf_batch.py --ingest <report.json> --date <tag> --install --apply
python 工作_si_main/extract_new.py --write               # then re-run manual_download_sheet.py
```

- **the connector waits 15 s**, so a synchronous 12-DOI loop is killed mid-flight and
  its report is lost. `--js` therefore starts the loop on `window.__entitled` and
  returns at once; `--js-poll` reads it back. `window.__entitled` alone is not a
  "running" flag: the guard separates running / finished-and-read /
  finished-and-not-read, because refusing on "array exists" made every later batch
  look dead, and clobbering an unread report throws away the (doi, sha256) pairs that
  prove which file belongs to which DOI.
- **a download folder is somebody's desk.** A file is accepted only when its SHA-256
  is in the page report **and** its bytes start `%PDF`/`PK` and are ≥10 KB. When the
  report itself is lost, `--harvest` sweeps `~/Downloads` — and the first version took
  every `PK` file, copying 1.26 GB of the person's own documents (two ~600 MB zips, a
  cover letter, a manuscript) into a project folder. It now takes `%PDF` only, and only
  files younger than `--max-age-minutes` (90): the only thing this route may reclaim is
  what it put there, minutes ago.
- **`--reconcile` installs nothing.** It only prints the NEW/HELD/DUP ledger; the
  install is the same `browser_intake.py` call without it. `--install` drives that call
  per landed file instead of printing twelve command lines for a person to paste, and
  `browser_intake.py` stays the only thing that writes to the shelf.

A DOI the corpus already holds must never reach the batch: `--js` reads the manual
sheet, whose lines already carry `closed_by` from `holding()`. Measured over four
batches: **46 bodies and 47 SI caches landed**, manual sheet **333 → 208 lines**
(body 194 → 79), rows waiting **599 → 244**. Four DOIs that answered `403` on the first
try answered `%PDF` on the second, so a refusal is retried before it is booked as work.

**One detached loop is not twelve.** After the three-state guard held, batch 6 sent
**45 DOIs in a single `--js` call** and all 45 came back — 191 MB, `refused: 0`, no
connector timeout, because the loop runs on `window.__entitled` and the 15 s budget is only
spent on the `--js`/`--js-poll` round trips. The size limit is the browser's patience while
*polling*, not the batch's. Measured across the session: sheet **333 → 157 lines** (正文
194 → **22**, and the Wiley body backlog is now empty), rows waiting **599 → 193**, files
already on disk but not counted **176**; `scan_diff.py` over the same run printed
`documents_scanned 1272 → 1383`, `rows_with_a_making_hit 193 → 201`,
`unique_mention_dois 273 → 284`, `verdict_gain: yes`.

**A valid `%PDF` for the requested DOI can still be the wrong document.**
`10.1002/anie.202081161` answered 1.2 MB of well-formed PDF that begins with the text of
`10.1002/anie.201916450` — it is that article's **frontispiece**, served under the new DOI
by the publisher's own link. Header, size and hash all pass; only the document's printed
first pages know. `--install` therefore runs `check_landed()` after `browser_intake.py`:
each file the batch just installed is read back with `intake_identity.py --pages 2
--offline`, and anything whose verdict is not `self-agrees`/`unproven` is printed with a
`verdict_identity` line instead of being left on the shelf. The same call over the whole
drop folder is the census to quote for "is the naming reliable?": of **143** documents,
**112 self-agree, 10 unproven (SI front matter that simply does not print a DOI — not an
error), 21 name-wrong**, and those 21 were re-read before any of them was called a
misfile — 8 print a DOI only from their **reference list**, which is a citation, not an
identity mark.

## Three ways the shelf went blind, and why each fix is a guard

A queue asked for downloads the corpus already had. Three independent defects, and
fixing any one of them alone would still have shown the wrong number:

1. **`textindex.build()` read only file names.** `si/<doi>/<publisher-name>.pdf` — the
   shape ACS/Springer drop — indexed under a stem nobody looks up (`ie2c03698_si_001`),
   so `index_ls.py` said `documents=0` for a 2 MB SI that was on the shelf. A file whose
   own name carries no usable DOI now inherits one from its folder **only when the whole
   folder name is a write-grade DOI** (`C.plausible_doi`, not the DOI-shaped
   `looks_like_doi`): folders are also named `SI_downloads` and `1022_batch`.
   10 documents re-attributed.
2. **`holding()` saw PDFs and text caches only.** A Word SI on disk read as "no SI", so
   a download got booked for it. It now reports one token per document type the index
   returns (`si-docx`, `si-cif`, …) — "do we have it" must not be answered twice, once by
   the index and once by an extension list.
3. **`extract_new.py` walked one level.** `glob('<folder>/*')` cannot see a subfolder, so
   47 SI documents had never been parsed and their text never reached the matcher. The
   extractor now asks the index for its work list (`T.all_paths()`, default folders
   `T.FOLDERS`) instead of hand-listing folders — a hand-listed folder set is exactly how
   "one level deeper" silently means "nothing at all". It also refuses, rather than
   overwrite, two documents of one DOI mapping to the same cache name (MOESM1/2/3), and
   prints them as `cache-name clashes=`.

Measured together (`scan_diff.py`, not vibes): documents scanned **1272 → 1325**, rows
with a making hit **193 → 195**, unique mention DOIs **273 → 283**, `verdict_gain: yes`.

The part that generalises: **a guard must not pin a corpus fact.** Section G of
`naming_regression.py` asserted that `10.1002/anie.202409250` has *no* body text — true
the day it was written, and a `verdict_rename_neutral: False` failure the moment the
entitled route fetched that body. A download succeeding looked like a rename regression.
The empty-answer fixture is now chosen from the index (first DOI with SI text and no
main) and the chosen DOI is printed in the report, so the assertion tests "a missing
half reads as missing" instead of "one paper's holdings are frozen at the day the test
was written".

## The abstract-matching path, kept honest

`代码_数据获取/resolve_dois.py` is the remembered title/abstract lookup. Run it in
an isolated folder: its inputs and outputs (`cof_data.json`, `doi_cache.json`,
`doi_map.json`, `dois.json`, `doi_report.md`) are **cwd-relative**, so running it
in the workspace root overwrites `数据文件/doi_map.json`. Sources are tried once
per name per source ever (`cache[name]['tried']`), and a source skipped for a daily
quota is **not** recorded — tomorrow's run continues where it stopped. Measured:
OpenAlex reached ~190 of 1588 names before the quota, the Semantic Scholar pass ran
1587 names in ~1.5 h, and the two together produced **7 candidate DOIs** for 1594
names, several of them clearly wrong. Score is title +5 / abstract +2 / COF-context
+1 / review −3; none of it is evidence of synthesis. Its output feeds the audit
chain, never the database.

## Handover

Report, in that order: rows with a product hit, rows corroborated by their own
values, the queued/refused split with reasons, the doi-printed vs Crossref-only
tier, the mention-trail fetch list, and rows absent from the corpus. Anything the
pipeline refuses becomes a named line in the review table with the reason — never
silently dropped, never written by loosening a rule mid-batch.

Then the two doors and the manual pile, each with its own number rather than one
combined claim: the EPMC name census (`labels EPMC returns zero hits for: N of M`,
because "the outside corpus is dry too" is a result a person has to be told), the
`epmc_si_lookup.py` split (fetchable / no SI / not open / absent), the intake-identify
verdicts per file (`identity-printed`, `identity-by-title`, `front-matter-only`, and
what was retracted), the `scan_diff.py` delta for the batch, the
`manual_download_sheet.py` line count split by 正文/SI/CIF with the rows waiting on it,
and inside that the trail split — named / on the sheet / closed by a body already on
disk — because 34 lines a person can act on and 45 leads a run named are different
claims about the same pile.

## Verify before shipping

`python 工作_si_main/naming_regression.py` (all three verdicts true; every script
that reads a cache must be registered in `PRODUCERS` — `scan_nodoi_corpus.py`,
`build_nodoi_jobs.py`, `build_nodoi_mention_queue.py`, the read-back tools
`index_ls.py` / `spotcheck_rows.py` and the durability trio `repo_lint.py` /
`repo_land.py` / `retire_caches.py` are, plus `audit_verdict_filter.py`, the two
outside-corpus doors `epmc_name_candidates.py` / `intake_identity.py` and
`manual_download_sheet.py`, 39 in total — and a producer's required call may be a
**tuple**, because a tool that names a file and also asks the index has to do both
through the modules; `epmc_si_lookup.py` is the deliberate exception, it names nothing
and reads no cache, so putting it in the list would dilute it); `FORBIDDEN` also refuses a
**frozen run stamp** — the literal `'at': '20` in any producer, because
`scan_nodoi_corpus.py` carried `'at': '2026-10-29'` on a run made 2026-10-30 and only
reading the JSON showed it. Prove that guard is not decoration by pointing it at the
pre-fix file: `git -C _repo show HEAD:cof-smiles-cleaner/scripts/audit/scan_nodoi_corpus.py`
must be flagged while the working copy reads clean), then
`python 工作_si_main/repo_lint.py --strict` to prove that every quote a row stores is
readable from the repository and not only from this machine, then
`bash 工作_si_main/clone_parity.sh` — which runs that lint as its step 0, then both
guards in the clone *and* locally, and hands the pairs to `parity_compare.py`, so the
script itself fails when a verdict does not reproduce; a parity table nobody asserts is
decoration. **Run it after the commit**: the "clone" is `git clone` of HEAD, so a batch
that is only staged reads as a corpus that lost 6 main caches and 39→37 producers, and
the failure is the harness's own, not the data's (measured 2026-10-30: staged-only →
`FAIL G_index.corpus.main 798 vs 792`; committed → both verdicts pass). After a write, `rowdiff_backup.py` against that write's own backup, then
`spotcheck_rows.py` to read the rows back through the verifier's resolver, then land
anything the lint called local-only with `repo_land.py --apply`, and commit and push to
both remotes.

**A guard that prints red and exits 0 is not a guard.** `naming_regression.main()`
returned 0 whenever `verdict_rename_neutral` and `verdict_intake_registered` held, and
`verdict_writer_contract` was never in the exit code — so `nodoi_hunt.py`, which books
steps by exit status, recorded a red section H as "this step passed". All three verdicts
now set the exit code (measured: with the volume rule deleted, `verdict_writer_contract:
False` **and** `exit=1`; restored, three True and `exit=0`). Keep the resolver's
acceptance test a function (`accept_hit`) rather than inline code, so section H can
assert it: 6 checks, one control case plus the five false positives that were actually
live (volume-less preprint, author-less SI object, wrong first author, truncated DOI,
SI-DOI fold). Negative-test a new rule by breaking it and watching exactly one check
flip — a rule nobody broke is a rule nobody proved.
