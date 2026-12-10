---
name: cof-body-audit
description: Retrieve verbatim synthesis-paragraph evidence for COF rows from paper bodies, score it (auto / review / fix / conflict / defer / none), and write evidence-gated DOI provenance into 数据文件/cof_data_smiles_dois.json with a timestamped backup. Use when auditing unsourced DB rows, re-checking a paper's recipe against the stored conditions, or deciding whether a DOI may be marked synthesis-verified.
---

# COF Body Audit

Turns paper text into DB provenance. A row is only written when the paper's
own words — typed out, not paraphrased, not from the abstract — name the
material and give the recipe. Everything else is reported, never guessed.

Canonical code lives in the workspace, not here (the wrappers in `scripts/`
call it), so auditability and the live pipeline never diverge:

| Stage | Canonical script | Output |
|---|---|---|
| dedupe a delivered zip | `工作_si_main/check_zip_dupes.py --zip <file>.zip` | `数据文件/_zip_dupes_<date>.json`; nothing lands that is byte-identical to the corpus |
| intake a landed batch | `工作_si_main/normalize_names.py --dirs <folder> --as SI` | plan; `--apply` renames + dated manifest |
| audit the `--as SI` claim | `工作_si_main/check_kind_guard.py --dir <folder>` | `数据文件/_kind_guard_<tag>.json`; SI-vs-article overlap plus both SI-header spellings, exit 1 only on a no-header ~1.0 hit |
| register the batch folder | `工作_si_main/textindex.py` `FOLDERS` (one line) | without it `reconcile_si.py` calls the batch "no SI" and the queue re-downloads it; `naming_regression.py` section J gates this |
| extract what is missing | `工作_si_main/extract_new.py --write` | `<doi>__main__mu.txt` / `<doi>__SI__mu.txt` |
| retrieve + score (body) | `工作_si_main/audit_body_candidates.py` | `数据文件/_audit_body_candidates.json` |
| build write jobs (body) | `工作_si_main/build_body_jobs.py` | `数据文件/_audit_body_apply.json` |
| retrieve + score (SI) | `工作_si_main/si_probe.py` | `数据文件/_si_probe_20261028.json` + `工作_si_main/text_si/` |
| build write jobs (SI) | `工作_si_main/build_si_jobs.py` | `数据文件/_audit_si_apply.json` |
| cut a quote for a multi-step paper | `ROWS=<idx,…> DOI=<doi> SRC=si 工作_si_main/cut_si_jobs.py --out …` | jobs whose paragraph *makes* the row's material; rows where it is only an ingredient are printed as refusals, not packaged |
| find papers for rows that carry no DOI at all (off the batch line: it answers "which of our own 800 DOIs made this?", no download needed) | `python 工作_si_main/scan_nodoi_corpus.py --out 数据文件/_nodoi_corpus_scan_<date>.json` | rows whose name appears in a cached document as a *product*, plus the vetoed-sentence counts and the mention-only/absent tallies |
| package those leads for the gates | `python 工作_si_main/build_nodoi_jobs.py --scan … --gate2 … --jobs … --table …` | `_nodoi_lead_jobs_<date>.json` (rows that pass gate 1's own tests *and* gate 2's identity verdict) + `_nodoi_lead_review_<date>.md` with every blocked row and the reason |
| verify + write | `工作_si_main/apply_body_audit.py` | DB + `数据文件/cof_data_smiles_dois.json.bak_<stamp>` |
| prove the document is the DOI it claims | `AUDIT_JOBS=<jobs> AUDIT_SRC=si 工作_si_main/verify_job_doi_identity.py` | `数据文件/_identity_<tag>.json`; exit 1 blocks the write |
| re-check every stored quote | `工作_si_main/verify_evidence.py` | `数据文件/_evidence_verify_<date>.json` |
| rebuild missing text | `工作_si_main/extract_all_pdfs.py --write` | `<doi>__main__mu.txt` |
| check the naming contract | `工作_si_main/normalize_names.py` (no flags) | plan + validation line, no renames |
| prove a rename changed nothing | `工作_si_main/naming_regression.py` | `数据文件/_naming_regression_<date>.json` |
| repair a wrong `__main`/`__SI` label (off the main line: it answers a corpus finding, not a batch) | `工作_si_main/relabel_si.py` | plan + `_relabels_<date>.json` + DB backup + the relabelled rows |
| move a cache to the DOI its own text proves (same off-line class) | `工作_si_main/fix_cache_doi.py --from <doi> --to <doi>` | refuses without a Crossref match; `_reattribute_<date>.json`, `--undo --manifest` |
| sync the machine DB into the repo copy | `python 工作_si_main/repo_land.py --db [--apply]` | row-index diff plus the fields that moved; refuses a row-count mismatch; the repo copy is the one a clone verifies |
| land the manifests and reports a clone reads | `python 工作_si_main/repo_land.py --manifests [--apply]` | every family in `MANIFEST_PATS` (`_relabels_*`, `_reattribute_*`, `_cache_retirements_*`, `_si_flatten_*`, `_corpus_cleanup_*`, `_naming_regression_*`, `_evidence_verify_*`, `_cif_queue_*`) plus `REPORT_PATS` (`_parity_*.txt`, `_repo_lint*.txt`) into `data/audit_<date>/`; a same-named file with other bytes lands under `__<sha8>` so both accounts survive |
| land the documents a clone cannot open | `python 工作_si_main/repo_land.py --documents [--apply]` | LFS-routed; SI goes where `si_flatten.landing_target` puts it, never into a fresh `si/<date>/` batch |
| inventory + fetch crystallographic files | `python 工作_si_main/cif_fetch.py [--queue]` / `--from-zip <zip> --doi <doi> --apply` | `<doi>__SI-<n>.cif` beside the SI it ships with; the part number continues the package's own numbering |
| take the batch folders out of `si/` | `python 工作_si_main/si_flatten.py [--apply]` | one shelf, a folder per paper that holds more than its SI, `si/_intake_notes/<batch>/` for files with no DOI anywhere; moves are `git mv`; `_si_flatten_<date>.json` |
| decide which paper files may be deleted | `python 工作_si_main/corpus_cleanup.py [--apply]` | per file: stored elsewhere (delete), failed the document check (delete unless sole copy), not verified (keep); `_corpus_cleanup_deleted_<date>.json` with a sha256 and the surviving counterpart per removal; `--correct` stops claiming deletions that were reverted |

