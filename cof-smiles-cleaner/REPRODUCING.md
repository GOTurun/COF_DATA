# Reproducing the COF synthesis audit

Everything a reviewer needs to re-derive — or falsify — the claim that a row in
`data/cof_data_smiles_dois.json` is `synthesis-verified`: the paper text the
quote was matched against, the matcher, the writers, and the machine-readable
result of re-checking every quote.

Nothing here writes to the database. Writes stay behind the gate described in
`skills/cof-body-audit/SKILL.md` (verbatim paragraph, names the COF, gives a
synthesis verb + condition, temperature and time witnessed in the same
sentence).

## What is in the repo

| Path | What it is |
|---|---|
| `data/cof_data_smiles_dois.json` | the DB, 2954 rows, byte-identical to the live `数据文件/cof_data_smiles_dois.json` |
| `papers/*__main.pdf` | article PDFs (LFS) |
| `papers/*__main__layout.txt` | layout-mode text dumps, one per PDF — the matcher's fallback |
| `paper_text/<doi>__main__mu.txt` | PyMuPDF block-order text — what the 20261027/28 rounds actually matched against |
| `paper_text/1022_batch/<doi>__main__layout.txt` | text the 20261022 batch read, kept because some of those PDFs are no longer on disk |
| `si_text/20261027b/<doi>__SI__mu.txt` | SI text (PDF + Word + Wiley zip-as-docx), 124 files |
| `si_text/wiley_20261027/`, `si_text/legacy_20261022/` | earlier SI rounds' caches |
| `si/20261022*/`, `si/20261027*` | the SI files themselves (LFS) |
| `scripts/audit/cofnames.py`, `scripts/audit/textindex.py` | the naming scheme and the one loader that reads it (see "How a file says what it is") |
| `scripts/audit/intake_identity.py` | the question intake could not ask: a file name asserts a DOI, and only the document can confirm it. Reads the first pages of every PDF/DOCX in a folder and lists the DOIs the document itself prints — running head, citation line, publisher cover page — then judges `self-agrees` (the name's DOI is among them: land it; a cover page that prints the article's DOI counts even when the body prints nothing), `name-wrong` (the document prints a DOI and it is not the name's — the printed one wins, and re-attribution is `fix_cache_doi.py`'s job, which needs external corroboration), `unproven` (no DOI in the pages read: not evidence of a wrong name, only of no name — read more pages or resolve by title), `not-a-doi` (the stem does not decode to a *plausible* DOI — `looks_like_doi` passes `10.1002_adma._please`, `plausible_doi` does not, and canonising it would mint a DOI that resolves nowhere) or `unreadable` (would not open, no text layer). Comparison is case- and dash-insensitive (`canon`), because Nature prints `10.1038/NCHEM.2689` for the DOI it registers as `10.1038/nchem.2689`. Reads only, until `--quarantine` moves every non-`self-agrees` document into the **sibling** `unresolved/` — a folder no index walk starts in, which is why the shelf is safe to register afterwards. `normalize_names.py` imports this rather than copying the rule |
| `scripts/audit/normalize_names.py` | the rename planner: run with no flags to print the plan plus the validation line, `--apply` to execute it, `--undo --manifest <file>` to put a batch back; `--dirs <folder> --as SI|main` is the intake mode for a freshly landed batch. In intake mode `decide()` requires both `DOI_STEM` and `cofnames.plausible_doi`, and `gate_identity()` runs `intake_identity` over the plan and holds back any rename where the document prints a *different* DOI (`name-wrong`); `unproven` passes, because a gate that blocked on absence of evidence would freeze honest files. Held-back rows land in the manifest as `held_back_identity` |
| `scripts/audit/extract_new.py` | the intake extractor: extracts only the DOI documents that have no cache yet, and refuses to name a file whose kind is not in its name |
| `scripts/audit/relabel_si.py` | the repair tool for a wrong kind: plans the `__main`→`__SI` renames from the corpus, applies them with a manifest, relabels the affected `pdf-body` rows `pdf-si` behind a backup, and can undo either half |
| `scripts/audit/check_zip_dupes.py` | dedupe gate for a delivered SI zip: byte-compares every entry against everything already on disk before anything lands |
| `scripts/audit/check_kind_guard.py` | measures an intake folder against its own `--as SI` claim: SI cache vs that DOI's article cache, with the strict and page-marked SI-header spellings reported together; exits 1 only on a no-header ~1.0 hit |
| `scripts/audit/verify_job_doi_identity.py` | gate 2 of the three pre-write checks: does the document a quote came from belong to the DOI the job claims. Three signals (DOI printed / row's title in the head / Crossref title in the head), and a DOI that only appears in the reference list is `cited-in-reference`, not a mark. Exit 1 blocks the write |
| `scripts/audit/crossref.py` | the external corroboration both gate 2 and `fix_cache_doi.py` ask for; answers kept in `数据文件/_crossref_titles.json` (committed as `data/_crossref_titles.json`) so a verdict can be re-checked offline, and a failed lookup is never cached. `search_bib()` is the other direction - a reference-list string in, candidate papers out, answers in `data/_crossref_bibsearch.json` with the author list, because a citation trail is only usable if the first author can be checked |
| `scripts/audit/fix_cache_doi.py` | moves a cache from the DOI in its name to the DOI its own text proves, refusing unless Crossref matches the document's head for `--to` and does not match for `--from`; renames through `cofnames.build()` with a dated manifest and `--undo`, reads the DB but never writes it |
| `scripts/audit/cut_si_jobs.py` | the step-aware quote cutter for multi-step papers: takes `ROWS=`/`DOI=`/`SRC=` and emits jobs whose quote *makes* the row's material (procedure heading or making-verb, whole-token name matching), printing rows that only use it as a starting material instead of packaging them |
| `scripts/audit/scan_nodoi_corpus.py` | the same role grammar pointed in reverse - from the rows that carry no DOI at all to the ~1100 cached documents - so a paper already on disk can be found without a download. Four sentence vetoes (`cited-in-reference`, journal-year-volume `citation-tail`, `publisher-boilerplate`, `defer`) plus the product-governance test; caches whose file name is not a DOI are tallied apart because they cannot hand a row a DOI |
| `scripts/audit/build_nodoi_jobs.py` | packages those leads into gate 1's job format, running gate 1's own verbatim/length/coverage/name tests and reading gate 2's verdict (`--gate2`) before anything is queued, and writes the human review table with every blocked row and the reason |
| `scripts/audit/build_nodoi_mention_queue.py` | the other half of the same scan: the rows whose name only ever appears as someone else's material. A mention can never hand a row a DOI, so this writes nothing - it records which cached paper mentions the name, resolves the `[12]` at the end of that sentence into the paper's own reference entry, and asks Crossref's bibliographic search for the DOI the entry does not print (year + volume + **first author surname** all required). Outputs a review table, a fetch list and per-DOI holding, so the queue says what must be downloaded and what is already on disk |
| `scripts/audit/rowdiff_backup.py` | gate 3 as a tool instead of an ad-hoc snippet: aligns the database with its own timestamped backup **by row index** (never by `cof_name`/`paper_doi`, which collide across the rows that have no DOI), tallies which fields moved, and exits 1 if the row count changed, a field outside the allow-list moved, or a written DOI was overwritten |
| `scripts/audit/nodoi_hunt.py` | the whole unsourced-row line in one command: scan → pack → gate 1 dry → gate 2 → re-pack with gate 2 → gate 1 dry, then optionally the write (`--write`, gate 1 `--apply` followed by gate 3) and the mention trail (`--crossref`, `--fetch` through the open-channel fetchers via `SI_QUEUE`). `--fetch` then closes its own loop: intake rename → `extract_new.py --write` → re-scan → `scan_diff.py`, so the batch reports what it bought instead of being assumed useful. Read-only unless `--write`; paywalled prefixes are emitted as a browser queue because nothing in this pipeline queries a shadow library. A batch that lands documents ends with its own certification — steps 13 (`spotcheck_rows.py`) and 13b (`naming_regression.py`) write the read-back and the guard reports for that day, because "verified" has to be produced by the run that made the change rather than asserted beside it |
| `scripts/audit/scan_diff.py` | "what did this batch buy?" — two scan reports compared row-record by row-record, ignoring only the wall-clock `at` field. Prints the counters that moved, the rows that appeared, dropped or changed, and the documents only the newer report cites, then `verdict_gain: no - the batch changed no row record` when the download added six documents and zero evidence. The honest null result is a measurement, not a footnote |
| `scripts/audit/parity_compare.py` | the clone-vs-machine assertion, which is what makes `clone_parity.sh` able to fail a batch. Auto-detects which guard produced each report and compares only the fields that carry a verdict; a clone legitimately holds fewer working copies, so counters that depend on local folders are reported and excused with the reason, while `verified_rows` / `verbatim_found` / the cache corpus totals / the three verdicts must be equal. Exit 1 on any difference that a reviewer could not reproduce |
| `scripts/audit/spotcheck_rows.py` | reads rows back after a write through the verifier's own resolver, not a re-implementation: for every row that stores a `paper_evidence.text_file`, it opens the cache that row names for itself and checks the quote is still verbatim in it. Rows a rehearsal deliberately left unwritten count as `unwritten`, never as failures |
| `scripts/audit/index_ls.py` | "what does the index hold for this DOI?" through `textindex` only — texts, documents, sizes, the caches that are 0 bytes (an image-only SI volume extracts to nothing, and a 0-byte file looks like evidence), and SI volumes that have a `__SI-n.pdf` with no cache of that part |
| `scripts/audit/repo_lint.py` | the durability question the verifier cannot ask: a quote can be verbatim in a file that exists only on this machine. Counts three states apart — untracked inside `_repo`, a cache that a written row names but a clone does not contain (the only hard failure), and artefacts with no repo copy at all — plus commits not on a remote and an empty-cache census. `--strict` makes "present but not durable" exit 1, and `clone_parity.sh` runs it as step 0 so a batch cannot ship a pointer to a file nobody else can open |
| `scripts/audit/repo_land.py` | the repair for that answer: copies local-only artefacts into the repo, never overwriting a name the index already tracks, never inventing a name (`cofnames.parse_name` decides what landed where), text caches as plain git objects under `si_text|paper_text/working_backlog_<date>`, documents only with `--documents` because they route through LFS. Sha256-compares after every copy and `verdict_landed: no` if a byte differs. `--manifests` lands every manifest and report family in `MANIFEST_PATS` / `REPORT_PATS` into `data/audit_<date>/`, suffixing a same-name-different-bytes file with `__<sha8>` so both accounts survive; an SI document's slot comes from `si_flatten.landing_target`, because a landing that files under `si/<date>/` would rebuild the batch folders the flatten removed. `--evidence SRC=DEST` (repeatable) is the escape hatch for a whole working folder the repo has never seen: SRC may be a folder or a single file, DEST is a repo-relative folder, the tree structure is preserved, nothing is ever overwritten — a name the repo holds with other bytes is reported as a conflict and makes the run fail. `inside_project()` resolves every realpath so a landing cannot reach outside the root. Documents, manifests, artefacts and evidence are now one `sync_items(label, items, show, apply_)` — three hand-copied loops doing the same job was how a landing used to lose one family. `--date` now defaults to *today* and folders are skipped: a hard-coded `20261029` meant `--artefacts` silently landed nothing on any later day, and `数据文件/_noquote_cut_20261029` — a folder of jobs, not a report — made the hash open it and die |
| `scripts/audit/retire_caches.py` | deletion as a measured, recorded act. An empty cache is worse than none — it counts in the index and reads like evidence — so retiring one goes through here, which refuses any name a row cites, writes `_cache_retirements_<date>.json` with path, size and sha256, and un-stages a file that was never in HEAD instead of forcing `git rm` past it. `naming_regression.py` section B reads that manifest, so a recorded retirement is "absent and accounted for" and a silent `rm` still turns the guard red |
| `scripts/audit/fix_doc_ext.py` | repairs a name that lies about its container: for every document `textindex` knows, compare the extension in the name with the magic bytes on disk (`cofnames.MAGIC_BY_EXT` / `magic_class`), and rename to the true one — an OOXML zip is `docx`, another zip `zip`, an OLE compound file `doc`. Dry run by default, `--apply` goes through `cofnames.assert_canonical`, `--undo --manifest` reads the receipt back, and the manifest is a `_relabels_<date>_<hhmmss>_docext.json` with ROOT-relative `moves` so section B of the regression counts those files as "moved on", not "deleted". It exists because four Wiley SI volumes were published as DOCX, downloaded as `.pdf`, and so no extractor could read them: 21 rows had no readable SI and the guard had never opened a file to ask |
| `scripts/audit/si_flatten.py` | takes the batch folders out of `si/`: one shelf, and a folder per paper only when that paper holds more than the SI itself. Moves are `git mv` (every path under `si/**` is an LFS filter, and a plain rename re-uploads the blob and loses the rename), files whose name *and* folder carry no DOI go to `si/_intake_notes/<batch>/` rather than being given a DOI they do not have, `--apply` refuses to move anything while a conflict is open and writes `_blocked.json` instead of clobbering an applied manifest, and `merge_day` folds a second pass into the day's manifest. `landing_target()` is the same decision offered to `repo_land.py` |
| `scripts/audit/corpus_cleanup.py` | "which of these files may go?" answered per file, with a sha256 in the manifest for every removal. Deletes only a file whose bytes it has re-hashed in a repo-tracked or better-ranked local counterpart, or one that fails the document check and is not the sole copy; everything not yet verified is kept, because not-checked is not wrong. `off_limits()` resolves a realpath and refuses a folder that leaves the project or enters `_repo` — `论文文件/papers` and `代码_数据获取/papers` are links into the repository and `os.path.islink` does not say so on Windows — and `os.path.samefile` stops a file being its own twin. `--correct` re-hashes a manifest against the disk and moves reverted deletions into `not_deleted`, which is the only repair a deletion leaves |
| `scripts/audit/downloads_triage.py` | the download folder as an auditable shelf rather than a pile. Sweeps every file in `~/Downloads`, including the two kinds `browser_intake.py --reconcile` cannot see (a CIF, whose magic is `data_` and not `%PDF`/`PK`/OLE, and anything the browser saved with no extension, which is how an article page arrives when the entitlement fails), and sorts them by durability: `dup_identical` only against a **git-tracked** copy, `held_other_bytes` only when the tracked counterpart of the same DOI, kind *and shape* agrees on page count, `not_a_document` for an HTML page or a PDF with no `%%EOF`. Installs nothing itself — it prints the `browser_intake.py` / `cif_fetch.py --from-file` command, because those are the registered producers of names. The manifest is flushed after every change, and `--recover <plan.json>` rebuilds the account of a pass that died before writing one |
| `scripts/audit/scratch_sweep.py` | gets the debris out of the corpus root without losing an audit trail: six verdicts (`keep_never` / `cited` / `trace` / `deliverable` / `accidental` / `archive`), where `cited` is a whole-word match against a DB `paper_evidence` name or a repo-tracked `.py`/`.md`/`.sh` and never fires for a name of three characters or fewer, `trace` sends `verification_traces_*` to `报告与日志/` as evidence rather than deleting it, and only zero-byte files, abandoned transfers and bare shell words (`cd`, `grep`) are removed. Every candidate's realpath is resolved first and refused if it leaves the project or enters `_repo/` — the guard `corpus_cleanup.py` learned the hard way. Takes `textindex.summary()` before and after and fails if the corpus index moved |
| `scripts/audit/workdir_sweep.py` | the same question one level down: *working* folders accumulate evidence, one-shot builders and byte-code, and `scratch_sweep.py` only reaches the corpus root. Six verdicts per file — `corpus` (a named document or cache: never touched, the folders that `textindex` reads are not debris), `kept` (a corpus sub-folder left alone by `--keep`), `code` (a `.py`/`.sh`/`.md`: the runnable copy always stays in the working folder, and if git does not already hold those bytes it is also copied to that folder's `code_dir` under its **relative** path — `工作_si_main` mirrors through `scripts/audit`, `工作_1022_1` through `work_1022/scripts`), `stored` (bytes matched against the repo by size-then-sha256, so 100k files never get hashed one by one), `land` (not in the repo: copied to `<PKG>/<tag>/sweep_<date>/<rel>` first, and only then deleted) and `bytecodes` (`__pycache__`). `inside_project()` refuses anything outside the root, the manifest is flushed after every change so an interrupted pass still has an account, `--undo` puts a batch back, and `textindex.summary()` is taken before and after — a sweep that moved corpus files is not a clean sweep |
| `scripts/audit/cif_fetch.py` | crystallographic files as SI parts (`<doi>__SI-<n>.cif`), from four sources in order: members of an SI zip already held, a single loose file the browser downloaded (`--from-file`, which decides on the bytes and not the extension — ACS names these `am0c04957_si_001.pdf`), the publisher's SI file list, and CCDC Access Structures — the last of which needs a person to type a CAPTCHA, so the tool queues it and never retries |
| `scripts/audit/naming_regression.py` | the rename-neutrality proof plus the writer contract (section H), a name-vs-content conflict scan (section I) and an intake-registration check (section J): corpus audit, manifest-vs-disk, parse round-trip, legacy-spelling table, pre/post artefact diff. Section A also asks a question no guard asked before: **does the container match the extension the name claims** — every named document is opened and its first bytes compared with `cofnames.MAGIC_BY_EXT` (`document_magic_checked` / `document_magic_mismatch`, and a mismatch keeps the verdict red), because a DOCX named `.pdf` is unparseable and therefore invisible to every quote check downstream. Its `at` field is the **run** date and its default report path is dated by today: `at` used to be the day the naming scheme was written, which is a constant, and a constant lets last week's file pass as tonight's run — on 2026-10-30 a batch shipped a certification that was byte-identical to an older report and nothing but a hand-run sha256 comparison could tell |
| `scripts/audit/clone_parity.sh` | the reproducibility harness: fresh `git clone` (LFS pointers only), DB and scripts taken from that clone, both guards run inside it and their reports copied back as `*_clone_test.json`, then the same guards run locally and the two pairs are handed to `parity_compare.py`. The script exits non-zero when a verdict does not reproduce — it no longer prints a table and trusts a reader to spot the difference |
| `scripts/audit/*.py` | the pipeline: fetchers, extractor, matcher, job builder, writers, reconciler, verifier |
| `scripts/audit/matcher_diff.py` | the measurement a matcher edit owes. Re-scoring a population after changing `audit_body_candidates.py` produces one number per row, and "it looks better" is not a verdict: this diffs two `noquote_evidence.py` outputs by row index and reports improved / worsened / unchanged, quotes gained and lost, the status transition matrix, and the moves that happened with the same documents in play — a matcher move, as opposed to corpus drift. `cache_set()` compares basenames, not counts, because `n_caches_tried` moves when a working folder is cleaned up and that is not evidence changing. `verdict_matcher_delta_explained` fails on any demotion or lost quote: both are reported, never silently absorbed |
| `scripts/audit/mirror_scripts.py` | the direction `clone_parity.sh` does not cover. The harness copies the repo *into* the working dir so a parity report is computed from committed code, which means an edit made in `工作_si_main/` is invisible to it until something carries it the other way — and until now that something was a person. Reports identical / stale / new / repo-only per script, `--apply` copies and sha-compares, never deletes a repo-only script, and a new tool still has to be registered in `naming_regression.PRODUCERS` (this tool does not do that) |
| `scripts/audit/prune_backups.py` | the one cleanup that runs on database backups rather than on documents. A backup is deletable when the state it was taken *from* is durable, so the first check is that `数据文件/cof_data_smiles_dois.json` matches the repo's committed copy — if it does not, a backup may be the only place a written row exists and nothing is deleted (`verdict_backups: no`). Then: the newest backup stays because `rowdiff_backup.py --bak` rehearses gate 3 against a reference file; anything a row or a repo-tracked report names by exact basename is `cited`; and each remaining file is `prune_recoverable` (the same bytes are a committed revision) or `prune_superseded` (an intermediate state that was never committed, so after deletion it exists nowhere — stated, not assumed). Browser profiles are refused unless `--include-browser`, because `临时与备份/_chrome_user_copy` is a copy of the user's real Chrome profile — cookies and saved passwords included — inside a OneDrive folder. Manifest with sha256 per deletion, `--undo` reports which deleted bytes git can still hand back, and `textindex.summary()` before == after. |
| `scripts/audit/gap_survey.py` | "is there data with no paper, or a paper never downloaded?" answered per DOI from the index rather than from memory. Five mutually exclusive gaps — `no_document` / `no_main` / `no_si` / `no_text` / `covered` — the rows stranded behind each, the publisher that decides who has to fetch, and `--queue` writing `_fetch_queue_<date>.json` split into an open channel a tool may run headless and a browser half for the user's own signed-in session. A DOI already recorded "no SI exists" by a browser visit is not re-asked for |
| `scripts/audit/manual_download_sheet.py` | the human half of acquisition as one table instead of four JSON files: merges `gap_survey`'s browser channel, `blocked_meta.json`, `_si_browser_queue_*` (EZproxy supplement URLs) and `_cif_queue_*` (CCDC deposits behind a CAPTCHA) into one line per (DOI, what is missing) and puts `cofnames.name_for`'s answer beside every link, because the first thing a hand-downloaded PDF gets wrong is its name — that is how one WeChat flyer ended up as the "body" of 13 DOIs. It fetches nothing, never solves a challenge, never touches a credential, and `verdict_sheet_written: no` if a line has no canonical name to land under |
| `data/audit_20261027/`, `data/audit_20261028/` | scored candidates, probe results, apply jobs, quote re-check reports, both rename manifests (bulk `+ 20261028.json`, relabel `_relabels_20261028.json`) with the relabel plan, the zip dedupe reports (`_zip_dupes_20261028.json`, `_zip_dupes_20261028b.json`), the ACS-batch intake record (`_si_probe_acs2_20261028.json`, `_audit_si_jobs_acs2_20261028.json`, `_kind_guard_acs2_20261028.json`, `_acs2_kind_guard_verdict_20261028.json`), that batch's clone-parity reports (`_naming_regression_clone_test.json`, `_evidence_verify_clone_test.json` — superseded by the 20261029 pair below, kept because the parity table used to cite them) and the pre-rename baselines (`*_prename_baseline.json`, `_evidence_verify_pre_rename_20261028.json`, `_naming_regression_20261028.json`) |
| `data/audit_20261029/` | the 33-row SI write, the mislabelled-cache repair and the six-row DOI correction: both apply logs (dry run and `--apply`) for the 33 rows and for the six (`_apply_jacs6_dryrun_*`, `_apply_jacs6_applied_*`, `_apply_jacs6_noted_applied_*`), the six-row jobs as cut by `cut_si_jobs.py` (`_audit_si_jobs_jacs6_20261029.json`) and again with decision notes (`..._noted_...`), gate 2 for them (`_identity_jacs6_20261029.json/.log`), gate 3 as text (`_rowdiff_jacs6_20261029.txt`), the kind manifest `_relabels_20261029.json` with its plan and logs, the re-attribution manifest `_reattribute_20261029.json`, the re-score (`_si_probe_relabel_20261029.json`, `_audit_si_jobs_relabel_20261029.json`), gate 2 before and after the reference-list rule (`_identity_acs2_20261029.json`, `_identity_acs2_20261029_after_gate_hardening.json`, `_identity_relabel_20261029_blocked.json`), the *superseded* rehearsal of the six-row correction (`_audit_si_jobs_whatif_jacs_20261029.json`, `_apply_whatif_jacs_20261029.log`, `_identity_whatif_jacs_20261029.json`), the naming regression and verifier run after each step (`*_final.*`, `*_afterjacs.*`), and that round's clone-parity pair (`_naming_regression_clone_test.json`, `_evidence_verify_clone_test.json` — superseded by the 20261030 pair below, kept because the parity table cited them); for finding 5 the reverse-scan report and log (`_nodoi_corpus_scan_20261029_vetoed.json/.log`, the un-vetoed `_nodoi_corpus_scan_20261029.json` kept to show what the vetoes cost), the gate-2 verdict over the lead set (`_nodoi_gate2_20261029.json`), gate 1 dry (`_nodoi_gate1_dry_20261029.log`), the queue itself (`_nodoi_lead_jobs_20261029.json`) with its build log (`_nodoi_lead_build_20261029.log`) and the human review table (`_nodoi_lead_review_20261029.md`), plus the regression run that registers the two new producers (`_naming_regression_20261029_nodoi.json/.log`); and for the write itself — the mention-aware scan (`_nodoi_corpus_scan_20261029_mentions.json/.log`), gate 1 applied (`_nodoi_gate1_applied_20261029.log`), gate 3 as text (`_rowdiff_nodoi_20261029.txt`), the verifier before and after (`_evidence_verify_20261029_afternodoi.*`, `_evidence_verify_20261029_hunt.*`) with the regression run that registers twelve producers (`_naming_regression_20261029_hunt.*`), the citation-trail queue with its review table, build log and fetch list (`_nodoi_mention_queue_20261029.json`, `_nodoi_mention_review_20261029.md`, `_nodoi_mention_build_20261029.log`, `_nodoi_fetch_list_20261029.txt`), the driver's own dry rehearsal and logs (`_nodoi_scan_20261029c.json`, `_nodoi_jobs_20261029b.json`, `_nodoi_gate2_20261029b.json`, `_nodoi_review_20261029b.md`, `_nodoi_gate1_dry_20261029b.log`, `_nodoi_hunt_20261029b.log`) and the two queues it handed on (`_si_queue_nodoi_20261029b.json` open-channel, `_browser_queue_nodoi_20261029b.json` for a person); the re-run that drove the whole chain through the new tooling (`_nodoi_hunt_20261029d.log` — 12 steps, 0 failed, database untouched — with its scan `_nodoi_scan_20261029d.json`, gate 2 `_nodoi_gate2_20261029d.json`, dry-run log `_nodoi_gate1_dry_20261029d.log`, queue `_nodoi_jobs_20261029d.json` and review table `_nodoi_review_20261029d.md`, mention trail `_nodoi_mention_20261029d.json` + `.log`, `_nodoi_mention_review_20261029d.md`, `_nodoi_fetch_list_20261029d.txt`, intake log `_nodoi_intake_20261029d.log`, the after-scan `_nodoi_scan_after_20261029d.json` and its verdict `_nodoi_scan_diff_20261029d.txt` = `verdict_gain: no`, plus the two queues it left: `_si_queue_nodoi_20261029d.json` with the single open-channel DOI still missing and `_browser_queue_nodoi_20261029d.json` with the 21 paywalled ones), the read-back of the 78 written rows through their own named caches (`_spotcheck_nodoi_20261029.txt`/`.log`: 78/78 clean), the regression that registers fourteen producers (`_naming_regression_20261029_tools.json`/`.log`), and the two parity reports the harness asserted rather than printed (`_parity_naming_regression_20261029_150509.txt`, `_parity_evidence_verify_20261029_150509.txt`); for finding 6, the durability runs — the first lint that failed (`_repo_lint_20261029.txt`), the local-only census it produced (`_repo_lint_local_only_20261029.txt`), the land plan and its applied report (`_repo_land_plan_20261029.txt`, `_repo_land_applied_20261029.txt`), the lint after landing and the green strict run (`_repo_lint_after_land_20261029.txt`, `_repo_lint_final_20261029.txt`, `_repo_lint_20261029_retire.txt`), the retirement manifest with the report that wrote it (`_cache_retirements_20261029_153048.json`, `_retire_caches_20261029.txt`), and the guards re-run after all of it (`_naming_regression_20261029_retire.*` with `retired_by_a_manifest: 3` and 17 producers, `_evidence_verify_20261029_retire.*` = 781 / 350 / 7 and 194 / 194, `_spotcheck_after_retire_20261029.txt` = 78/78) |
| `data/audit_20261030/` | the shelf-and-cleanup round: `si_flatten.py`'s plan and applied manifest (`_si_flatten_20261030_plan.json`, `_si_flatten_20261030.json` — 600 `git mv` over 2 passes, 0 conflicts), `corpus_cleanup.py`'s plan and the day's *merged* deletion manifest (`_corpus_cleanup_plan_20261030.json`, `_corpus_cleanup_deleted_20261030.json` — 1905 deletions / 2,656.2 MB over 2 passes, and the 1264 entries that came back through the two links into `_repo` kept as `not_deleted` with their re-hashed sha256), the CIF queue behind run-book 0c (`_cif_queue_20261030.json`), the regression run after each step (`_naming_regression_20261030_cif.json`, `..._flatten.json`, `..._cleanup.json`, `..._cleanup2.json`), the verifier (`_evidence_verify_20261030.json` = 781 / 350 / 7 and 195 / 195), the current clone-parity pair (`_naming_regression_clone_test.json`, `_evidence_verify_clone_test.json`) and the three reports that assert it (`_parity_naming_regression_20261030_014209.txt`, `_parity_evidence_verify_20261030_014209.txt`, step-0 lint `_repo_lint_parity_20261030_014209.txt`); then the flyer retirement and the 2875/2876 write — the three `retire_caches.py` manifests (`_cache_retirements_20261030_091110.json` 6 files, `..._091425.json` 34, `..._091930.json` the same 34 re-applied after a positive control; 39 distinct entries, 40 repo deletions because one basename was tracked twice), the intake rename manifest (`_renames_20261030_092558_intake.json`), the two matcher measurements (`_matcher_diff_20261030.txt` = 17 improved / 5 worsened / 381 unchanged, auto 36 → 39, `verdict_matcher_delta_explained: yes`; `_noquote_candidates_20261030.json` the after-side population), the two-row job chain (`_noquote_jobs_20261030_acsami.json`, `_noquote_jobs_20261030_acsami_cutrejected.json`, `_noquote_cut_20261030_acsami.json`, gate 2 `_gate2_20261030_acsami.json` = `verified 1` via `acs-download-watermark`, gate 3 `_rowdiff_noquote_20261030.txt` = rows 2954 → 2954, changed indices exactly `[2875, 2876]`), the refreshed verifier landing beside the morning one under `__4e0dec6a` (781 verified / 352 verbatim / 7 partial, `text_file` 197 / 197, no-quote 403 → 401), the gap census and the queue it wrote (`_gap_survey_20261030.txt`, `_fetch_queue_20261030.json` = 297 DOIs / 742 rows), the mirror report (`_mirror_scripts_20261030.txt` = `verdict_mirror_in_sync: yes`), and the green durability run (`_repo_lint_20261030.txt`, `_repo_lint_20261030_final.txt` = `verdict_durable: yes`, cited caches not in repo 0); then the archive round — the three `intake_identity.py` reports over 150 documents (138 `self-agrees` / 1 `name-wrong` / 11 `not-a-doi`, `_intake_identity_B1022_20261030.json`, `..._B1022_pdf_...`, `..._B1022pdf_...` = `verdict_intake_identity: yes` after the 12-document quarantine), the canonising manifest for the 126 renamed bodies with one row held back by `gate_identity` (`_renames_20261030_B1022pdf.json`, `held_back_identity`), the shelf's own cleanup before and after landing (`_corpus_cleanup_B1022pdf_20261030.json` kept 21 second-edition PDFs whose repo twins have *different* bytes, `_corpus_cleanup_B1022pdf_landed_20261030.json` = 105 deleted / 413.5 MB freed), the `--evidence` landing report (`_repo_land_20261030_evidence.txt`, 97 files into `work_1022/division_B{,_1}/`), the two `workdir_sweep.py` manifests (`_workdir_sweep_20261030.json` = 681 landed / 1109 removed / 0 failed, `_workdir_sweep_20261030b.json` = the archive folders, 101 removed, both `verdict_workdir: yes`) and the gap re-measurement (`_gap_survey_20261030b.txt` = no_document 54 / no_main 147 / no_si 91 / covered 331); then the shells and the backups — `_workdir_sweep_20261030c.json` (17 emptied archive folders removed, 428 live scaffolds left alone, index unmoved), the `prune_backups.py` manifest written by `--apply` (`_backups_pruned_20261030.json`: 6 deleted / 34.8 MB, 1 kept as gate 3's reference, which class justified each and — read back with `--undo` — that all six are `unrecoverable`), with the guard runs beside them (`_naming_regression_20261030_{sweep,prune,backups}.json`, `_repo_lint_20261030_{sweep,prune,backups}.txt` = `verdict_durable: yes`, commits not on remote `{"github": 0, "origin": 0}`), and the gap re-measured once the shelves were empty (`_gap_survey_20261030c.txt` = the same 54 / 147 / 91 / 331 as the morning run, which is the proof that no sweep stranded a row; `_fetch_queue_20261030c.json` = 292 DOIs / 724 rows, 50 of them headless; `_manual_download_sheet_20261030.md` + `.json` = the other 242 as 315 human lines with the canonical name each download must land under); then the container-truth round — `_audit_note_copied_regression_20261030.json` (the certification a batch carried that was byte-identical to an older report, kept under a name that cannot be mistaken for a guard run), the guard run that actually produced today's numbers (`_naming_regression_20261030.json` = `at 2026-10-30`, `document_magic_checked 1369 / document_magic_mismatch 0`, 37/37 producers, three verdicts true), the docx rename manifest (`_relabels_20261030_130030_docext.json` = 4 Wiley SI `.pdf`→`.docx`, 0 failed), the two fetch logs (`_fetch_elsevier_gap_20261030.log` = ok 16 DOIs / 12 `no mmc found`; `_fetch_springer_gap_20261030.log` = 8 DOIs / 6 failed, and beside it `dl-200 … not-pdf (docx, 4820348B)` — the run made *before* the acceptance fix, kept because it is the evidence the bug was real), the two no-op intake manifests (`_renames_20261030_123614_intake.json`, `..._125919_intake.json` = `renamed: 0`), the re-score and the cut (`_si_probe_gap_20261030.json` = 89 rows auto 14 / review 17 / conflict 2 / defer 1 / none 55; `_noquote_candidates_20261030_gap.json` = 88 rows; `_noquote_jobs_20261030_gap.json` = the 8 queued rows; `_noquote_jobs_20261030_gap_cutrejected.json` = the 9 held, with the reason per row), the two gates as files (`_gap_gate1_dry_20261030.log` = accepted 8 / rejected 0, every one `(evidence only)`; `_gap_gate2_20261030.json` + `.log` = 4 DOIs verified, 1 resting on Crossref alone), `_index_ls_49628_20261030.txt` (the DOCX SI the old fetcher threw away, now on the shelf with a cache of its part), the read-back and the gap re-measure that bracket the batch (`_spotcheck_nodoi_jobs_20261030.txt`, `_gap_survey_20261030e.txt` = no_document 35 / no_main 166 / no_si 85 / covered 337, open channel 50 → 44, browser 242 unmoved) |

| `work_1022/`, `work_1027/` | per-paper traces, briefs and outputs of the two agent batches, including the pre-edit snapshots |
| `work_1022/scripts/`, `work_1027/scripts/` | the batch drivers that produced `paper_source = pdf` rows (kept as-run: their `<doi>_mu.txt` names still resolve through `textindex`) |
| `work_1022/division_B/`, `work_1022/division_B_1/` | the `归档_分工B_1022*` shelves as landed by `repo_land.py --evidence`: scoring sheets, job files and per-paper reports — the working set behind the 126 bodies that went to `papers/`, kept next to the batch that produced them rather than loose on a machine |
| `work_1022/sweep_20261030/`, `work_1027/sweep_20261030/` | what `workdir_sweep.py` found in the two working folders that git did not already hold: 681 evidence files by relative path, deleted locally only after the copy sha-matched. Not corpus — nothing here is read by `textindex`, and a clone needs it to re-derive a number, not to re-score a row |

## How a file says what it is

Every paper, SI and parsed-text cache uses one scheme (implemented in
`scripts/audit/cofnames.py`, documented in `data/audit_20261028/_renames_20261028.json`):

```
<doi with / as _>__main.pdf        the article
<doi>__SI.pdf                      its supporting information
<doi>__SI-2.pdf                    second SI part, publisher numbering kept
<doi>__main__mu.txt                PyMuPDF block order - what the matcher reads
<doi>__SI__mu.txt                  the same, for the SI
<doi>__main__layout.txt            layout-mode dump (the older extraction)
<doi>__SI__docx.txt                Word / Wiley-zip-as-Word text
```

Four rules, in this order, decide a file's kind — and they are the reason the
audit is trustworthy on provenance:

1. the `__main` / `__SI` token in the name;
2. when the name does not say, the document's own header: a file that opens
   with "SUPPORTING INFORMATION" / "SUPPLEMENTARY INFORMATION" (checked at
   position 0 of the first page or the first 120 characters, not anywhere in the
   text) is the SI, whatever folder it landed in;
3. when even that is silent, the content: a text cache is compared with word
   6-gram shingles against the article's own cache (article 0.38–0.97, a
   different document 0.01–0.06, cut at 0.30), a PDF first by byte identity and
   then by how much of its opening pages is in the article cache (cut 0.60);
4. only then the folder it lives in.

Rule 2 exists because rule 3 can be circular: a bare `<doi>.txt` in a mixed
folder is compared against "the article copy of that DOI", and that copy can
itself be a second download of the SI. The header is the one signal that does
not depend on any other file.

Rule 2 exists because the corpus contained both directions of the mistake: an
SI downloaded as `<doi>.pdf` next to the article's own `<doi>.pdf`, and twelve
copies of the *article* sitting in `si/`. The 2026-10-28 rename moved 4012 files
into this scheme with nothing deleted (one genuine collision became
`__SI-2__layout.txt`), and the loaders (`textindex.py`, used by
`apply_body_audit`, `audit_body_candidates`, `verify_evidence`, `si_probe`,
`reconcile_si`, `extract_body_text`, `extract_all_pdfs`, `retext`) read the kind
off the name instead of guessing it. Legacy names still parse, so a checkout
made before the rename resolves exactly the same way.

That first pass trusted the folder for 98 DOIs whose `__main` file was really the
SI — rule 4 deciding before rule 2 existed. `relabel_si.py` moved those 390 files
(293 text caches + 97 PDFs) to their `__SI` / `__SI-<n>` names later the same
day, again with nothing deleted, and the scheme is now internally consistent:
`naming_regression.py` section I reports 0 conflicts. See "What the checks
turned up, and what was done about it" for the plan, the part-number rule and
the DB half of the repair.

A name also claims a **container**, and that claim is checked the same way now:
`.pdf` must open with `%PDF`, `.docx`/`.zip`/`.xlsx` with `PK`, `.doc`/`.xls` with the
OLE header (`cofnames.MAGIC_BY_EXT`, `magic_bytes()` for bytes still in memory and
`magic_class()` for a file on disk — one implementation, so the guard, the renamer and
the fetcher cannot each write their own and drift). Two failures this closes were both
live on 2026-10-30: four Wiley SI volumes were published as DOCX and downloaded as
`.pdf`, so no extractor could read them and 21 rows sat behind an unreadable file; and
`fetch_springer_nature.py` accepted only `%PDF`, which threw away a valid 4,820,348-byte
DOCX SI for `10.1038/s41598-023-49628-7`. A fetcher now takes the extension from the URL
and accepts PDF / zip / OLE at ≥10 KB — the same three magics `browser_intake.py` uses —
and `fix_doc_ext.py` repairs a name that already lies.

## Writing a name: the guarded side of the scheme

Reading is one function (`textindex.py`); writing is now one module too, so a
new batch cannot reintroduce the ambiguity the rename removed.

`scripts/audit/cofnames.py` is the only blessed creator of file names:

| call | what it guarantees |
|---|---|
| `si_filename(doi, n)` / `build(doi, kind, part=, tool=, ext=)` | a fetched PDF/zip gets a `__SI` / `__SI-<n>` name from the start |
| `cache_name(src, tool, kind=)` | derive a text cache from the *document it came from* — kind, part number and DOI are inherited, the tool token is required for `.txt` |
| `cache_path(out_dir, src, tool, kind=)` | the same, joined to a directory (created if missing) |
| `write_cache(out_dir, src, tool, text, kind=)` | create the cache file, nothing else |
| `assert_canonical(name, kind=, tool=)` | raise `BadName` for any spelling this scheme does not already know |

Every producer in the pipeline is routed through it — `extract_body_text`,
`extract_all_pdfs`, `extract_new`, `retext`, `si_probe` on the write side, and
`apply_body_audit` / `verify_evidence` on the read side. Ghostscript
`sDEVICE=txtwrite` is gone from `extract_new.py`: it produced name-preserving
`.txt` files with no kind and no tool token, which is exactly what the scheme
forbids. A refactoring is allowed to *rename* files; it is not allowed to
invent a cache.

Two consequences worth knowing when re-running:

- **Intake is a named step.** A freshly landed batch (e.g. `工作_si_main/pdf/`)
  goes *land → name → extract → score → jobs → write → re-check*. Naming it is
  `python 工作_si_main/normalize_names.py --dirs <folder> --as SI` (dry run, add
  `--apply` to execute), extracting what has no cache is
  `python 工作_si_main/extract_new.py --write`. `--as` is the operator override
  for the one class of file no rule can settle — a bare `<doi>.docx` whose header
  is Word metadata — and `extract_new.py` refuses to guess: it lists such files
  and tells you to run the intake rename first.
- **Undo cannot silently hit the bulk rename.** `--undo` now requires
  `--manifest`; bare `--undo` exits and lists the available manifests. This is
  not paranoia: during testing a bare `--undo` reverted all 4012 files. It was
  restored by re-running `normalize_names.py --apply` (4012 targets, 0 problems)
  and the corpus proven intact by `git status --short` in `_repo` returning
  nothing; the shipped bulk record `data/audit_20261028/_renames_20261028.json`
  was never touched. Intake and later bulk runs write their own dated
  `_renames_<YYYYmmdd_HHMMSS>_intake.json` / `_bulk.json` instead.

`naming_regression.py` checks the contract mechanically — section H below — and
the DB records which cache a quote came from: rows written since this landed
carry `paper_evidence.text_file`, and `verify_evidence.py` opens that file first
through `textindex.cache_file()` instead of re-guessing which copy of the DOI to
read.

Regression after the rename — identical to the pre-rename run, and re-checkable
with one command (`python 工作_si_main/naming_regression.py`, which reads the
`_prename_baseline` artefacts committed in `data/audit_20261028/` and writes
`_naming_regression_20261028.json`; its three verdicts — `verdict_rename_neutral`,
`verdict_writer_contract`, `verdict_intake_registered` — are all `true`):

| check | result |
|---|---|
| `verify_evidence.py` | verified rows 670, verbatim 233, partial 7, no-quote DOIs 112 / with cached text 111 (one row's location label moved SI→body: its quote lives in the article cache, `10.1039/c3ce41091a`) |
| `apply_body_audit.py` on `_audit_si_apply.json` | accepted=34 rejected=1 (`[1713] T-COF 1: COF name absent from quote`) rows=2954 |
| `audit_body_candidates.py` | 762/796 records byte-identical; the other 34 are the rows the DB settled in round `si_audit_20261028`, which now correctly report `skip` |
| `si_probe.py` | 199/199 rows identical (ignoring the stored SI file name, which is what the rename changed), same status distribution (`none 74, conflict 41, auto 35, review 21, fix 15, defer 13`) |
| `reconcile_si.py` | body 454 / SI 282 DOIs, 796 / 496 rows — flags unchanged |
| `normalize_names.py` | re-run plans 0 moves (idempotent); 0 duplicate targets, 0 unparseable names, 0 folders holding two `__main` of one DOI |
| parse → build → parse | 4265 names, 0 mismatches; 11 legacy spellings still resolve to the kind they always meant |
| **H** write contract | 7/7 producers import the naming module and get their names from it, 0 hand-spelled `+'_mu.txt'`, 0 forbidden tokens (`sDEVICE=txtwrite`, `gswin64c`), `cache_name()` reproduces the existing cache name for all 1451 corpus documents (0 mismatches), `assert_canonical()` rejects all 4 known-bad spellings |
| **I** kind vs content | 273 `__main` caches open with an SI header; of those, 99 also sit almost entirely inside their DOI's `__SI` cache (≥0.90 word 6-gram containment) — 94 DOIs flagged, listed in the report as `conflict_dois`. See "What the checks turned up, and what was done about it" |

Those are the numbers *before* the repair described below. Re-running the day of
the rename, every
row was unchanged except **I**, which reported 0 conflicts because the flagged
files had been renamed, and `verify_evidence.py`'s matched-in split, which moves
from `body 190 / si 43` to `body 104 / si 129` — the same quotes, now attributed to
the half of the paper they were actually read from. Totals stayed 670 / 233 / 7
through both that relabel and the second SI intake; the only totals that have
moved since are the ones a write is supposed to move, and they are in the block
above. The 33 SI rows written on 2026-10-29 took verified rows 670 → 703; the six
GS-COF rows re-attributed the same day left that total alone — they were already
`synthesis-verified`, just with no quote and the wrong DOI — and moved inside it:
verbatim 266 → 272, no-quote rows 409 → 403.

The counts that grow are the ones that are supposed to: after the 2026-10-28 relabel
and the two SI intakes that followed it, **A** scans 4933 files (0 duplicate document
slots, 0 duplicate cache names), **C** round-trips 4965 names with 0 mismatches,
**H** derives 1733 cache names with 0 mismatches, and the new **J** reports 2 intake
folders / 310 documents all reachable from the index. A fresh batch moving those
numbers is not a regression; a batch *missing* from J is, because it means the
corpus on disk and the corpus the loaders read have come apart.


## Layout the scripts expect

The scripts resolve paths against `ROOT = one level above 工作_si_main`, i.e. the
working tree looks like:

```
COF/
  数据文件/cof_data_smiles_dois.json      <- DB (copy data/cof_data_smiles_dois.json)
  工作_si_main/<the pipeline>.py          <- copy scripts/audit/*.py
  _repo/cof-smiles-cleaner/               <- this repo
```

`apply_body_audit.load_body()` searches the working caches first and this repo's
copies second, so a fresh clone needs only the DB and the scripts: every quote
still resolves against `paper_text/`, `papers/*.txt` and `si_text/`.

```bash
mkdir -p COF/{数据文件,工作_si_main}
cd COF
ln -s /path/to/clone/_repo/cof-smiles-cleaner _repo/cof-smiles-cleaner
cp _repo/cof-smiles-cleaner/data/cof_data_smiles_dois.json 数据文件/
cp _repo/cof-smiles-cleaner/scripts/audit/*.py 工作_si_main/
cp _repo/cof-smiles-cleaner/data/audit_2026102{7,8,9}/*.json 数据文件/
pip install pymupdf requests
```

(The `audit_20*/` copies are the scored artefacts and pre-rename baselines the
regression script compares against; without them `naming_regression.py` reports
section E as missing rather than wrong.)

## Re-check the stored evidence (no downloads, no writes)

```bash
python 工作_si_main/verify_evidence.py
```

Expected on the current DB (`data/audit_20261029/_evidence_verify_20261029_afterjacs.json`
is the recorded run, after the 33-row SI write, the cache re-attribution and the
six-row DOI correction):

```
verified rows 703 | verbatim 272 | partial 7
  evidence provenance {'rows_storing_text_file': 116, 'of_those_found_in_that_file': 116,
                       'matched_file_canonical': 272, 'matched_total': 272}
  matched in {'si': 168, 'body': 104} | no-quote DOIs {'total': 111, 'with_cached_text': 110}
  epmc          5  partial match (coverage >= 0.8)=1  quote not in cached text=3  verbatim found=1
  pdf         455  no quote stored=403  partial match (coverage >= 0.8)=5  quote not in cached text=18  verbatim found=29
  pdf-body     83  verbatim found=83
  pdf-si      160  partial match (coverage >= 0.8)=1  verbatim found=159
```

`pdf-body` and `pdf-si` — every row the evidence-gated pipeline wrote — re-find
their sentence 242/243 times. The `si`/`body` split moved three times: the relabel
put 74 rows' quotes under their true kind, the 33 SI rows written on 2026-10-29
added 33 to `si` (129 → 162) without changing one quote, and the six GS-COF rows
re-attributed to `10.1021/jacs.0c05970` added 6 more (162 → 168) — they moved
out of `pdf` (461 → 455: they went from "no quote stored" to quoted) and into
`pdf-si` (154 → 160).

The report also carries `evidence_provenance`: `matched_file_canonical` is 272
of 272, i.e. every cache a quote was re-found in states its own kind and
extraction tool in its name. `rows_storing_text_file` is 116 — the rows written by
`relabel_si.py` plus the 33 rows of this batch's apply plus the six re-attributed
rows, each of which names the cache its quote came from — and
`of_those_found_in_that_file` is 116 of 116, so the field is load-bearing:
`verify_evidence.py` opens the file the row claims (`textindex.cache_file`) first
and only falls back to searching the DOI's other caches when that file is
missing. Provenance is being checked, not re-derived. That is also how the
re-attribution was proved harmless: no row's `text_file` pointed at the name that
moved, and the totals did not change when it did.

Clone parity is literal, not approximate, and it has been re-measured after every
batch since — after the label repair, after the second SI intake, after the 33-row
write and the cache re-attribution, after the six-row DOI correction and again after
the 78-row write (`scripts/audit/clone_parity.sh`): `verify_evidence.py` run in a fresh
`git clone`
of this repo (`data/audit_20261029/_evidence_verify_clone_test.json`, LFS pointers
skipped — the verifier only reads text caches) prints the block above **character
for character**, including 781 / 350 / 7, `matched in {'si': 192, 'body': 158}`,
111 no-quote DOIs with 110 of them holding cached text, `rows_storing_text_file 194 /
of_those_found_in_that_file 194` and the per-source breakdown. The same report's
`caches` block is now identical in every DOI-level count — 813 DOIs, 703 `main`,
494 `SI` in both columns — and only `paths` is smaller in a clone (3146 against 5013
here), because
this machine additionally holds the working copies that are not in the repo:
`工作_si_main/text_body` (676 caches, reported as `paper_text_work`),
`工作_si_main/text_si` (414, `si_text_work`), `工作_si_main/text` (70),
`工作_1022_1/text` (173) and the two SI intake folders with `工作_si_main/pdf`.
Closing that gap took one real fix this round: `extract_new.py` had produced SI caches
for five Elsevier `.docx` that were themselves never committed, so a reviewer's corpus
was five documents smaller than the one the scan ran against — the drift parity is
meant to catch, now landed as `si/elsevier_20261029` + `si_text/elsevier_20261029`.
Fewer copies, not less evidence — the counts a verdict depends on are equal.
Getting there needed one fix earlier: nineteen of the 1022-batch rows
take their quote from a batch trace, and the seven trace folders that produced them
lived only on this machine. They are committed as `work_1022/traces/judge_1022/`,
and `verify_evidence.TRACES` now reads the committed twin of each working trace
folder.

`naming_regression.py` is green in the clone too — all three verdicts,
`verdict_rename_neutral`, `verdict_writer_contract` and `verdict_intake_registered`
are `true`, and section I
reports **0 conflicts and 0 paged-header `__main` caches** in both columns, which is
the point: a reviewer's clone is
where a mislabel repair either shows up or does not. Sections that count less in a
clone count less only because a clone holds less, and each has a matching number on
this machine:

| section | clone | this machine |
|---|---|---|
| A corpus scan | 3030 files, 2925 canonical, 105 legacy, 0 duplicate slots | 4963 files, 4784 canonical, 179 legacy, 0 |
| B manifest | 2610 repo entries: new targets present 2610, old names gone 2610, 293 moved on by a later manifest, `nothing_deleted` true | the same 2610, `working_entries_absent_here` 0, 392 moved on by a later manifest, 1 collision renamed on disk |
| C round-trip | 3127 names, 0 mismatches | 4995 names, 0 mismatches |
| D legacy spellings | 11/11 | 11/11 |
| E si_probe / audit_body | 199/199 and 762 identical + 34 settled, 0 unexplained | identical reading |
| F counters | 670 / 233 / 7 — read back from the committed `_evidence_verify_20261028.json`, so it is a frozen baseline, not a live count | identical |
| G index | 5 expectations, 5 as expected, 24 paths, corpus 813/703/494 | 5/5, 44 paths, corpus 813/703/494 |
| H writer contract | 14/14 producers routed, 1207 cache names derived, 0 mismatches, 4/4 bad spellings rejected | 14/14 producers routed, 1749 derived, 0 mismatches, 4/4 rejected |
| I kind vs content | 0 strict / 0 paged / 0 conflicts | 0 strict / 0 paged / 0 conflicts |
| J intake registered | no `工作_si_main/si_*/` in a clone, so 0 folders and `all_registered` true | 2 folders, 310 documents, all reachable |

The table above is no longer the check — `clone_parity.sh` runs both guards in the
clone *and* on this machine and hands each pair to `parity_compare.py`, which exits 1
when a difference cannot be explained by a clone holding fewer working copies. The
measured run (V3.7m, `_parity_naming_regression_20261029_150509.txt` and
`_parity_evidence_verify_20261029_150509.txt`) reports `verdict_parity: pass` twice:
every `EQUAL` line is equal, `H_writer_contract.scripts`/`routed_through_cofnames` are
14/14 in both columns, the cache corpus is 813/703/494 in both, and the three counters
that legitimately scale with the tree (`A_corpus.files_scanned` 4963 vs 3030,
`C_round_trip.checked` 4995 vs 3127, `H.cache_name_derives` 1749 vs 1207) are marked
`size-only` rather than silently compared or silently ignored. A negative test is part
of why this is trusted: pointing the tool at the stale `_evidence_verify_20261029c.json`
(670/233) instead of the current one makes it fail with 8 FAIL lines and exit 1.

The current measured run is the one after the SI shelf was flattened and the
duplicate documents deleted (`data/audit_20261030/_parity_naming_regression_20261030_014209.txt`
and `_parity_evidence_verify_20261030_014209.txt`): `verdict_parity: pass` twice,
cache corpus **824 / 701 / 507** equal in both columns, `H` **21/21** producers
routed, and the three size-only counters at 3258 vs 3196 (A), 3299 vs 3293 (C) and
1218 vs 1218 (H). Two lines are `excused` rather than `size-only` — `G_index.corpus.paths`
3318 vs 3312 and `B_manifest.working_entries_absent_here` 0 vs 5 — for the reason the
tool prints with them: a clone holds fewer working copies and no `工作_si_main`, not
less evidence. `clone_parity.sh` now files each round's clone reports under
`data/audit_<today>/` instead of overwriting one fixed folder, so the reports a table
cites stay where the table left them.

Two columns differ for a reason worth stating. Section B's `collisions` is 1 on this
machine and 0 in the clone because that entry is a *working-tree* rename whose
original folder (`工作_si_main/text/`) is not part of the repo: section B only counts a
collision where its directory exists, so a clone cannot see it — and the one it counts
is on disk (`collision_renames_on_disk` equals `collisions` in both). `nothing_deleted`
is `true` in both. `moved_on_by_a_later_manifest` is 293 there and 392 here because
that count walks every successor manifest (`_relabels_20261029.json`,
`_reattribute_20261029.json`) over entries that exist in the reader's own tree; the
99-entry gap is working-tree rows, not a different verdict. Section I used to read
1 paged header in a clone and 2 here — the DOI `10.1038/s41467-020-15918-1` held two
`__main__layout.txt` caches, the committed `paper_text/1022_batch/` copy and the
batch's own `工作_1022_1/text/` copy. Both are gone from that count now, because the
text turned out to be another paper's SI and `fix_cache_doi.py` moved both copies to
`10.1021_jacs.0c05970__SI__layout.txt`; the row is 0/0 in both columns.

Section E used to be the one genuinely different reading — the clone compared against
the pre-apply `_audit_body_candidates_20261028.json` and called all 796 rows identical.
It now splits 762 identical + 34 settled exactly like this machine, because the
re-scored candidates file is committed; `unexplained_differences` is 0 in both.

One label did move with the rename, and it moved the right way: `10.1039/c3ce41091a`'s
article text had been cached as a bare `<doi>_mu.txt` inside the mixed
`工作_si_main/text/` folder, so the old SI-first search counted its quote as
`si` (189 body / 44 si). With the `__main` token in the name it counts as body
(190 / 43). The quote was written from the article and the row says
`paper_source='pdf-body'`; the totals (670 / 233 / 7) are unchanged either way.

## Re-run the audit itself

```bash
# 0. intake a landed batch: dedupe against the corpus, land only what is new,
#    register the folder, then extract what has no cache
python 工作_si_main/check_zip_dupes.py --zip "..." --extract 工作_si_main/si_<tag>
python 工作_si_main/intake_identity.py --dir 工作_si_main/si_<tag> --pages 2 \
    --out 数据文件/_intake_identity_<tag>_<date>.json    # does each file print its own DOI?
python 工作_si_main/intake_identity.py --dir <folder> --quarantine  # only once every file is known
python 工作_si_main/normalize_names.py --dirs 工作_si_main/si_<tag> --as SI    # plan
python 工作_si_main/normalize_names.py --dirs 工作_si_main/si_<tag> --as SI --apply
python 工作_si_main/normalize_names.py --undo --manifest 数据文件/_renames_<date>_<tag>.json
python 工作_si_main/extract_new.py                                            # what is missing
python 工作_si_main/extract_new.py --write                                    # write via cofnames only
python 工作_si_main/check_kind_guard.py --dir 工作_si_main/si_<tag> --out 数据文件/_kind_guard_<tag>.json
```

```bash
# 0b. the browser half: files the user's signed-in Chrome downloads land in
#     ~/Downloads and are claimed by DOI, never by "the newest file there"
python 工作_si_main/browser_intake.py --list                          # what is claimable now
python 工作_si_main/browser_intake.py --queue 数据文件/_si_browser_queue.json --reconcile
python 工作_si_main/browser_intake.py --doi <doi> --name <what it is> --apply
python 工作_si_main/browser_intake.py --doi <doi> --absent --evidence "<what was seen>" --apply
python 工作_si_main/browser_intake.py --doi <doi> --retract --apply   # sha-guarded undo
python 工作_si_main/browser_intake.py --status
```

A claim is only made from a file that has stopped growing, carries `%PDF`/`PK`/OLE
and is ≥10 KB, and is no more than 30 minutes old (`--max-age-minutes`): the
downloads folder holds weeks of earlier files, and "the newest unclaimed one" is
only this DOI's copy if it appeared *now*. `--absent` records the other outcome —
a browser visit that established there is no SI to get — so the same DOI is not
queued a fourth time; `--retract` takes a claim back only while the installed
copy still matches the claimed sha256, and the ledger keeps the retraction with
its reason. Published recipes per publisher (which link actually yields the file,
and where to stop at an IdP form) are in `skills/cof-si-fetcher/SKILL.md`.

```bash
# 0c. crystallographic data: a structure is an SI part, not a separate pile
python 工作_si_main/cif_fetch.py                      # held CIFs / CCDC numbers / what is missing
python 工作_si_main/cif_fetch.py --queue              # -> 数据文件/_cif_queue_<date>.json
python 工作_si_main/cif_fetch.py --from-zip <zip> --doi <doi> --apply   # expand a package's .cif/.fcf
```

A landed folder is not in the corpus until `textindex.FOLDERS` names it: the
list is the definition of "what we hold". On 2026-10-28 the 141-file ACS batch sat
unregistered for an hour, and `reconcile_si.py` reported its 135 DOIs as still
having no SI — which would have put every one of them back in the download queue.
Registering the folder took one line; the guard that makes the omission loud is
`naming_regression.py` section J, which walks every `工作_si_main/si_*/`, asks the
index for each document it finds there and fails the build on one that does not
resolve. `verdict_intake_registered` is its own claim, and the exit code now
requires it alongside rename neutrality and the writer contract.

```bash
# 0d. one shelf of SI, and one copy of every document on this machine
python 工作_si_main/si_flatten.py                    # the plan: si/<batch>/ -> one shelf
python 工作_si_main/si_flatten.py --apply            # git mv + 数据文件/_si_flatten_<date>.json
python 工作_si_main/corpus_cleanup.py                # per file: stored / failed the check / not checked
python 工作_si_main/corpus_cleanup.py --apply        # delete the first two only, and account for them
python 工作_si_main/corpus_cleanup.py --correct --manifest <manifest>   # stop claiming reverted deletions
python 工作_si_main/corpus_cleanup.py --undo --manifest <manifest>      # which counterparts still cover it
```

Neither command is a tidy-up; both are measurements that happen to move bytes.
`si_flatten.py` answers "what do we hold for this DOI" with one shelf instead of
six batch folders, and it refuses to move anything while a conflict is open
(`--apply` writes `_blocked.json` rather than clobbering an applied manifest).
Moves go through `git mv` because every path under `si/**` is an LFS filter, and
a plain rename hands git a delete plus an add. `corpus_cleanup.py` deletes only a
file whose bytes it has re-hashed in a repo-tracked counterpart, or one that fails
the document check *and* is not the sole copy — a 4 KB zip named
`GitHub代码_找不到SI_*` is a failed download somebody must still answer for, so it
is kept as `below_10000_bytes__sole_copy`. Everything else stays: not-checked is
not the same as wrong.

The hazard both tools now guard against is a folder that is not a folder.
`论文文件/papers` and `代码_数据获取/papers` are links into
`_repo/cof-smiles-cleaner/papers`; Windows reparse points are not reported by
`os.path.islink`, so a recursive walk descends into the repository and sees the
tracked PDFs as local duplicates. The first `--apply` deleted **1264 repo files**
that way before `git -C _repo status --short` showed 1264 `D` and
`git restore -- cof-smiles-cleaner/papers` brought them back. `off_limits()` now
resolves every candidate's realpath and refuses one that leaves the project or
enters `_repo`, the walk prunes and *reports* those folders (`links_skipped`),
and `os.path.samefile` keeps a file from being called its own twin.

```bash
# 0e. the two places debris collects: the download folder and the corpus root
python 工作_si_main/downloads_triage.py               # every file in ~/Downloads, classified
python 工作_si_main/downloads_triage.py --install     # hand the candidates to their producer
python 工作_si_main/downloads_triage.py --apply       # retire the provable ones + manifest
python 工作_si_main/downloads_triage.py --recover 数据文件/_downloads_triage_<date>_plan.json
python 工作_si_main/scratch_sweep.py                  # root loose files: keep / cited / trace / archive
python 工作_si_main/scratch_sweep.py --apply          # move them out, prove the index did not move
python 工作_si_main/scratch_sweep.py --undo --manifest <manifest>
```

Both answer the same question at a different door: *is this byte string already
accounted for?* `downloads_triage.py` retires a download only against a
**git-tracked** counterpart — an identical copy in a working folder is
`dup_local_only` and stays until `repo_land.py` has committed it — and it never
installs anything itself, because naming belongs to `browser_intake.py` and
`cif_fetch.py`. `held_other_bytes` needs three agreements, not one: same DOI, same
kind, same *shape* (a CIF is not explained away by an SI PDF, which is how two
orphan crystal structures were once scheduled for deletion), and the same page
count, since a different page count is a different document and not a publisher
stamp. `scratch_sweep.py` proves its work by measurement rather than by promise:
`textindex.summary()` before and after must be identical, so a sweep that archived
a corpus file cannot report the root clean. Its manifest is written after every
single change, and `--recover` exists because the 2026-10-30 download pass died on
a missing hash with 71 files already gone and no record of which — the dry run's
`_plan.json` plus the folder as it stands was enough to rebuild the account, and
that reconstruction is now a mode of the tool rather than a story about it.

```bash
# 0f. the working folders themselves: 工作_1022_1, 工作_si_main, 归档_*
python 工作_si_main/workdir_sweep.py                       # the plan, per file, nothing moved
python 工作_si_main/workdir_sweep.py --apply               # land what git lacks, then prune
python 工作_si_main/workdir_sweep.py --keep 归档_分工B_1022/pdf --apply
python 工作_si_main/workdir_sweep.py --undo --manifest 数据文件/_workdir_sweep_<date>.json
```

`scratch_sweep.py` reaches the corpus root; the folders the audit *works in* are a
second, larger pile, and the first rule there is that an archive is not debris. The
2026-10-30 sweep of `归档_分工B_1022` found 126 article bodies of which ~111 DOIs
exist nowhere else in the corpus — so `rm` would have been a data loss dressed as
tidying, and the only safe order is **land, then delete**: `intake_identity.py` to ask
each file which DOI it prints, `normalize_names.py --dirs <shelf> --as main --apply` to
canonise, register the shelf in `textindex.FOLDERS`, `extract_new.py --write`,
`repo_land.py --apply --documents` (210 artefacts / 418 MB, LFS-routed),
`repo_land.py --evidence 归档_分工B_1022=_repo/cof-smiles-cleaner/work_1022/division_B`
for the non-document half of the folder, then `corpus_cleanup.py --apply`. **Un-register
the shelf afterwards**: a registered source folder plus its landed repo copy indexes
every document twice — realpath dedupe collapses reparse points, not two real files —
and a doubled index is what once made `noquote_evidence.py` call correct evidence
`not_best_cache`. Registering the shelf before quarantine would also have hung 13
unconfirmed files (9 `nodoi_*`, 2 unfilled publisher templates, 1 wrong name) under
false DOIs, because the index takes the folder's `--as` claim at face value.
`workdir_sweep.py --keep <prefix>` is how an uncertain paper stays on disk while
everything around it is cleaned; `T.summary()` before and after must be identical.

```bash
# 0g. the clicks no tool may do: one sheet, canonical names included
python 工作_si_main/manual_download_sheet.py --mkdir       # -> 数据文件/_manual_download_sheet_<date>.md/.json
python 工作_si_main/manual_download_sheet.py --all         # include the DOIs a tool could still reach
python 工作_si_main/browser_intake.py                      # reconcile what the browser dropped in ~/Downloads
```

`gap_survey.py` says *which* DOI is missing a document; this says what a human has to
do about the half that is not a tool's to fetch, because the answer used to be spread
over four files with four shapes and still did not name the file to save. Measured on
2026-10-30, not assumed: an unentitled Wiley session bounces `/doi/pdf/` back to
`/doi/abs/`, the EZproxy route stops at the `idp.polyu.edu.hk` login page (credentials
are the user's to type — the agent parks there), and ACS and RSC PDFs both sit behind a
Cloudflare interstitial that is never solved programmatically. So the sheet's 315 lines
(180 bodies / 106 SI / 29 CIF over 43 CCDC deposits, 275 DOIs, 617 rows waiting) are a
queue for the signed-in browser, and each line carries the name `cofnames.name_for`
would have given the file — the naming a hand-saved PDF gets wrong is exactly how one
WeChat flyer became the "body" of 13 DOIs and 36 written rows.

```bash
# 1. body text: score every queued row, skip rows already verified
python 工作_si_main/audit_body_candidates.py
#    -> 数据文件/_audit_body_candidates.json (auto/review/fix/conflict/defer/none)

# 2. write only the auto rows, dry run first
python 工作_si_main/build_body_jobs.py                # only statuses you accept: AUDIT_STATUSES=auto
AUDIT_ROUND=body_audit_YYYYMMDD python 工作_si_main/apply_body_audit.py            # dry run
AUDIT_JOBS=<that jobs file> python 工作_si_main/verify_job_doi_identity.py         # gate 2, exit 1 blocks
AUDIT_ROUND=body_audit_YYYYMMDD python 工作_si_main/apply_body_audit.py --apply    # backs up the DB first

# 3. SI text for the rows the body pass left open
SI_DIR=<dir with the SI files> python 工作_si_main/si_probe.py
SI_DOIS=<doi>[,<doi>...] SI_OUT=数据文件/_si_probe_<tag>.json python 工作_si_main/si_probe.py
python 工作_si_main/build_si_jobs.py
AUDIT_JOBS=数据文件/_audit_si_apply.json AUDIT_ROUND=si_audit_YYYYMMDD \
  python 工作_si_main/apply_body_audit.py
AUDIT_JOBS=数据文件/_audit_si_apply.json AUDIT_SRC=si \
  python 工作_si_main/verify_job_doi_identity.py --out 数据文件/_identity_<tag>.json

# 3b. a paper with more than one step: cut the paragraph that MAKES this row's
#     material, do not reuse the paragraph the probe matched on
ROWS=878,879,2782,2783 DOI=10.1021/jacs.0c05970 SRC=si \
  python 工作_si_main/cut_si_jobs.py --out 数据文件/_audit_si_jobs_<tag>.json

# 3c. rows that carry no DOI at all: ask the corpus we already hold before
#     queueing any download, then package the surviving leads for gates 1 and 2
python 工作_si_main/scan_nodoi_corpus.py --out 数据文件/_nodoi_corpus_scan_<date>.json
python 工作_si_main/build_nodoi_jobs.py --scan 数据文件/_nodoi_corpus_scan_<date>.json \
  --jobs 数据文件/_nodoi_lead_jobs_<date>.json --table 数据文件/_nodoi_lead_review_<date>.md
AUDIT_JOBS=数据文件/_nodoi_lead_jobs_<date>.json AUDIT_ROUND=nodoi_corpus_<date> \
  python 工作_si_main/apply_body_audit.py           # gate 1, dry: accepted/rejected
AUDIT_JOBS=数据文件/_nodoi_lead_jobs_<date>.json \
  python 工作_si_main/verify_job_doi_identity.py --out 数据文件/_nodoi_gate2_<date>.json
# re-pack with gate 2's verdicts: rows whose document shows no identity mark drop
# out of the job file and appear in the review table under "拦下的" instead
python 工作_si_main/build_nodoi_jobs.py --scan 数据文件/_nodoi_corpus_scan_<date>.json \
  --gate2 数据文件/_nodoi_gate2_<date>.json \
  --jobs 数据文件/_nodoi_lead_jobs_<date>.json --table 数据文件/_nodoi_lead_review_<date>.md
AUDIT_JOBS=数据文件/_nodoi_lead_jobs_<date>.json AUDIT_ROUND=nodoi_corpus_<date> \
  python 工作_si_main/apply_body_audit.py           # dry; --apply only on a go-ahead

# 3d. all of 3c, plus the mention trail and the open-channel fetch, as one command
python 工作_si_main/nodoi_hunt.py --date <date> --tag nodoi --crossref --fetch
#   add --write to apply gate 1 (it backs the database up first) and run gate 3;
#   --fetch ends by landing, extracting, re-scanning and diffing the scans, so the
#   run itself says whether the download bought anything (verdict_gain)
python 工作_si_main/scan_diff.py --before 数据文件/_nodoi_scan_<date>.json \
  --after 数据文件/_nodoi_scan_after_<date>.json --out 数据文件/_nodoi_scan_diff_<date>.txt

# 3e. reading a finished batch back, with the tools rather than by eye
python 工作_si_main/spotcheck_rows.py --round nodoi_corpus_<date>   # quotes still verbatim in the cache each row names
python 工作_si_main/index_ls.py --doi 10.1016/j.desal.2020.114312    # what the index holds for one DOI (sizes, 0-byte, missing SI parts)

# 3f. rows already labelled synthesis-verified that store no quote at all - they
#     cannot survive a clone check, so re-evidence them instead of trusting the label
python 工作_si_main/noquote_rows.py                    # -> _noquote_rows_<date>.json (+ report)
python 工作_si_main/noquote_evidence.py                # -> _noquote_candidates_<date>.json
python 工作_si_main/noquote_jobs.py --cut-check \
  --out 数据文件/_noquote_jobs_<date>.json             # cuts the making step, holds the rest
AUDIT_JOBS=数据文件/_noquote_jobs_<date>.json AUDIT_ROUND=noquote_<date> \
  python 工作_si_main/apply_body_audit.py > 数据文件/_noquote_gate1_dry_<date>.log   # gate 1, dry
AUDIT_JOBS=数据文件/_noquote_jobs_<date>.json \
  python 工作_si_main/verify_job_doi_identity.py --out 数据文件/_noquote_gate2_<date>.json
python 工作_si_main/noquote_review.py                  # -> _noquote_review_<date>.md

# 3g. a matcher change is a claim about a whole population, so measure it
python 工作_si_main/noquote_evidence.py --out 数据文件/_noquote_candidates_<date>_before.json
#   ... edit audit_body_candidates.py ...
python 工作_si_main/noquote_evidence.py --out 数据文件/_noquote_candidates_<date>_after.json
python 工作_si_main/matcher_diff.py \
  --before 数据文件/_noquote_candidates_<date>_before.json \
  --after  数据文件/_noquote_candidates_<date>_after.json \
  --out    数据文件/_matcher_diff_<date>.txt      # verdict_matcher_delta_explained
python 工作_si_main/noquote_evidence.py --trace    # every window the matcher considered
python 工作_si_main/noquote_jobs.py --cut-check --only-rows 2875,2876 \
  --out 数据文件/_noquote_jobs_<date>_<tag>.json   # narrow the queue to the rows being written

# 4. which DOIs still have no paper / no SI on disk
python 工作_si_main/reconcile_si.py
python 工作_si_main/gap_survey.py --out 数据文件/_gap_survey_<date>.txt
python 工作_si_main/gap_survey.py --queue            # + 数据文件/_fetch_queue_<date>.json

# 4b. the open-channel half of that queue, and the container each landed file really is
SI_QUEUE=数据文件/_fetch_queue_<date>.json python 工作_si_main/fetch_elsevier.py      # PII mmc, any container
python 工作_si_main/fetch_springer_nature.py <prefix>                                # ESM; ext from the URL
#   SI_QUEUE is required for a batch: with no env set both fetchers read the standing
#   数据文件/_si_queue_20261027.json, so a bare run refetches an old queue, not today's
python 工作_si_main/normalize_names.py --dirs 工作_si_main/pdf --as SI --apply       # intake rename + manifest (a no-op when the fetcher wrote canonical names, still run)
python 工作_si_main/fix_doc_ext.py                       # dry run: name says pdf, bytes say docx
python 工作_si_main/fix_doc_ext.py --apply               # rename to the true container, _relabels_<date>_<hhmmss>_docext.json
python 工作_si_main/extract_new.py --write               # parse what landed (pass si/<doi> subfolders: the walk is not recursive)
python 工作_si_main/index_ls.py --doi <doi>              # a cache per document? documents without a cache = 0?
python 工作_si_main/gap_survey.py --show 40 --queue      # re-measure: what did this batch buy?

# 5. a cache whose file name carries the wrong DOI - read the plan, then move it
python 工作_si_main/fix_cache_doi.py --from <doi> --to <doi>          # refuses without Crossref
python 工作_si_main/fix_cache_doi.py --from <doi> --to <doi> --apply  # manifest, or
python 工作_si_main/fix_cache_doi.py --undo --manifest 数据文件/_reattribute_<date>.json

# 6. durability: is every quote readable by someone who only has the repo?
python 工作_si_main/repo_lint.py --strict            # exit 1 if a written row names a file a clone lacks
python 工作_si_main/repo_land.py                     # dry run: what exists only on this machine
python 工作_si_main/repo_land.py --apply             # land text caches as plain git objects
python 工作_si_main/repo_land.py --db                # dry run: rows where the repo DB differs
python 工作_si_main/repo_land.py --db --apply        # row-index diff first, then copy, refuse on row count
python 工作_si_main/repo_land.py --manifests         # dry run: _relabels_/_reattribute_/_cache_retirements_ the repo lacks
python 工作_si_main/repo_land.py --manifests --apply # a same-named manifest with other bytes lands under __<sha8>
python 工作_si_main/repo_land.py --date <date> --artefacts --apply   # every 数据文件/_*<date>* report -> data/audit_<date>/
python 工作_si_main/repo_land.py --apply --documents # documents too - routes through LFS, say so first
python 工作_si_main/repo_land.py --evidence 工作_1022_1=_repo/cof-smiles-cleaner/work_1022/division_B --apply
python 工作_si_main/mirror_scripts.py                # dry run: which 工作_si_main scripts the repo copy lags
python 工作_si_main/mirror_scripts.py --apply        # copy workdir -> repo (clone_parity.sh copies the other way)
python 工作_si_main/retire_caches.py                 # dry run: caches that hold nothing
python 工作_si_main/retire_caches.py --apply --reason "<why>"   # manifest section B can read
python 工作_si_main/retire_caches.py --name <basename> --apply --reason "<why>"  # retire a specific wrong document
python 工作_si_main/prune_backups.py                 # dry run: which database backups are already durable
python 工作_si_main/prune_backups.py --apply         # delete them + 数据文件/_backups_pruned_<date>.json
python 工作_si_main/prune_backups.py --undo 数据文件/_backups_pruned_<date>.json   # what git can still hand back
```

Three gates stand between a scored job and the database, and they check different
things, which is why one passing does not excuse skipping another:

1. `apply_body_audit.py` - the quote is verbatim in a cached text of the right
   kind, coverage ≥ 0.8, and the row's COF name is inside the quote.
2. `verify_job_doi_identity.py` - the document the quote came from really belongs
   to the DOI the job claims. Three signals: the DOI printed in the document, the
   row's `paper_title` in its first 800 characters, and - only when both of those
   fail - Crossref's title for the claimed DOI matched against the first 1200
   characters (`crossref.py`, answers kept in `数据文件/_crossref_titles.json`, so
   the verdict can be re-checked offline). A DOI occurrence at or after the
   document's reference heading, or inside a `journal year, volume, doi:` citation,
   is labelled `cited-in-reference` and does **not** count: every paper cites other
   papers, and on 2026-10-29 that single reference-list hit is what made a
   mislabelled cache look verified. `verified_by_crossref` in the report says how
   many DOIs rest on the external lookup; `CROSSREF=off` runs the gate without it.
3. The row-index diff against the timestamped backup - which rows changed, and
   only the fields that were supposed to change. Never a comparison on
   `cof_name`/`paper_doi`: over a thousand rows have an empty DOI and collide.

Gate 2 is a separate command because it needs a network call and the others do
not; run it before `--apply`, and treat exit 1 as a block, not a warning.

Step 3f exists because a label is not evidence. On 2026-10-29 the rows reading
`synthesis-verified` with an empty `paper_evidence` were counted rather than
trusted: 403 rows over 111 DOIs, of which 110 already had text on disk. The pass
then splits them by what the text can actually support - 26 rows over 17 DOIs
pass both gates and are ready to write (a go-ahead is needed first), 152 have a
quote that does not clear the gate, 225 have no synthesis paragraph at all (70
DOIs), and 4 have no text (1 DOI). The review file prints the split, and every
row it holds carries the reason it was held instead of a repaired quote.

Gate 1 cannot see which *step* a quote belongs to: it asks that the row's name and
conditions appear in the paragraph, and a two-step paper's second paragraph
satisfies that while using the row's material as its starting material. That is
why the jobs for `10.1021/jacs.0c05970` were cut by `cut_si_jobs.py` rather than
handed over from `si_probe.py` — a quote must *make* the material (heading or
making-verb, names matched as whole tokens) or the row is reported instead of
packaged. Passing gate 1 anyway would have been easy and wrong.

A write is sometimes two passes: the first puts in DOI, source and quote, the
second runs the same jobs with a `note` field so `audit_notes` records what was
withdrawn and who approved it. Gate 3 then reports the second pass as exactly one
changed field per row (`audit_notes`), which is what makes it checkable that the
note pass moved nothing else.

Missing text is never guessed at: rebuild it from the PDF with

```bash
python 工作_si_main/extract_all_pdfs.py            # dry run: what would be extracted
python 工作_si_main/extract_all_pdfs.py --write    # PyMuPDF, skips *_SI* files
```

## What the checks turned up, and what was done about it

Six findings are listed below. The first, third, fourth and fifth are corpus
findings, not rename regressions — the regression verdicts stay `true` because
nothing the pipeline did was wrong. The first and third have been repaired; the
fourth needed a write to committed file names *and* to rows whose DOI had already
been written, so it waited for an explicit go-ahead, which arrived on 2026-10-29;
the fifth is a queue prepared for that same go-ahead and nothing more. The sixth is
neither: it is a durability finding, and the part of it that a text cache could fix
is fixed.

**1. 98 DOIs whose `__main` document is actually the SI — repaired.** Section I
found 94 of them on 2026-10-28: a `__main` cache that opens with
"SUPPORTING/SUPPLEMENTARY INFORMATION" at position 0 *and* sits ≥0.90 inside the
same DOI's `__SI` cache; 182 of the 186 `papers/<doi>__main.pdf` copies involved
open their first page the same way. The cause is historical — bare `<doi>.pdf`
files landed in `papers/` with no name token, so rule 4 (the folder) decided the
kind before rule 2 (the header) existed.

`scripts/audit/relabel_si.py` re-derives the conflicts from the corpus instead of
reading a frozen list, and adds a third signal that catches 4 more —
`10.1002/advs.202101884`, `10.1002/smll.202006882`, `10.1002/smll.202102944`,
`10.1126/sciadv.aeb5242`. Section I could not see them because their DOI had a
`__SI` *PDF* but no `__SI` *cache* to compare against, and their caches open with a
Wiley copyright line rather than the header; comparing the SI PDF's own first pages
against the `__main` cache (cut 0.60) does see them, and does it with the article
copies as a veto — how much of the SI's opening is in this file, versus how much is
in a file that still looks like the article. The veto matters: without it, an RSC
paper whose experimental section lives in the body
(`10.1039/c9nr08007d`, 0.74 of the SI's first pages present in the article text)
gets flagged as its own SI.

Applied: **390 files renamed** (293 text caches + 97 PDFs) into `__SI` /
`__SI-<n>` names — 195 distinct (DOI, extension, part) slots — with 0 collisions,
0 failures and nothing deleted; the part number comes from content (which existing
SI part is this text?), not from the next free slot. 292 of the 390 are committed
files in `_repo`, so they land in git as renames.

DB: **77 rows relabelled `pdf-body` → `pdf-si`**, 3 more than the 74 estimated
(`smll.202006882` ×2, `smll.202102944` ×1 — the same 4 newly caught DOIs). A row is
only touched when its own quote is found verbatim in a file this plan renames;
93 `pdf-body` rows on conflict DOIs were left alone because their quote lives in a
cache that stays `__main`. 93 `leave` + 77 relabel, and `paper_evidence.section`,
`source` and a `relabel` note carrying the evidence string follow the move. Backup
first (`临时与备份/cof_data_smiles_dois.bak_20261028_174745.json`), then an
**index-aligned** diff against it: 2954 → 2954 rows, 77 changed, only
`paper_source` / `paper_evidence` / `audit_notes`, no unexpected field.

The verification chain after the repair:

| | before | after |
|---|---|---|
| `verify_evidence.py` totals | 670 / 233 / 7 | 670 / 233 / 7 (unchanged) |
| matched in | body 190 / si 43 | body 104 / si 129 |
| rows by source | `pdf-body` 160, `pdf-si` 44 | `pdf-body` 83, `pdf-si` 121 |
| `matched_file_canonical` | 233/233 | 233/233 |
| rows storing `text_file` / found in it | 0 / 0 | 77 / 77 |
| regression section I | 94 DOIs flagged | **0 conflicts** |
| `verdict_rename_neutral` / `verdict_writer_contract` | true / true | true / true |

86 quotes moved from the `body` bucket to the `si` bucket in that diff — 77 of them
the rows just relabelled; the other 8 `pdf` + 1 `epmc` rows never claimed "body",
so they were reported, not silently rewritten.

```bash
python 工作_si_main/relabel_si.py                        # plan only -> _relabel_si_plan_<date>.json
python 工作_si_main/relabel_si.py --apply-rename         # files, with _relabels_<date>.json
python 工作_si_main/relabel_si.py --apply-db             # rows, after a timestamped DB backup
python 工作_si_main/relabel_si.py --undo --manifest 数据文件/_relabels_<date>.json
```

The eight non-`pdf-body` source labels on those DOIs (`epmc` 74, `pdf` 9,
`manual` 1, `crossref` 1) stay as they are: they cite a text we do not hold, so
nothing here can say which half of the paper they read.

**2. The intake backlog is cleared.** `工作_si_main/pdf/` held 157 DOI documents
(104 PDFs, 53 Word files; 10 `.cif`, 1 `.fcf`, 2 legacy `.doc` out of scope); 22
already had a cache and `extract_new.py --write` produced the other 134 (1 refused
as `too_small`, 0 errors), all named through `cofnames` — 82 `__mu`, 53 `__docx`.
A delivered SI zip is deduped before it lands:

```bash
python 工作_si_main/check_zip_dupes.py --zip <SI_downloads.zip>   # -> _zip_dupes_<date>.json
```

The 2026-10-28 batch was 168 entries over 167 DOIs, **all 168 byte-identical to
files already on disk**, so nothing was landed and no rename was needed. 84 of
those DOIs are in finding 1's conflict list and for 86 the same bytes also sit in a
file named `__main` — the dedupe report is the scale check, while the four DOIs
that took finding 1 from 94 to 98 were caught by the repair's PDF-first-page rule,
which section I did not have.

**3. One more mislabel candidate — repaired on 2026-10-29, and it turned out to be worse than a kind error.**
`10.1038/s41467-020-15918-1`'s only cached text (the 20261022 batch, working copy plus the
committed `paper_text/1022_batch/` twin) was named `__main` and was in fact Supporting
Information: it opens `S1 Supporting Information for Crystalline and Stable
Benzofuran-Linked Covalent Organic Frameworks from Irreversible Cascade Reactions`, runs to
pages S1–S20 with 32 `Figure S`/`Table S` references and no Abstract anywhere. The 98-DOI
repair could not see it for two reasons that are now both fixed: the header rule was anchored
at character one and this file's first token is the page marker `S1`, and the containment
rule needs an `__SI` cache for the same DOI — this DOI had none. `relabel_si.py` now accepts
a page-marked banner when the document also carries ≥ 5 `Figure S`-style cross-references
(`paged_si()`), and section I reports it in its own line
(`main_caches_opening_with_a_paged_si_header`) rather than folding it into the strict count.
Both copies were renamed to `__SI__layout.txt` (manifest
`数据文件/_relabels_20261029.json`, 2 renamed, 0 failed).

Re-scoring those six rows then produced 4 `auto` jobs whose quotes were verbatim in that
cache at coverage 1.000 — and the identity gate refused them, which is how the second, bigger
error surfaced: the cache is not that DOI's SI at all. Its own banner title and its eight
authors (Yan Su, Yuejuan Wan, Hong Xu, Ken-ichi Otake, Xiaohui Tang, Liangbin Huang, Susumu
Kitagawa, Cheng Gu) are 10.1021/jacs.0c05970's, per Crossref; 10.1038/s41467-020-15918-1 is
"Confining H3PO4 network in covalent organic frameworks enables proton super flow" by Tao,
Zhai, Wonanke, Addicoat and Jiang — a different paper, whose string appears in the file
exactly once, as the last element of a numbered reference. So the gate was hardened: a DOI
occurrence at or after the reference heading, or in a `journal year, volume, doi:` citation,
is `cited-in-reference` and is no longer an identity mark. Before that rule, the gate scored
this file `verified`.

`fix_cache_doi.py` then moved both copies to `10.1021_jacs.0c05970__SI__layout.txt`
(2 renamed, 0 failed, manifest `数据文件/_reattribute_20261029.json`, `--undo` tested:
undo 2/2 then re-apply 2/2). It refuses to move a file unless Crossref matches the
document's own head for `--to` (frac ≥ 0.75, run ≥ 5) and does **not** match it for
`--from` — here 1.00/10 against 0.30/3. The corpus held 10.1021/jacs.0c05970's main text and
PDF and no SI, and held no document at all for 10.1038/s41467-020-15918-1, which is now the
true state: that DOI has 0 caches, and its name no longer claims otherwise. All six rows'
materials (GS-COF-1/-2, -COOH variants, H3PO4@GS-COF-*-COOH) appear in the JACS main text
(4–29 times each) and in its SI (4–15); none of them is in the Nat. Commun. paper's
author list or subject.

**4. The six GS-COF rows' DOI — corrected on the user's go-ahead, 2026-10-29.** A written
DOI is only withdrawn by a person, and that is what happened: the six rows (878,
879, 2782–2785) carry `paper_doi: 10.1021/jacs.0c05970`, `paper_source: pdf-si`, a
verbatim SI quote at coverage 1.0, `text_file: 10.1021_jacs.0c05970__SI__layout.txt`
and an `audit_notes` line that records the withdrawal and who approved it. The
earlier rehearsal is kept as history (`_audit_si_jobs_whatif_jacs_20261029.json`,
`_apply_whatif_jacs_20261029.log`, `_identity_whatif_jacs_20261029.json` — 4 jobs,
gate 1 accepted 4 / rejected 0, gate 2 `verified` resting on the Crossref signal
because the DB holds those rows' title in Chinese, which yields no Latin tokens),
but the jobs that were actually written are the six in
`_audit_si_jobs_jacs6_20261029.json` plus the same six with notes in
`_audit_si_jobs_jacs6_noted_20261029.json`, with both apply logs and gate 2 in
`data/audit_20261029/`.

Packaging them needed a new tool, because four of the six were *wrong evidence
attempts* waiting to happen. `si_probe.py` scores a paragraph on "this row's name
plus conditions", and in a two-step paper the next step's paragraph satisfies
that perfectly while naming the row's material as its **starting material**: for
`GS-COF-1-COOH`, `Synthesis of H3PO4@GS-COF-1-COOH and H3PO4@GS-COF-2-COOH. To a
50 mL one-neck flask containing 25 mL of 12 M H3PO4 was added 100 mg of
GS-COF-1-COOH or GS-COF-2-COOH` has an amount, a temperature, a time and the name.
Writing that as GS-COF-1-COOH's synthesis would be the forbidden move — a later
step's recipe pasted onto an earlier material. `cut_si_jobs.py` therefore cuts a
quote only where the material is *made*: in a procedure heading that names it, or
after a making-verb (`to give`, `yielded`, `afforded`, `was dried to produce`),
with names matched as whole tokens so `GS-COF-1` is never "found" inside
`GS-COF-1-COOH`. Rows 2782/2783 share the one heading that makes both products in
one operation — same recipe, so same conditions, each row keeping its own record,
which is the standing rule and what the user confirmed; rows 2784/2785 likewise
share the impregnation paragraph. Gate 3 after each of the two passes reports
changed rows exactly `[878, 879, 2782, 2783, 2784, 2785]` (`_rowdiff_jacs6_20261029.txt`):
first `paper_doi` / `paper_source` / `paper_evidence` / `audit_notes`, then
`audit_notes` only; 0 condition changes, and 0 rows still cite the withdrawn DOI.

**5. The 1672 rows with no DOI: 78 of them are already answered by the corpus on disk.**
These rows have a name, monomers, conditions and PXRD and nothing else, and none of
them has a `paper_title`, so provenance has to be *found*, not re-checked. Before
queueing ~1600 downloads, `scan_nodoi_corpus.py` asks the cheap question: does this
material's name appear in one of the 1128 cached documents as something that paper
**made**? Measured 2026-10-29: 231 rows have a making hit, 101 of those are
corroborated by a value the row itself stores (temperature, time, solvent, catalyst
or ligand abbreviation), 475 rows are mention-only and 945 do not appear in the
corpus at all.

The scan is deliberately stricter than the quote cutter, because a lead here goes to
a person instead of through two gates. The sentence-level vetoes are the reference
list (the rule borrowed from gate 2, so it cannot drift), a journal-year-volume
citation inside a sentence — the `sp2c-COF` hit came from `2020, 132, 12260 - 12267 …
yielded sp2c-COF quantitatively`, another paper's result — the publisher's download
watermark, and `according to the previously reported procedure` (`TpPz`). They threw
away 854 sentences on this run; they cost 10 of the rows a first, un-vetoed pass
had called corroborated, and the widened product grammar added 28 more, which is
how 83 became 101.
`build_nodoi_jobs.py` then applies gate 1's own tests and gate 2's verdict, and queues
78 rows across 62 DOIs — 58 of them verified by a DOI printed in the document, 20
resting on the Crossref title alone because the row has no title of its own and the
cache prints no DOI string. The 23 it refused are in the review table with the reason:
8 where the row's name is not spelled literally inside the sentence (the scan allows
a separator-free spelling, gate 1 does not), 8 quotes too short to carry a recipe,
and 7 rows on 5 DOIs (`10.1002/anie.202218868`, `10.1002/anie.202303606`,
`10.1002/anie.202410300`, `10.1021/jacs.4c14971`, `10.21203/rs.3.rs-3402628_v1`) whose
cached text carries no identity mark at all. Gate 1 was rehearsed dry
(`accepted=78 rejected=0`), the queue was handed over, and on the user's go-ahead the
78 rows were written: backup `…bak_20261029_133325`, gate 3 by row index reports
**78 rows changed, exactly five fields each** (`paper_doi`, `paper_match`,
`paper_source`, `paper_evidence`, `audit_notes`), **0 rows whose existing DOI was
replaced**, 2954 → 2954 rows (`_rowdiff_nodoi_20261029.txt`). Verified went 703 →
**781** and rows storing a quote 272 → **369** (`_evidence_verify_20261029_afternodoi.log`).
Re-running the scan the same afternoon leaves 1594 rows without a DOI, 153 making
hits and 23 corroborated — that second queue (3 rows after gate 2 refused the rest)
is a rehearsal only, nothing of it was written.

**The 475 mention-only rows are a fetch list, not a write.** A mention is the
material appearing as somebody else's starting material, comparison or figure
caption, so it cannot give a row a DOI; `build_nodoi_mention_queue.py` uses it only
for where it points. Measured: the 472 rows with an attributed mention are mentioned
by 243 DOIs **that are all already on disk** — fetching them buys nothing — and only
37 sentences carry a numbered marker that resolves into that paper's own reference
list. An entry almost never prints a DOI, so `crossref.search_bib()` resolves the
string, accepted only when year, volume and the **first author's surname** all agree;
matching any author had put `Online legal driving behavior monitoring for
self-driving vehicles` forward as a COF reference because a "Wang" sits third on its
author line. That leaves **34 rows with a trail, 38 trail DOIs and 28 to fetch**
(7 open-channel, the rest a person's job — no shadow library anywhere in this
pipeline). Two mechanical traps showed up building it: the mention offsets are
counted in `squash(clean(text))`, so re-reading the raw cache slides every window and
finds no trail at all; and a regex capture cut short (`10.1002/anie.202`,
`10.1021/acs.nanolett.5`) is not a DOI, so the suffix must carry four digits before
anything is queued.

**What the 28-line fetch list returned, measured the same day.** The driver's fetch
step handed the 7 open-channel DOIs to the two no-login fetchers: Springer/Nature
landed `10.1038/s41467-024-48862-5` (3 SI PDFs → `si/nature_20261029`, 2 usable text
caches, the third volume is image-only and its cache was retired rather than kept at
0 bytes — at the time by hand, which is exactly the move finding 6 now forbids: the
same deletion goes through `retire_caches.py` and leaves a manifest), and the Elsevier
CDN found no `mmc` for the other 6 — it resolved the
article and returned "no mmc found", which is a fact about the paper, not a failure of
the fetcher. The re-scan after landing is the honest part: `documents_scanned` went
1128 → 1134 and **the record of every one of the 649 detail rows was byte-identical**
(`数据文件/_nodoi_scan_20261029c.json`) — the paper that 20 rows' citations pointed at
turns out not to make any of our materials. The remaining 21 trail DOIs are Wiley /
ACS / RSC and go to `data/audit_20261029/_browser_queue_nodoi_20261029b.json` for a
person with an entitlement; no mirror is in the loop.

Both halves of that measurement are tools now, so a reviewer re-runs them instead of
trusting this paragraph: `scan_diff.py` produced the 1128 → 1134 / 649-rows-identical
statement (`data/audit_20261029/_nodoi_scan_diff_20261029.txt`), `spotcheck_rows.py`
reads the 78 written rows back through the verifier's own resolver
(`_spotcheck_nodoi_20261029.txt`: **78/78 clean**, every quote still verbatim in the
cache that row names), and `index_ls.py` answers what the index holds per DOI,
0-byte caches and SI volumes with no cache for a part included.

**6. The evidence was verbatim and still not durable — repaired on 2026-10-29.**
Every check above asks whether a quote appears in a text file. None of them asked
whether a person who cloned the repository could *open* that file. `repo_lint.py`
asked it, and the first run failed: three written rows — 2475 `COF-Bmim`,
2476 `COF-MC4trim`, 2477 `COF-AC4trim`, all `10.1016/j.cej.2024.150913` — stored a
`paper_evidence.text_file` pointing at `10.1016_j.cej.2024.150913__SI__docx.txt`,
a cache that existed in `工作_si_main/` and nowhere in `_repo`. Those rows pass
gate 1 on this machine and reproduce as a missing file everywhere else, which is
the same defect the parity harness was built to catch, only in the direction the
harness could not see: a clone reports what *it* finds, and nothing told it that a
row had cited a path it never held.

The wider census behind those three rows: **143 text caches** (3,664,192 bytes) and
**27 documents** (~113,683,179 bytes) existed only here. `repo_land.py --apply`
landed the 143 caches as plain git objects — 134 into
`si_text/working_backlog_20261029/`, 9 into `paper_text/working_backlog_20261029/`,
`landed 143 | skipped 0 | failed 0`, sha256 checked per file. The 27 documents are
held back behind `--documents` on purpose: they route through LFS, so shipping them
is a storage decision rather than a repair (listed under what is not reproducible).
The empty-cache census found 2 names / 3 paths at 0–1 bytes (the scanned
`10.1002/smll.202070042` PDF, whose `mu` and `layout` extractions both produced no
text); `retire_caches.py` removed them with
`data/audit_20261029/_cache_retirements_20261029_153048.json`, which
naming_regression section B now reads the way it reads a successor rename manifest,
so the guard reports `retired_by_a_manifest: 3` and keeps `nothing_deleted: true`.
Nothing was retired that a row cites (`cited by a row: 0`).

The repair moved no verdict: verified rows stayed **781**, verbatim **350**, partial
**7**, and `rows_storing_text_file / found_in_that_file` stayed **194 / 194**
(`_evidence_verify_20261029_retire.json`), which is the point — durability is about
where a file lives, not what it says. `repo_lint.py --strict` now prints
`verdict_durable: yes` and `clone_parity.sh` runs it as step 0 under `set -euo
pipefail`, so a batch whose rows name a file the repo lacks fails before the clone is
even made. The one-off `python - <<'PY'` probes that measured this the first time are
gone; the numbers above come from `repo_lint.py`, `repo_land.py` and
`retire_caches.py`, and a reviewer re-runs them with the three commands in run-book 6.

**7. The same paper sat on this machine two or three times, and `si/` answered
"which batch" when the question is "which DOI" — repaired on 2026-10-30.**
`si/` had grown one folder per download run (`20261022/`, `20261027b/`,
`acs_20261028/`), because a batch is what a fetcher knows at the time and nobody
asks it later. `si_flatten.py --apply` moved **600 files with `git mv`** over two
passes — the first pass left 174 moves undone because the destination DOI folder
did not exist yet, and `merge_day` folded both passes into one manifest instead of
the second overwriting the first. The shelf is now **437 flat files + 74 DOI
folders + `_intake_notes/20261027b/`** (4 loose files whose name *and* folder
carry no DOI, so nothing may invent one for them). Measured index-neutral before
and after: **824 DOIs / 701 main / 507 SI / 5199 paths**
(`_naming_regression_20261030_flatten.json`, 0 conflicts).

The paper folders were then classified file by file, in the three classes the
round was asked for: already stored, failed the document check, and everything
not yet verified. `corpus_cleanup.py` scanned **5175 files** across six folders,
re-hashed **4462** of them against repo-tracked counterparts of the same size, and
planned **4422 deletions / 7.86 GB**. What actually stands is **1905 deletions /
2,656.2 MB**; the difference is the incident below. Kept: **742 files / 2,815.7 MB**
— 723 `not_stored_not_failed` (another project's retrosynthesis corpus, plus the
138 COF PDFs in `归档_分工B_1022/pdf` that are neither in the repo nor registered
in `textindex.FOLDERS`, so they are a landing candidate and not a deletion) and 19
`below_10000_bytes__sole_copy`, which are failed downloads that are still the only
copy of a claim somebody has to answer for.

The gap between 4422 planned and 1905 standing is the reason the tool now resolves
a realpath before it touches anything. `论文文件/papers` and `代码_数据获取/papers`
are links into `_repo/cof-smiles-cleaner/papers`, and `os.path.islink` does not
report a Windows reparse point, so the walk descended into the repository and read
**1264 tracked PDFs twice** — 2528 of the 4422 planned deletions were the
repository's own files seen through two links. The first 1264 were removed, the
second 1264 failed with WinError 2 because the file was already gone, and
`git -C _repo status --short` is the only thing that said so: 1264 `D`.
`git restore -- cof-smiles-cleaner/papers` brought them back (repo clean, 1265
entries, 3158 counterparts re-verified present, 0 LFS pointers), and
`--correct` then re-hashed every recorded deletion against the disk and moved the
1264 into `not_deleted` with `back_because: present_again` and
`sha256_matches_record: true`, so the manifest stopped claiming deletions that were
reverted. A deletion is not reversible; an account of one can be corrected, and
that is the only repair available.

Pass 2 is the round's last measurement. `repo_lint.py --strict` named **11
documents** that existed only here (73.1 MB of Elsevier, ACS, RSC, Wiley and
chemRxiv SI); `repo_land.py --documents` landed them on the flat shelf — into
`si/<date>/` before this round, which would have rebuilt exactly the batch folders
the flatten had just removed, so the slot is now `si_flatten.landing_target`'s
decision — and with the repo holding byte-identical copies, `corpus_cleanup.py`
deleted the 11 local originals as `stored_in_repo`. Local-only documents went
**11 → 0**, tracked files **4119 → 4130**, and the index did not move at all
(**824 / 701 / 507 / 3318** paths: 11 repo copies replaced 11 local ones).

No verdict moved, which is the claim. `naming_regression.py` exits 0 with
`verdict_rename_neutral`, `verdict_writer_contract` and `verdict_intake_registered`
all true, `deleted_by_cleanup: 1396`, `repo_new_targets_present: 2610` and
`nothing_deleted: true`; section B needed one new witness, because a cache that the
cleanup deleted as a duplicate of a repo-tracked copy is not on disk any more and
used to read as a collision — `collision_where()` now separates
`working_tree` / `repo_after_cleanup` / `nowhere`, and the one collision left is
`10.1038_nchem.2444__SI-2__layout.txt`, whose sha256 `fee387c9…` survives in
`si_text/working_backlog_20261029/`. `verify_evidence.py` still prints **781
verified rows / 350 verbatim / 7 partial**, `rows_storing_text_file` **195** with
**195** found in the file they name, matched in **si 193 / body 157**, no-quote
DOIs **111** of which **110** hold cached text — identical to the pre-cleanup
baseline, because deleting a duplicate changes where evidence lives, not what it
says. `clone_parity.sh` reports `verdict_parity: pass` twice
(`_parity_naming_regression_20261030_014209.txt`,
`_parity_evidence_verify_20261030_014209.txt`), with the only differences being
the excused kind: a clone holds 3312 paths against this machine's 3318 and has no
`工作_si_main` to find working-tree renames in.

## What is honestly NOT reproducible yet

- 403 of the 781 verified rows store no quote at all. They come from the
  20261022 agent batch, whose evidence lived in the per-paper traces; the ones
  that were actually used are archived here (`work_1022/traces/judge_1022`, 7
  DOIs, plus the `work_1027` batch). 111 DOIs are affected, and the position has
  improved since the ACS/SI landing rounds: **110 of the 111 now hold their text
  in a cache on this machine** (the only one without is
  `10.1007/s40843-026-4165-1`, the paper whose file name carried the wrong DOI).
  So those rows need a fresh pass through `audit_body_candidates.py` against
  text we already have — the re-download bottleneck that used to make this item
  expensive is gone (publisher channels only if it ever comes back — see
  `skills/cof-si-fetcher`).
- 27 documents (~113,683,179 bytes: the `工作_1022_1/si/` PDFs and one DOCX, plus a
  handful of article PDFs) still have no repo copy. Their *text* is committed and
  citable, so no written row points at a file a clone lacks — `repo_lint.py` counts
  this as local-only, not as a failure — but a reviewer who wants the original PDF
  for one of those DOIs has to ask for it. `repo_land.py --apply --documents` would
  land them through LFS; that is a storage decision, deliberately not taken here.
- 21 quotes (18 `pdf`, 3 `epmc`) cannot be found in any cached text: the string
  was written from a copy we no longer hold, or it came from an SI that was
  never cached.
- 1594 rows have no DOI at all (1672 before the 2026-10-29 write of the 78 reverse
  scan leads). `reconcile_si.py` says 45 queued DOIs have no SI on
  disk (queue 462 | body+SI 322 | SI only 95 | body only 38 | neither 7, 736/806
  rows covered by a downloaded SI), and `data/audit_20261027/_si_browser_queue.json`
  lists 151 DOIs the open channels could not reach, of which **16 still have no SI**:
  6 Wiley whose SI link the fetcher cannot yet discover, 4 ChemRxiv, 3 RSC, 2 Science,
  1 ACS. The other 135 — the ACS block, behind Cloudflare, so they came through a
  signed-in browser and never a mirror — landed as `si/acs_20261028` on 2026-10-28.
  The citation-trail work adds **21 more paywalled DOIs** to that human list
  (`data/audit_20261029/_browser_queue_nodoi_20261029b.json`).
- `papers/*__main__layout.txt` and `paper_text/*__main__mu.txt` are two
  different extractions of the same PDF. They are both kept because different
  rounds matched against different ones; `textindex` orders a DOI's caches best
  extraction first (`mu` > `docx` > `layout`) and `load_body()`, given a quote,
  takes whichever copy actually contains it.
- Widening the trace pool to `work_1022/traces/traces_join*` (168 per-paper
  outputs) is deliberately not done. Those traces list materials with no
  `cof_name`, so attribution falls back to "longest quote for this DOI", which
  pulls a neighbouring material's recipe into a row that never used it. Run that
  way the verifier reports 670 / 302 verbatim / 63 partial / 275 "quote not in
  cached text" / 23 unrecoverable — numbers that look like an evidence collapse
  but are an attribution artefact. Fix the per-material naming in those traces
  before trusting them.