That order is the workflow, not a suggestion: a batch goes **land → name →
extract → score → jobs → write → re-check**, and each step reads only the output
the previous one was supposed to produce. Text is never extracted from a file
whose name does not say `__main` or `__SI` — `extract_new.py` refuses it and
tells you to intake it first, because "which half of the paper is this?" is a
decision that belongs in a manifest, made once, where a person can review it.

Names are not decoration — they are how a reader knows whether a file is the
article or its SI, and which extractor produced a text cache. `cofnames.py`
builds and parses `<doi with / as _>__main|__SI[-n][__mu|docx|layout].<ext>`;
`textindex.py` answers "where is this DOI's text" for every folder at once,
best extraction first (`mu` > `docx` > `layout`). Nothing else should glob the
corpus. Legacy spellings still parse, so pre-2026-10-28 caches stay readable, but
new files are written through these two modules only — and writing is guarded:
`cache_path()` / `write_cache()` derive a cache name from the document it was
read out of, `assert_canonical()` raises `BadName` for anything that would add a
new spelling, and `naming_regression.py` section H checks that every producer
still obeys it.

A written quote now names its own source: `paper_evidence.text_file` holds the
cache it was matched in (`10.1039_x__main__mu.txt`), so a row carries
DOI → article-or-SI → extractor → quote, and `verify_evidence.py` opens that file
before searching anything else. Rows written before 2026-10-28 have no such field
and fall back to the search. Section I of `naming_regression.py` used to count the
`__main` caches whose text is in fact the SI (94 DOIs on 2026-10-28, 74 of them
quoted as `pdf-body`); `relabel_si.py` repaired it — 98 DOIs, 390 files renamed to
`__SI`/`__SI-<n>`, 77 rows relabelled `pdf-body` → `pdf-si`, section I now reports
0 conflicts, and 77 rows carry `text_file` that `verify_evidence` finds 77/77. The
rule that came out of it: **a label is only as good as the file it points at**, so
a kind is decided by the document's own first lines and by its text, never by the
folder alone.

Every quote must stay findable after the fact: the text caches are committed to
the repo (`_repo/cof-smiles-cleaner/paper_text/`, `papers/*.txt`, `si_text/`), so
`verify_evidence.py` re-runs on a fresh clone — and that clone is not a hope, it is
a command: `bash 工作_si_main/clone_parity.sh` clones `_repo` with LFS pointers only,
takes the DB and every script from inside that clone, runs `naming_regression.py`
and `verify_evidence.py` there, and copies the two reports back as
`*_clone_test.json` into the folder named by `OUT_DIR` in that script — which moves
with each batch (`data/audit_20261029/` now; the previous batch's pair stays where
it was written, so the table can be re-measured without losing what it claimed).
Run it after any change that touches names, labels, the caches or the rows written,
bump `OUT_DIR` for the new batch, and compare its verdicts/counts to the machine
report: the totals must be character-identical, and a section that counts less in
the clone has to be explainable by "a clone holds less" (write that explanation into
`REPRODUCING.md`, don't leave it as a diff, and refresh the parity table from the
reports just measured rather than from the numbers in the prose). The DB half of
that claim is a tool too: the writer edits `数据文件/cof_data_smiles_dois.json` but
a clone verifies `data/cof_data_smiles_dois.json`, so `repo_land.py --db` diffs the
two by row index (never by `cof_name`/`paper_doi`), prints which fields moved, and
refuses a copy when the row counts disagree. The manifests are the same claim in
another form: section B explains a renamed-away name by reading the manifest that
recorded the move, so `repo_land.py --manifests` lands every manifest and report
family it knows (`MANIFEST_PATS` + `REPORT_PATS`) that the repo lacks (never
overwriting: a same-named file with different bytes gets a `__<sha8>` suffix). On
2026-10-29 skipping that step made a clone read six Science renames as deletions.
Rows that were marked verified without a stored quote cannot survive that check;
re-score them instead of trusting the label.

The corpus has a shape, and two tools keep it: `si_flatten.py` holds `si/` to one
shelf (a batch folder answers "when did we download this", which nobody asks; the
name already carries the DOI, and a paper with more than one item gets a folder so
its SI and its CIFs stay together), and `corpus_cleanup.py` holds the paper folders
to one copy per document. Both are measurements that happen to move bytes, and both
are index-neutral by construction — the numbers to quote are `textindex.summary()`
before and after, plus `naming_regression.py`'s three verdicts. Cleanup deletes
only what it has re-hashed against a counterpart, or what fails the document check
and is not the sole copy; "not verified yet" is a keep, never a delete.

One hazard belongs in any tool that walks these folders: `论文文件/papers` and
`代码_数据获取/papers` are links into `_repo/cof-smiles-cleaner/papers`, and
`os.path.islink` does not report a Windows reparse point, so a recursive walk
descends into the repository and reads its tracked PDFs as local duplicates. That
cost 1264 deleted repo files on 2026-10-30 before `git status --short` said so and
`git restore` undid it. Resolve a realpath and refuse anything that enters `_repo`
or leaves the project, prune *and report* those folders, and never let a file be
its own twin (`os.path.samefile`). A deletion cannot be undone — only the account
of it can be corrected, which is what `corpus_cleanup.py --correct` is for.

## Run it

```bash
# 1. score every queued row that has body text; rows already
#    synthesis-verified are skipped automatically
python .claude/skills/cof-body-audit/scripts/audit_body.py

# 2. force a re-score of already-verified rows
python .claude/skills/cof-body-audit/scripts/audit_body.py --include-verified

# 3. build jobs from the surviving auto rows, dry-run, then apply
python .claude/skills/cof-body-audit/scripts/apply_audit.py
python .claude/skills/cof-body-audit/scripts/apply_audit.py --apply --show-quotes
```

The SI pass uses the same matcher over SI text, so it settles the rows the body
could not (`none` / `review` / `defer`). Point it at a downloaded batch and give
the writer the SI job file:

```bash
SI_DIR=工作_si_main/si_20261027b/SI_downloads python 工作_si_main/si_probe.py
python 工作_si_main/build_si_jobs.py
AUDIT_JOBS=数据文件/_audit_si_apply.json AUDIT_ROUND=si_audit_20261028 \
  python 工作_si_main/apply_body_audit.py            # dry run
AUDIT_JOBS=数据文件/_audit_si_apply.json AUDIT_ROUND=si_audit_20261028 \
  python 工作_si_main/apply_body_audit.py --apply
```

Jobs carry `"src": "si"`; the writer then looks the quote up in that DOI's
`__SI` text caches (`textindex.read_texts(doi, SI)`) and stamps
`paper_source='pdf-si'`.
Everything else — verbatim, coverage, name, pairing — is the same gate.

`apply_audit.py` writes only what is in `数据文件/_audit_body_apply.json`; build
that file from the candidate statuses you actually intend to write. Dry run is
the default and prints `(dry run — nothing written)`.

## Repairing a mislabelled kind (`relabel_si.py`)

When the audit shows a file named `__main` whose text is the SI, do not hand-edit
names and do not patch rows. The tool re-derives the conflict set from the corpus
(three signals: anchored SI header, ≥0.90 containment in that DOI's `__SI` cache,
≥0.60 of that DOI's `__SI.pdf` first pages inside the `__main` cache — each with an
article veto, so a body-heavy article is never its own SI), writes a plan with the
evidence string per file, and applies the two halves separately:

```bash
python 工作_si_main/relabel_si.py                     # plan -> 数据文件/_relabel_si_plan_<date>.json
python 工作_si_main/relabel_si.py --apply-rename      # files, manifest _relabels_<date>.json
python 工作_si_main/relabel_si.py --apply-db          # rows, after a timestamped DB backup
python 工作_si_main/relabel_si.py --undo --manifest 数据文件/_relabels_<date>.json
```

Two rules worth remembering from the run: the SI **part number follows content**
(which existing part is this text?), never the next free slot, and PDFs claim their
part before caches so a DOI's `__mu` and `__layout` of one document stay on the same
number; and a row moves only when **its own quote** is found verbatim in a file the
plan renames — everything else is reported, not rewritten. After applying, re-run
`verify_evidence.py` and diff against the backup **by row index** (never by
`(cof_name, paper_doi)`: >1000 rows have an empty DOI and collide). The repair
changed no quote: totals stay 670 / 233 / 7, and only the body/si attribution moves.

## The gate (all must hold)

1. Source text exists for the DOI: the article's `__main__mu.txt` for body
   evidence, one of its `__SI…__mu.txt` / `__SI…__docx.txt` dumps when the job
   says `"src": "si"`. Which folder and which file that is — working caches or
   the repo copies — is `textindex.py`'s business, not the caller's.
2. The quote is **verbatim** after `clean()` + whitespace squashing; coverage
   against the body ≥ 0.8; quote ≥ 80 chars.
3. The row's COF name appears in the quote.
4. The quote contains a synthesis verb and a reaction condition.
5. No other COF name sits between ours and the conditions (`binds_ok`).
6. Stored temperature and stored time are witnessed **in the same sentence**
   (`paired`) — otherwise the time is usually a drying or Soxhlet step.
7. The document the quote came from is the paper the job's DOI names —
   `verify_job_doi_identity.py`, run between the dry run and `--apply`, exit 1
   means block. A job passes on any of: the DOI printed in the document, the
   row's `paper_title` in its first 800 characters, or Crossref's title for that
   DOI in its first 1200 (the last only when the first two both failed, and it is
   listed separately in `verified_by_crossref` because it is the weaker claim).
   **A DOI inside a reference list is not a mark**: an occurrence at or after the
   document's own References/Bibliography heading, or behind a
   `<journal> <year>, <volume>, doi:` citation tail, is reported as
   `cited-in-reference` and discarded — every paper cites other papers. This rule
   is what caught, on 2026-10-29, a cache named for
   `10.1038/s41467-020-15918-1` whose only occurrence of that DOI was reference S9
   while its cover page was `10.1021/jacs.0c05970`'s SI.

Only then: `paper_match='synthesis-verified'`, `paper_source='pdf-body'`,
`paper_evidence={quote, source, coverage, section, round}`.

## Statuses

| Status | Meaning | Action |
|---|---|---|
| `auto` | recipe found, values agree, gate passes | write after dry run |
| `skip` | already `synthesis-verified` | leave alone |
| `review` | recipe-like text, but values or witnesses incomplete | read it, then promote by hand if sound |
| `fix` | recipe found and values **differ** from the DB | decide: DB typo, other source, or new record |
| `conflict` | several COF names compete for the same conditions | never auto |
| `defer` | "according to previous report / following earlier literature" | never auto; the recipe lives in another paper |
| `none` | no usable body evidence | needs SI or manual work |

Genuine divergences are not silently overwritten. Under the project rule
"同名不同配方，增加新的实验条件作为新一条数据", a second real recipe becomes a
second record; only an obvious typo in the same paper is corrected in place.

## Hard rules

- Never let an abstract mention set a DOI. `witnessed` exists precisely to
  stop that; abstract windows kept reappearing as `auto` before it was added.
- Never write a condition the paper did not print. Leave `null`.
- Never type institutional credentials anywhere. EZproxy is driven by the
  user's own browser session.
- Back up before writing: `apply_audit.py` copies the DB to
  `...json.bak_<YYYYmmdd_HHMMSS>` first. Verify after writing that only the
  intended indices changed.
- Missing SI does not block the audit. A verbatim body paragraph is already
  enough; SI only upgrades the evidence to the full per-material recipe, and
  it writes `pdf-si` rather than `pdf-body` so the source stays traceable.
- **An `--as SI` intake claim is the operator's, not the corpus's.** Before any
  row from such a batch is written, run
  `python 工作_si_main/check_kind_guard.py --dir <the intake folder> --out 数据文件/_kind_guard_<tag>.json`:
  it measures every landed file's cache against that DOI's article cache
  (`cofnames.overlap`, same-document 0.38–0.97, different documents 0.01–0.30) and
  reads the file's own first line for an SI header, strict or page-marked. The
  2026-10-28 downloads measured 145 files with a maximum of 0.344 and no ~1.0 hit,
  so their `pdf-si` labels held. A file at ~1.0 with no header anywhere is an
  article downloaded and named as its SI — the mistake `relabel_si.py` repairs.
- **The measurement is the tool, not a one-off snippet.** The first version of this
  guard was a heredoc that compared `str(entry)` of `textindex.entries()` tuples
  against itself: it printed "0 suspects" because every path it opened was wrong,
  and the "max 0.14" it reported was quoted into two documents before it was
  checked. `check_kind_guard.py` prints its own denominator (documents measured,
  files with no cache, files with no article to compare against) so a silent zero
  is impossible; when a number in this skill came from a script, the script is
  named next to it.
- **A high overlap is a question, not a verdict: read the file before you rename
  it.** The ACS batch that landed the same afternoon broke the band once —
  `10.1021/jp807692w` at 0.385 — and it was not a mislabel: the file is the
  publisher's 1-page SI cover, which reprints the article title and author list,
  so it shares the article's vocabulary by design; its six siblings are the
  Figure S1–S6 sheets at 0.046–0.097, and the cover's own first line says
  "Supporting Information". The header wins over the shingle count. Record the
  judgement (`数据文件/_acs2_kind_guard_20261028.json`) so the next run does not
  re-litigate a file it cannot misread any other way.
- **A file name's DOI is a claim, and a reference list is not corroboration.**
  Scores and jobs inherit the DOI from the name, so gate 2 must be read as
  checking the *document*, not the string. If a batch's identity evidence is one
  DOI occurrence, look at where it sits: `cited-in-reference` means the file is
  some other paper. Then `fix_cache_doi.py --from … --to …` moves the cache (and
  its plan refuses unless Crossref matches the document's own head for `--to` and
  refuses to match for `--from`), and the rows are listed for a person — **a
  DOI already written into the database is withdrawn only by the user**, never by
  the pipeline. Prepare the rehearsal instead of applying it: rewrite the jobs'
  `doi`, run gate 1 dry (`_apply_whatif_*.log`) and gate 2 (`_identity_whatif_*.json`),
  and hand over the accepted/rejected counts and the field-level delta. When the
  go-ahead arrives, write in two passes — DOI/source/quote first, then the same
  jobs carrying a `note` field so `audit_notes` records the withdrawal and who
  approved it — and run gate 3 against the backup before *each* pass; the second
  one must report exactly one changed field (`audit_notes`).
- **Re-scoring an already-verified row needs `si_probe.py` in corpus mode.**
  `SI_DOIS=<doi>[,…] python 工作_si_main/si_probe.py` reads the DOI's SI cache out
  of `textindex` instead of an intake folder, and it must include rows that are
  `synthesis-verified` but store no quote — otherwise the filter drops exactly the
  rows that need re-evidence and the run returns 0 rows, which looks like "nothing
  to do" rather than "filter too tight".
- **A quote that is verbatim is not automatically bounded: it can end with the first
  word of the block that follows it.** Measured 2026-10-30, row 2371. Gate 1 matched
  `... washed with tetrahydrofuran (THF, 3 × Fig.` at coverage 1.0 — the string *is*
  in the cache — because a layout extractor splits `Fig. 1.` at the period after the
  number and glues the caption's leader onto the tail of the recipe above it. The
  database would have stored a figure caption's opening as a synthesis procedure.
  `cut_si_jobs.py` now carries `CAPTION_START` (the run stops before a caption/scheme
  leader) and `CAPTION_TAIL` (a leader stranded at the end is trimmed, and the job
  records `caption_tail_trimmed` so the trim is visible, not silent), and
  `noquote_jobs.hold_reason()` holds any such row for a human as its fourth
  conservative veto, importing the same regex so the two tools cannot drift.
- **Before asking for approval of a write, send the queue to an independent reader, and
  make that read a step rather than a courtesy.** `audit_verdict_filter.py --jobs <queue>
  --verdicts <table> [--verdicts <table2>] --out <writable queue> --review <table>` turns
  the reader's PASS/HOLD/FAIL rows into the file gate 1 is pointed at. It re-runs gate 1's
  verbatim test on every PASS, treats an unjudged row as not-passed, and holds a whole
  `(cof_name, DOI)` sibling group when two readers split on it - the same sentence about
  TTT-DTDA COF was passed once and held once on 2026-10-30, and picking by row order would
  have buried that. It also drops a `note` the row already stores, because the writer
  appends notes and a re-cut round would otherwise duplicate the sentence in
  `audit_notes`.
  Hand a fresh agent the jobs file plus the row indices and five questions — is the
  quote verbatim in the named cache; does the sentence *make* this material rather than
  use it; is it the same whole-token material as the row's name (not a -COOH / -SO3H
  sibling, not the protocol-in-parentheses variant of the same COF); do the quote's
  numbers contradict the numbers the row already stores; and what tier says this
  document is that DOI (printed DOI before the reference list / title+journal /
  nothing). It reads the sentence the way a person would, which is the one thing no
  gate does: on 2026-10-30 this is what caught row 2371 after three gates passed it.
- **A probe hit is not yet a quote: in a two-step paper the best-scoring paragraph
  is usually the *next* step.** `si_probe.py` matches "name + conditions in one
  paragraph", and `Synthesis of H3PO4@X. … was added 100 mg of X` satisfies that for
  a row named `X` while X is its starting material — writing it would paste a
  post-synthesis step's recipe onto the earlier material. `cut_si_jobs.py` is the
  fix: it cuts a sentence run only where the name is the product (procedure heading
  that names it, or after a making-verb such as `to give` / `yielded` / `was dried
  to produce`), matches names as whole tokens (`GS-COF-1` is not inside
  `GS-COF-1-COOH`), and prints the rows it refuses instead of packaging them. One
  heading serving two products is legitimate — one pot, same conditions, one record
  each — so it never de-duplicates by paragraph.
  Its vocabulary has since learned three spellings the 2026-10-29 no-quote pass
  showed it was missing, each a *making* sentence the cutter called a mention:
  the mirrored passive (`TpPa-Gly was synthesized by suspending …`, name in
  subject position, verb immediately after), the bare heading
  (`TPB-TP-COF (1): A Pyrex tube … was charged with`, name + colon + procedural
  text), and a name-only sentence whose next sentence is the procedure
  (`T-COF 3.` / `In a 20-cm-long Pyrex glass tube …` — BOUND splits them because
  the procedure starts with a capital). It also stopped taking the *longest*
  cache: `T.texts()` returns them in the index's own priority (`mu` > `docx` >
  `layout`), and for `10.1021/jacs.9b06219` the longest is the two-column
  `layout` dump whose sentence reads "… backbone of g-C18N3-COF leads to higher
  efficiency", while the `mu` dump of the same article has "the target COF
  g-C18N3-COF was prepared by the reaction of TMTA". Interleaved columns are not
  more evidence. With the fix, the 7 rows the old bug (an undefined `m` in the
  refusal branch) had hidden re-measured as 6 real cuts and 1 genuine refusal.
- **The queue of rows that store no quote is its own pass.** `noquote_rows.py`
  lists them (403 rows / 111 DOIs on 2026-10-29), `noquote_evidence.py` re-scores
  each against the caches the index hands over, `noquote_jobs.py --cut-check`
  packages only the `auto` ones after the cutter confirms the material is *made*
  there (and holds defer wording, publisher banners, figure labels and masthead
  bleed), and `noquote_review.py` writes the human table with every blocked row
  and its reason. All four read through `textindex`; none writes the DB.
- **Searching the corpus we already hold beats queueing downloads, but the scan
  needs stricter sentences than the cutter does.** `scan_nodoi_corpus.py` walks the
  ~1100 cached documents for the rows that carry no DOI, and it is the same role
  grammar pointed in reverse. It carries four vetoes a packaged quote does not
  need, because a lead here goes to a person rather than through two gates: the
  reference-list rule borrowed from gate 2 (`cited-in-reference`), a
  journal-year-volume citation *inside* a sentence (`2020, 132, 12260 - 12267 …
  yielded sp2c-COF quantitatively` is another paper's result), the publisher's own
  download watermark (`Downloaded from pubs.acs.org … COF-X was obtained` is not
  authors' prose), and `DEFER`. Two more rules keep the product test honest: a
  making verb only counts when little but an object stands between it and the name
  (`the simulated PXRD pattern obtained by AA stacking model … and Amorphous TAPT-PA`
  is a mention), and the mirrored passive (`X was obtained by the condensation of A
  and B`) only counts while the name is still in subject position — otherwise
  `the turnover frequencies … of TAPP(Co)-B18C6-COF were obtained` reads as making
  the COF. Measured on 2026-10-29: the four vetoes threw away 854 sentences, the
  product test kept 231 rows as leads, 101 of them corroborated by the row's own
  condition values, and `build_nodoi_jobs.py` queued 78 of those 101 (62 DOIs) after
  gate 1's literal-name/length/coverage tests and gate 2's identity verdict blocked
  the other 23 — 7 rows on 5 DOIs whose cache prints no DOI at all.
- **The abstract-matching lookup produces a download queue, never a write.**
  `代码_数据获取/resolve_dois.py` searches OpenAlex (`title.search` then the full-text
  pass) → Crossref → Europe PMC → Semantic Scholar for each `cof_name`, scores title
  +5 / abstract +2 / COF-context +1 / review −3, and writes `doi_map.json` +
  `doi_report.md`. It reads `cof_data.json` and writes its outputs **relative to the
  current directory**, so run it in its own folder with a seeded copy of
  `数据文件/doi_cache.json` and `reviewed_doi_overrides.json` — otherwise it clobbers
  the curated `doi_map.json`. Its cache records one attempt per source *ever*, but a
  source banned for the day is skipped **without** being recorded in `tried`, so 1482
  of 1594 names had only ever seen Crossref + Europe PMC and an OpenAlex re-run does
  reach them; names that already have a `best` are skipped. A hit here means "go get
  this paper and read its synthesis section", because an abstract sentence is not
  evidence that the material was made in it.

## Known traps

Each of these was a live false positive; the guard that now handles it is in
parentheses. Full list: `references/evidence-trap-list.md`.

- `3D-CuPor-COF` inheriting `3D-Por-COF`'s 120 °C / 7 d (`binds_ok`).
- `Py-DBA-COF 2` inheriting `Py-DBA-COF 1`'s recipe (`binds_ok`, hyphen-aware
  name boundaries so `Py-COF` never matches inside `DPPT-Py-COF`).
- Abstract-only windows (`witnessed`).
- `dried at 120 °C for 12 h` donated to a room-temperature synthesis (`paired`).
- `180 oC` written with a letter o, and `heated for three days` in words
  (`TEMP_RE`, `TIME_H` + `TIME_W`).
- Figure captions describing an `8 h` reaction (`CAPTION`).
- SI "Typical procedures for the cycloaddition …" catalytic runs whose 25 °C /
  12 h was read as the COF's own synthesis (`CATALYSIS`).
- `synthesized according to the reference [1]` (`DEFER`).
- Two different PDFs under one DOI stem: an RSC/Elsevier SI downloaded as
  `<doi>.pdf` used to land in the *body* cache as `<doi>_mu.txt`, right next to
  the article's own, and a plain `<doi>_SI.txt` layout dump sorted before the
  `<doi>_SI_mu.txt` a quote was really taken from. The name now settles it —
  `__main` vs `__SI`, `__mu` vs `__layout` — and `textindex` returns each kind
  separately, best extraction first. Two residual cases are handled by rule
  rather than by hand: a bare `<doi>.txt` in a mixed folder, and a file whose
  name says one thing and whose first lines say another — `normalize_names.py`
  now reads the header ("SUPPORTING INFORMATION…" at the top of page 1 or of a
  dump) *before* it believes the folder, so intake cannot repeat it.
  Existing damage was counted and then repaired: `naming_regression.py` section I
  listed 94 DOIs whose `__main` cache was the SI's text, because the PDF in
  `papers/` was itself the SI (`relabel_si.py` found 4 more and ended at 98 —
  390 files, 77 rows). Quotes taken from them were verbatim and their SI is a legal
  source, so the evidence always held; the `pdf-body` label did not.
- A mislabel repair can manufacture its own false positive: comparing "the SI's
  first pages against this cache" flags an RSC article whose experimental section
  lives in the body (`10.1039/c9nr08007d` — 0.74 of its SI's opening is in the
  article text). The fix is a veto, not a threshold: only call a file the SI when
  it matches the SI's opening *better than* the copies that still look like the
  article, and re-run the decision as each confirmed SI leaves the pool of files
  that still look like the article.
- A publisher's guest-download stamp glued into the sentence it precedes. ACS text
  layers produce `Downloaded from pubs.acs.org/… by guest on 26 October 2026 S-14
  2.5 Synthesis of COF-TpU and COF-TpTU Synthesis of COF-TpU.` as **one** sentence,
  because the stamp has no full stop that ends it. Three consequences, all found on
  `10.1021/acsami.0c04957`: `focused_start` fell back to 0 and the stamp became the
  first words of the quote (`BANNER` + a `HEAD_AFTER` boundary fallback);
  `cut_si_jobs.py` anchored its product-heading test at `^\s*`, saw a banner, called
  every name in that sentence a plain mention and **refused the recipe that is in
  the document in full** — while accepting the neighbouring row, i.e. inverted from
  the truth (`head_span()` searches for the period *from the heading*, since the
  banner itself contains periods); and the value-pair window did not pull back to
  the name. The stamp is spelt once, as `audit_body_candidates.BANNER`, and the
  other two tools import it — three tools have to agree on where it ends, and three
  spellings drift.
- A recipe given by internal cross-reference. `Similar procedure to the synthesis of
  COF-TpU was used except that …` is verbatim, the material really is made here, and
  there are no numbers to hit — so it used to score `conflict`. `DEFER_INTERNAL`
  (`similar procedure` / `same conditions` / `as described above` / `except that the
  amount`) scores it `review` instead, and `noquote_jobs.py` attaches an automatic
  `audit_notes` line saying the temperature and time are inherited, not printed.
  This is distinct from `DEFER`, which points at *another paper* and is not
  checkable at all.
- A production rate read as a reaction time: `41 mg h-1` in a sentence about
  COF-LZU1 satisfied the `time` probe for NUS-14/NUS-15, two different materials in
  the same sentence (rows 2868/2869). `binds_ok`'s after-side branch rejects a value
  that binds to the wrong name — the name may follow the value, and a `COF_SUFFIX`
  tail has to be read as part of the name.
- **A file name asserting a DOI the document does not print.** Three real shapes, all
  of which pass `looks_like_doi` because it only checks the prefix: a truncated name
  (`10.1016_s1872.pdf`, whose page 1 prints the full `10.1016/S1872-2067(22)00xxx-x`
  of a *different* article — canonising it mints a DOI that resolves nowhere); an
  accepted manuscript saved before the publisher numbered it, whose first page
  literally reads `DOI: 10.1002/adma.((please add manuscript number))`; and a
  promotional PDF page filed as `__main.pdf` for 13 DOIs. The gate is
  `intake_identity.py`: a document must print the DOI its name claims, judged from
  what its own pages say, and `normalize_names.py` runs that same check over its own
  plan (`gate_identity()`, imported not copied) so a rename cannot land what the
  checker would refuse. `unproven` (no DOI in the pages read) does **not** block —
  a gate that fires on absence of evidence freezes honest files; `name-wrong` does,
  and the printed DOI wins. Use `cofnames.plausible_doi()` for "is this a DOI" and
  `looks_like_doi()` only for "is this DOI-shaped".
- **Registering a shelf twice.** `textindex.FOLDERS` entries are recursive, so
  registering a working folder *and* landing its documents into `papers/` indexes
  every file twice under two real paths — `os.path.realpath` dedupe only collapses
  reparse points, not two copies — and a doubled index makes `noquote_evidence.py`
  return the same document as rank 0 and rank 1 and report correct evidence as
  `not_best_cache`. Register a batch shelf only for the duration of the intake and
  **un-register it when the documents are in the repo**; the same applies to
  `paper_text/1022_batch` inside `paper_text`.
- **A folder of a kind it was not.** The index takes the folder's `--as main|SI` claim
  at face value, so unconfirmed documents must be moved out *before* registering:
  `intake_identity.py --quarantine` puts every non-`self-agrees` file in the sibling
  `unresolved/`, which no index walk starts in.

- **The same question asked two ways.** `verify_evidence.py` reported 21 stored quotes as
  "not in the cache", and 18 of them were in it: the reviewer normalised the text one way
  and the matcher another, and neither folded the ligatures `fi`/`fl` or a cross-line
  `tri\-formyl`. `apply_body_audit.match_norm(s) = squash(clean(s))` is now the only
  spelling of "is this quote in this document" - scoring, re-checking and the condition
  census all call it. When two tools disagree about one string, the disagreement is a
  finding about the tools, not about the row.
- **`textindex.read_texts()` returns ONE STRING**, not a list. Iterating it walks
  characters, and `' '.join()` of the result yields a document of spaced-out letters that
  then "proves" a quote is missing. Use `T.texts(doi, kind)` when you want the list.
- **A reader's batch is a file, not a chat message.** Hand-assembled reader lists put
  indices outside the batch in front of a person (2026-10-30) and sent an already-blocked
  queue to be judged (2026-10-31). `reader_batches.py` writes the per-batch JSON and the
  brief from the queue *and* gate 2's report, so the judged set and the writable set are
  the same bytes; a verdict file naming an idx outside its batch is not usable evidence.
- **Crossref titles carry JATS markup.** `H<sub>2</sub>O<sub>2</sub>` never matches the SI
  cover page's clean reprint of that same title, so gate 2's third signal fails open -
  measured on 2026-10-31, 22 of 79 cached titles carried markup and one DOI sat at 0.71.
  `crossref.plain_title()` strips it on read and on write, and `_get()`'s backoff means a
  429 is reported as `crossref-unavailable` rather than filed as "no identity mark":
  "could not ask" and "asked, nothing printed" are different verdicts.

## Measuring a matcher change

Editing `audit_body_candidates.py` is a claim about every row in the population, not
about the one row that prompted it. Do not ship it on a single row looking right:

```bash
python 工作_si_main/noquote_evidence.py --out 数据文件/_noquote_candidates_<date>_before.json
#   ... edit the matcher ...
python 工作_si_main/noquote_evidence.py --out 数据文件/_noquote_candidates_<date>_after.json
python 工作_si_main/matcher_diff.py --before …_before.json --after …_after.json \
  --out 数据文件/_matcher_diff_<date>.txt
```

`matcher_diff.py` diffs by row index and separates matcher drift from corpus drift:
a move where the same documents were in play is a matcher move, anything else is the
corpus changing underneath. `verdict_matcher_delta_explained` fails on **any**
demotion or lost quote — read each one individually before writing anything. On
2026-10-30 that was 17 up / 5 down / 381 unchanged, auto 36 → 39, and all five
demotions were honesty gains.

When a row gets a recipe that belongs to a neighbouring material, the return value
cannot tell you why: it names the window that won, not which of the three passes
offered it or whether the name guard read the span that ended up quoted.
`noquote_evidence.py --trace` prints every candidate window with its pass, span, raw
score, hits, ligand and mismatch. That is how the second-pass anchor bug was found —
`block` was sliced from `m.start()` while the quote started at the header `h`, so the
name test ran on text that was not the text being quoted.

## After a batch

Record the counts (rows, statuses, accepted/rejected) and reconcile:
`python 工作_si_main/reconcile_si.py` refreshes `has_si2` / `has_body2` in the
SI queue. SI download remains a separate step — see the `cof-si-fetcher`
skill.

Then make the round durable, in this order — each step is the one the previous
step's own output asks for:

```bash
python 工作_si_main/mirror_scripts.py --apply          # workdir scripts -> repo (parity copies the other way)
python 工作_si_main/repo_land.py --date <date> --db --artefacts --apply   # rows + every 数据文件/_*<date>* report
python 工作_si_main/repo_land.py --evidence <本地工作夹>=<repo 目标夹> --apply   # the working set git never saw
python 工作_si_main/workdir_sweep.py --apply           # working folders: land, then prune; proves the index did not move
git -C _repo add -A
python 工作_si_main/repo_lint.py --strict              # verdict_durable: yes, or a written row names a file a clone lacks
python 工作_si_main/naming_regression.py               # three verdicts, exit 0
```

`workdir_sweep.py` is the step that answers "工具性的文件整合到 git 里面不要分别放置":
a `.py` stays where it runs *and* lands in git if git lacks those bytes, evidence goes to
`work_1022|1027/sweep_<date>/<相对路径>`, `__pycache__` goes, and anything `textindex`
reads is reported as `corpus` and never touched. An archive folder is not debris — in the
2026-10-30 sweep 126 bodies were the corpus's only copy of ~111 DOIs, so the order is
identity → rename → register → parse → `repo_land --documents` → `corpus_cleanup --apply`
→ **un-register**, and `--keep <prefix>` is how an uncertain paper stays on disk.
