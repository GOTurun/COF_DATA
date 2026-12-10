---
name: cof-si-fetcher
description: Download Supporting Information for COF-audit papers through open, no-login channels (Elsevier CDN, Europe PMC, Nature/Springer ESM, MDPI) and emit a browser queue for the Cloudflare-only rest. Use when a DOI in 数据文件/_si_queue_*.json needs its synthesis SI, when checking whether a paper's SI is reachable without entitlement, or when triaging which publishers still need a signed-in browser.
---

# COF SI Fetcher

Fills the Supporting-Information gap for the synthesis-audit queue. Only
channels that need no login are automated. Anything behind Cloudflare, Akamai
or a paywall is reported, never bypassed.

Requires Python 3.10+ and `curl_cffi` (`python -m pip install curl_cffi`).

## Run it

```bash
python .claude/skills/cof-si-fetcher/scripts/fetch_si.py --doi 10.1016/j.aca.2024.342502
python .claude/skills/cof-si-fetcher/scripts/fetch_si.py --queue 数据文件/_si_queue_20261027.json --only-missing
python .claude/skills/cof-si-fetcher/scripts/fetch_si.py --queue ... --blocked-out 数据文件/_si_browser_queue.json
```

Flags: `--out` (default `工作_si_main/pdf`), `--manifest` (default
`数据文件/_si_download_manifest.json`), `--source els,epmc,springer,mdpi`,
`--dry-run`, `--force`.

## Naming contract (since 2026-10-28)

Every paper file says what it is in its own name:

```
<doi with / as _>__main.pdf          the article
<doi with / as _>__SI.pdf             its supporting information
<doi with / as _>__SI-2.pdf           second SI file (publisher split them)
<doi …>__main__mu.txt                 PyMuPDF block-order text  <- what the matcher reads
<doi …>__SI__docx.txt                 Word/zip dump of the SI
<doi …>__SI__layout.txt               layout-mode dump (weakest, kept for comparison)
```

Downloads are named through `工作_si_main/cofnames.py` — `si_filename(doi, n, ext)`
— never by hand, and `工作_si_main/textindex.py` is the only place that answers
"where is this DOI's text". Pre-2026-10-28 spellings (`_SI`, `_SI2`, `_mu`,
`_ESM`, `mmc1`) still parse, so old caches keep resolving; new files must not add
another spelling.

Writing is the same contract, guarded: `cofnames.cache_path(out_dir, source, tool)`
/ `write_cache()` take the *document* a cache came from and derive
`<doi>__<kind>[-n]__<tool>.txt`, and `cofnames.assert_canonical(name)` raises
`BadName` for a bare `<doi>.pdf`, a cache with no tool token, or a hand-typed
variant. Every producer goes through one of them — `extract_new.py` (the intake
extractor), `extract_body_text.py`, `extract_all_pdfs.py`, `retext.py`,
`si_probe.py`, `sources.py::_save`, the three `fetch_*.py` — and
`naming_regression.py` section H fails the build if one of them stops doing it.

A batch that lands by hand (browser download folder, an unpacked zip) is intake,
not a rename of your own — and the first question is whether it is new at all:

```
python 工作_si_main/check_zip_dupes.py --zip <file>.zip   # byte-compare against the corpus
python 工作_si_main/check_zip_dupes.py --zip <file>.zip --extract 工作_si_main/si_<tag>
python 工作_si_main/normalize_names.py --dirs 工作_si_main/si_<tag> --as SI      # plan
python 工作_si_main/normalize_names.py --dirs 工作_si_main/si_<tag> --as SI --apply
python 工作_si_main/extract_new.py --write   # SRC_DIRS=<folder> if not 工作_si_main/pdf
python 工作_si_main/check_kind_guard.py --dir 工作_si_main/si_<tag> --out 数据文件/_kind_guard_<tag>.json
```

`check_kind_guard.py` is the audit of the `--as SI` claim itself: it compares every
landed file's cache with that DOI's article cache and reports the two header
spellings, so a batch of articles named as SI cannot be written into rows as
`pdf-si` evidence. It reads only; it fails (exit 1) on a file that has no SI
header anywhere in its first lines and sits at ~1.0 containment with the article.

Then say out loud, in `textindex.FOLDERS`, that the folder exists. A landed batch is
not part of the corpus until its folder is one of those entries: `reconcile_si.py`
answers "what do we hold?" from that list, so an unregistered folder reports all its
DOIs as still having no SI and puts them back in the download queue for a second
fetch. This happened on 2026-10-28 with a 135-DOI ACS batch and is now caught by
`naming_regression.py` section J (`verdict_intake_registered`: every DOI-named document
under `工作_si_main/si_*/` must resolve through the index; the exit code requires it).

The batch folder is scaffolding, and it comes down once the files are in the repo.
`_repo/cof-smiles-cleaner/si/` is one shelf — `<doi>__SI[-n].<ext>` side by side —
with a folder per paper only when that paper holds more than the SI itself (a second
part, a CIF, a `harvest.json`), because the question anybody asks later is "what do we
hold for this DOI", never "what did we download on the 22nd". `si_flatten.py` makes
that true with `git mv` (a plain rename under an LFS filter re-uploads the blob and
loses the rename) and refuses to invent a DOI: a file whose *name* and *folder* both
carry none goes to `si/_intake_notes/<batch>/`, which is also where a fetcher's
manifests and job files belong. `--apply` will not move anything while a conflict is
open, and a second pass folds into the day's manifest instead of overwriting it.
`repo_land.py --documents` asks `si_flatten.landing_target` for the slot, so landing a
new SI cannot rebuild `si/<date>/` behind the flatten's back.

`check_zip_dupes.py` opens the archive without touching the corpus and classifies
every document (including the inside of a Wiley zip-within-zip) against the index
`textindex` builds: `dupe_identical` (SHA-256 of the bytes matches a file already on
disk — the report lists where), `self_dupe` (same bytes twice inside the archive),
`same_doi_other_bytes` (this DOI is on disk but not this file — a second SI part or
a different version) and `new_doi`. Read-only until `--extract <folder>`, which
lands only the non-duplicates under canonical `__SI[-n]` names so the next step is
plain intake. The 2026-10-28 delivery was 168 entries over 167 DOIs and all 168 came
back `dupe_identical`, so the right action was to land nothing; 86 of those DOIs keep
the same bytes under a `__main` name as well, which is what the label repair
(`cof-body-audit` skill, `relabel_si.py`) was about. The zip that came the same
afternoon was a different answer — 148 entries: 3 `dupe_identical` (skipped), 141
`same_doi_other_bytes` (new SI parts of DOIs whose article we already hold — landed)
and 4 `new_doi`; `141 files over 135 DOIs`, because `10.1021/jp807692w` arrives as
seven single-page SI files. Those 4 `new_doi` were not papers at all but CheckCIF
reports whose stem contains a DOI, so they went to `工作_si_main/non_paper_extras/`
rather than into the corpus — `check_zip_dupes.py` has no skip filter yet, so read
the `new_doi` lines before you trust `--extract`. Skip the dedupe step and a
re-delivered zip silently becomes a second copy of a file you already have.

`--as` tells the planner what that folder holds, which is the one thing a folder
of bare `<doi>.pdf` files cannot say about itself; without it a file's own first
lines ("SUPPORTING INFORMATION…") and the content comparison still decide, but
with less to go on. Each run writes its own dated manifest under `数据文件/` and
never touches `_renames_20261028.json`; `--undo` has to be told which manifest
(`--undo --manifest 数据文件/_renames_<stamp>.json`) because reverting the wrong
one is the most expensive mistake this tool can make.

To check a folder obeys the contract, run `python 工作_si_main/normalize_names.py`
with no flags (prints the plan and a validation line — targets, duplicates,
unparseable names — and renames nothing) or the full
`python 工作_si_main/naming_regression.py`.

## Channels (verified 2026-10-27)

| Prefix | Route | Endpoint |
|---|---|---|
| 10.1016 | Elsevier CDN, no entitlement | `ars.els-cdn.com/content/image/1-s2.0-<PII>-mmc<n>.<ext>`; PII from Crossref `alternative-id` |
| any | Europe PMC official zip | `/search?query=DOI:"…"` → `pmcid` + `hasSuppl=Y` → `/PMC…/supplementaryFiles` |
| 10.1038 | Nature | `nature.com/articles/<suffix>` → `static-content.springer.com/esm/…` |
| 10.1007 | Springer | `link.springer.com/article/<doi>` → `media.springernature.com/original/springer-static/esm/…` |
| 10.3390 | MDPI — **not reachable headless** (re-measured 2026-10-30) | the guessed `mdpi-res.com/d_attachment/<journal>/<journal>-<vol>-<art5>/article_deploy/<…>-s00<n>.zip` pattern 404s, and `mdpi.com/<doi>` *and* the `doi.org` resolution both answer a ~2 KB bot page, so 7 queue DOIs (12 rows) go to the browser half. No speculative URL-guessing was written into a fetcher for it |

Details and failure modes: `references/publisher-channels.md`.

## Rules

- Accept a file only when the first bytes are `%PDF`, `PK` or the OLE header,
  and it is at least 10 KB. An HTTP 200 is not proof; Cloudflare error pages
  come back as `text/html`.
- **Take the extension from the URL and name the file by it.** A fetcher that
  hard-codes `.pdf` produces a DOCX on disk wearing a PDF name, which no
  extractor can read and no quote check can see. Measured 2026-10-30: Wiley
  publishes a large share of its SI as `.docx` (4 volumes already on the shelf
  were mis-named, 21 rows stranded behind them) and
  `fetch_springer_nature.py` accepted only `%PDF`, so it discarded a valid
  4,820,348-byte DOCX SI for `10.1038/s41598-023-49628-7`. The container truth is
  one implementation — `cofnames.MAGIC_BY_EXT` / `magic_bytes()` / `magic_class()` —
  shared by the fetchers, the guard and `fix_doc_ext.py`, which repairs a name
  that already lies (`--apply` writes a `_relabels_<date>_<hhmmss>_docext.json`
  the regression counts as a move, not a deletion).
- Every script that *writes a name* belongs in `naming_regression.PRODUCERS`
  (37/37 since the three fetchers, `normalize_names.py`, `fix_cache_doi.py`,
  `relabel_si.py`, `check_zip_dupes.py` and `fix_doc_ext.py` were added). Section H
  proving only the DB writers is how a mis-named file survives for a week.
- `SI_QUEUE` is required for a batch: with no env set, `fetch_elsevier.py` and
  `fetch_springer_nature.py` read the standing `数据文件/_si_queue_20261027.json`,
  so a bare run refetches an old queue instead of today's. `nodoi_hunt.py` always
  passes the batch's own queue file.
- Never retry a Cloudflare/Akamai challenge headlessly and never solve its
  proof-of-work. Move the DOI to the blocked list instead.
- Never type institutional credentials into a script, shell history or file.
  The EZproxy route (`https://ezproxy.lb.polyu.edu.hk/login?url=<raw url>`) is
  driven by the user's own signed-in browser.
- A missing SI does not block the audit: the evidence gate accepts a verbatim
  synthesis paragraph from the body. 454 of 462 queued DOIs already have a body
  under `_repo/cof-smiles-cleaner/papers`.
- "Do we already have this?" is answered through `textindex.pdfs(doi, SI)` (any
  spelling, any folder), not by `os.path.exists(<one guessed name>)` — otherwise
  a legacy file gets re-downloaded under a second name. Runs are resumable
  because of that check.
- After a batch, reconcile the queue with
  `python 工作_si_main/reconcile_si.py`, which rescans disk and rewrites
  `has_si2` / `has_body2`.

## The browser half: `browser_intake.py`

Open channels answer about a third of the queue. The rest is fetched from the
user's own signed-in browser, and those files land in `~/Downloads` under
whatever name the publisher chose (`ja9b00543_si_001.pdf`,
`2019_07_vitaku_chemrxiv_si.pdf`, `17104a58-….tmp`) — no DOI, no kind, sometimes
not even the right extension. `工作_si_main/browser_intake.py` is the only
sanctioned way to turn such a file into a corpus document.

```bash
python 工作_si_main/browser_intake.py --list                # what is claimable
python 工作_si_main/browser_intake.py --reconcile           # DUP / HELD / NEW / UNNAMED
python 工作_si_main/browser_intake.py --doi <DOI> --name <file> --apply
python 工作_si_main/browser_intake.py --absent --doi <DOI> --evidence "what the page showed" --apply
python 工作_si_main/browser_intake.py --retract --doi <DOI> --evidence why --apply
python 工作_si_main/browser_intake.py --queue 数据文件/_si_browser_queue.json
python 工作_si_main/browser_intake.py --status
```

### `session_transfer.py` - the entitled leg without a save dialog (2026-10-31)

The browser half used to need a person: the webview raises a native "where do I save
this", Qoder has no setting for it, and the queue waited until morning. It does not
any more. Measured on an entitled PolyU session: from inside the open article page a
same-origin `fetch()` of `action/downloadSupplement?doi=...&file=...` answers
`200 application/pdf` - 3 410 965 B starting `%PDF-1.5`, and a 12 268 560 B SI in one
call - while the *article HTML* fetch answers `403`. The file endpoints are served,
the documents are not, so the transfer works where the page does not.

The bytes leave through the browser tool's `filePath` argument, which writes the
script's return value to disk instead of into the conversation, and
`工作_si_main/session_transfer.py` owns the local half:

```bash
python 工作_si_main/session_transfer.py --plan --publisher Wiley          # what is still owed a click
python 工作_si_main/session_transfer.py --land --doi <DOI> --kind SI     --b64 ~/Downloads/w_<DOI>.b64 [--part n] --apply                       # decode, verify, hand to browser_intake
```

Three rules came out of the first batch:

- **one file per call.** Bundling every SI of an article into one JSON return timed out
  at the 15 s cap; fetching the largest SI alone in the same call did not. The list of
  links is a separate, instant call, and each link is transferred in its own call.
- **the refusals stay `browser_intake.py`'s.** `--land` checks the magic byte and the
  10 KB floor, refuses a part the corpus already holds, stages in the downloads folder,
  and lets `browser_intake.py` name the file and write the ledger. Nothing here names a
  corpus file itself.
- **no link is a finding, not a failure.** A page that is `readyState=complete` and
  prints no `downloadSupplement` link and no "Supporting Information" section gets
  `browser_intake.py --absent --evidence "what the page showed" --apply`, so
  `reconcile_si.py` marks the queue `si_absent` instead of asking for it again tomorrow
  (measured: `10.1002/marc.202000402`).

What the tool guarantees, each learned from a mistake:

- **A file is claimed only if it has settled.** Chrome writes the final name
  before the transfer ends, so "it has a `.pdf` name" proves nothing: on
  2026-10-29 a ChemRxiv SI was claimed at 14.9 MB of a 15.4 MB download and the
  install opened as 116 pages with an unreadable page tree. `still_writing()`
  (size unchanged for 2 s), `looks_truncated()` (`%%EOF` in the last 4 KB) and a
  post-copy size re-check all refuse it; `--retract` takes back a claim that got
  through anyway, and deletes the file only when its sha256 still matches.
- **The ledger is one file** (`数据文件/_browser_intake_<date>.json`) holding
  `claims`, `checked` (publisher pages that have no SI at all) and `retracted`.
  Every write merges into it; a run that rewrote only `claims` silently wiped
  two "no SI exists" verdicts on 2026-10-29.
- **"The publisher has no SI" is a verdict, not a shrug.** `--absent` needs one
  `--evidence` string per `--doi` (paired by position, so one paper's reason
  cannot be filed under another's DOI). `reconcile_si.py` reads those verdicts
  into the queue as `si_absent`, so the next run stops asking. Disk wins: if an
  SI later lands, `has_si2` is true and `si_absent` is false.
- **Whether we already hold the document is asked of the index**, not the folder.
  `--reconcile` tags every unclaimed download **DUP** (same bytes somewhere in
  the corpus), **HELD** (the corpus holds that DOI+kind under different bytes —
  normal for ACS, whose copies carry a "Downloaded via … by guest on <date>"
  watermark and are ~4 KB larger), **NEW** (canonical name, nothing held) or
  **UNNAMED** (publisher stem, claimable only inside the age window). Before
  this split, 12 ACS DOIs were reported "NEW" purely because the watermark
  changed their size.
- **A duplicate is retired, not installed.** The two Science SIs downloaded on
  2026-10-29 were byte-identical to `__main.pdf` files already in `papers/`;
  those `__main`s open "Supporting Online Material for <title>" and are SIs
  mislabelled by the folder rule. The right repair is `relabel_si.py`, not a
  second copy under `__SI`.

Browser recipe that works (2026-10-29, and it needs no scripts):

- ACS/RSC: find `a.supplementary-material-link[href*=/pdf/]` (ACS) or
  `a[href*=article-supplement]` (RSC) and `.click()`. Direct asset URLs under
  `pubs.acs.org/doi/suppl/...` answer 403 even in-browser; the platform's own
  link serves the file.
- Science: the `Download, PDF` link under Supplementary Material works without
  a subscription, even when the article says "NO ACCESS".
- Wiley: `action/downloadSupplement?doi=…&file=<journal><id>-sup-0001-misc_information.pdf`
  redirects to the abstract page unless the session is entitled. Chemistry
  Europe served its SI with no session; the other five Wiley DOIs of the batch
  did not, and they were left for the user's PolyU login
  (`onlinelibrary.wiley.com/action/ssostart` → institution picker → PolyU IdP).
  **Stop at the IdP form**: the credentials are the user's to type.
- When a `downloadSupplement` URL renders inline in Chrome's PDF viewer instead
  of downloading, the bytes are still reachable from any page of the same
  origin: `fetch(url)` → `blob()` → `<a download>` (3.0 MB SI obtained that way).
- Cloudflare interstitials on pubs.rsc.org / chemrxiv.org / pubs.acs.org clear
  by themselves after 10–15 s. Never interact with the challenge. Measured
  2026-10-30, and the 10–15 s is optimistic: an RSC *abstract* page took several
  minutes and did clear, while `/en/content/articlepdf/2020/gc/d0gc02670k` was
  still on `请稍候…` after 60 s. A route that never clears is a route for the
  user's own window, not a retry loop.

### Driving the connected browser: what actually works (measured 2026-10-30)

- **A hidden tab swallows clicks.** When the in-app browser surface is not
  visible (`visibilityState=hidden`, `take_screenshot` →
  `NATIVE_BROWSER_VIEWPORT_UNAVAILABLE`), `click` returns "Successfully clicked"
  and the page does not move. `fill` and `evaluate_script` still work, so submit
  with `document.querySelector('form').submit()` and read the page through
  `document.body.innerText` instead of a screenshot.
- **Silence from an IdP is not success.** Two PolyU POSTs with a confirmed
  non-empty NetID and password came back to the *same* `execution=…` login page,
  no error text, fields blank — and re-opening the EZproxy link produced a *new*
  `execution`, which is how to tell no session was minted. Stop after two: a
  third risks locking the account. Report it and let the user type it or pass an
  MFA step; never vary a guessed password.
- **`manual_download_sheet.py` is the queue to work from**, not the four source
  files: one line per (DOI, what is missing), with the canonical name the saved
  file must take, so nothing needs renaming after the fact.

## What is missing, and who has to get it: `gap_survey.py`

The queue this skill runs from is a measurement, not a list someone kept. Ask the
index, per DOI, rather than trusting a previous round's file:

```bash
python 工作_si_main/gap_survey.py --out 数据文件/_gap_survey_<date>.txt
python 工作_si_main/gap_survey.py --queue          # + 数据文件/_fetch_queue_<date>.json
SI_QUEUE=数据文件/_fetch_queue_<date>.json python 工作_si_main/fetch_elsevier.py
```

Five mutually exclusive gaps, so a DOI is counted once: `no_document` (never
downloaded), `no_main` (SI only — no article body to score against), `no_si` (body
only — the recipe usually lives in the SI), `no_text` (on disk, never parsed, so no
scorer can read it) and `covered`. Each carries the number of DB rows stranded behind
it, which is the only honest way to prioritise: 57 DOIs missing entirely strand 173
rows, while 151 DOIs missing just the body strand 390.

The queue it writes splits by **who can fetch**, not by publisher convenience:
`open` for a channel a tool may run headless, `browser` for anything entitled or
challenged. On 2026-10-30 that was 50 open (Elsevier 29, Nature/Springer 12, MDPI 7,
Springer 2) against 247 browser (Wiley 147, RSC 40, ACS 39, ChemRxiv 5, AAAS 3,
bioRxiv 2, …). A DOI a browser visit already recorded as "no SI exists" is not
re-asked for — that is `browser_intake.py --absent`, and skipping it is the difference
between a queue and a loop.

Two things the survey can get wrong, and both are worth checking before a fetch:

- **A gap can be a shelving error, and then it is not a gap.** Before fetching
  anything, check whether the document is already on this machine in a folder the
  index does not read: `数据文件/_gap_survey_<date>.txt` counts only what `textindex`
  resolves, so a batch archive sitting in `归档_分工B_1022/pdf` reads as `no_main` for
  every DOI it holds. On 2026-10-30 that shelf turned out to be the **only** copy of
  ~111 DOIs, which is why "clean up the archive folders" has to run as
  identity → rename → register → parse → `repo_land.py --apply --documents` →
  `corpus_cleanup.py --apply` → **un-register the shelf** →
  `workdir_sweep.py --keep <shelf> --apply`, and never as a delete. After that round
  the gap barely moved (57→54 `no_document`, 151→147 `no_main`, covered 326→331):
  only ~12 of the 623 DOIs the database cites were affected, so what remains is
  genuinely unfetched. Re-run `gap_survey.py` after any corpus move — the queue is a
  measurement of the index, and an index that changed mid-round changes the answer.
- **A file's name is not its identity.** `normalize_names.py --dirs <shelf> --as main`
  will happily canonise `10.1016_s1872.pdf` — a truncated DOI belonging to another
  article — into a legal-looking name for a DOI that resolves nowhere.
  `intake_identity.py --dir <folder>` reads what the document itself prints and says
  `self-agrees` / `name-wrong` / `unproven` / `not-a-doi` / `unreadable`;
  `--quarantine` moves everything that does not agree into a sibling `unresolved/`
  before the folder is registered, because `textindex` takes the folder's kind claim
  at face value and would index 13 unconfirmed files under false DOIs. The renamer now
  imports the same check instead of restating it.

## Retiring the pile: `downloads_triage.py` and `scratch_sweep.py`

`browser_intake.py --reconcile` answers "what would installing this add?" for the
files it can see. Two kinds it cannot: a CIF, because its magic table is
`%PDF`/`PK`/OLE and a crystal file starts with `data_`, and anything the browser
saved with no extension, which is how an article page arrives when the entitlement
fails. Left alone, `~/Downloads` stops being a queue and becomes a pile nobody can
answer for — and the same happens at the corpus root, where two months of audit
rounds left 273 loose files (`_tmp_audit120.txt`, `audit_jobs.json`, `_tmp_state.py`)
plus two zero-byte files called `cd` and `grep` from a mistyped redirect.

```bash
python 工作_si_main/downloads_triage.py               # every download, classified
python 工作_si_main/downloads_triage.py --install     # run the printed install commands
python 工作_si_main/downloads_triage.py --apply       # retire + 数据文件/_downloads_triage_<date>.json
python 工作_si_main/downloads_triage.py --recover 数据文件/_downloads_triage_<date>_plan.json
python 工作_si_main/scratch_sweep.py --apply          # root debris out, index proven unmoved
python 工作_si_main/scratch_sweep.py --undo --manifest <manifest>
```

The rules that matter, each paid for:

- **"Already stored" means stored in git.** An identical copy in a working folder
  proves the bytes exist on this machine and nothing about a clone, so that case is
  `dup_local_only` and stays until `repo_land.py` has committed it.
- **A counterpart has to agree in shape, and in page count.** `am0c04957_si_001.pdf`
  is a CIF wearing a PDF name; its DOI does hold a tracked SI, and a shape-blind
  comparison called that 2.28 MB article package the crystal file's counterpart and
  scheduled both structures for deletion. Same DOI, same kind, same shape, same page
  count — a different page count is a different document, not the ACS watermark.
- **Neither sweep invents a name.** `downloads_triage.py` installs nothing; it
  prints the `browser_intake.py` / `cif_fetch.py --from-file` command, because those
  are the registered producers. Its own one name — a CheckCIF report filed under
  `non_paper_extras/` — goes through `cofnames.build` + `assert_canonical`; it
  started life as a `'%s_checkcif_report__SI.pdf'` format string, which is exactly
  the hand-spelt shape `naming_regression.py` section H exists to catch.
- **Evidence is archived, never deleted.** `verification_traces_*` holds the
  per-COF transcripts `agents/verify_pipeline.md` tells a person to read by hand, so
  it goes to `报告与日志/`. Only zero-byte files, abandoned transfers and bare shell
  words are removed. A name a DB row cites is kept where it is, and "cited" is a
  whole-word match that never fires for a name of three characters or fewer —
  substring matching once claimed `t.txt` was cited by `layout.txt` and `cd` by prose.
- **The manifest is flushed after every change, not written at the end.** The first
  `--apply` died on a `KeyError: 'sha256'` with 71 files already gone and no record
  of which. The bytes could not be brought back, but the account could: the dry run
  always writes `_plan.json`, and plan-plus-folder reconstructs removal from
  survival, which is what `--recover` now does as a mode of the tool.
- **The root sweep proves its work by measurement.** `textindex.summary()` before and
  after must be identical (that run: 824 DOIs / 701 main / 507 SI / 3322 paths,
  unchanged), so a sweep that archived a corpus file cannot report the root clean.
  The census is not a constant — later the same day the index went to **3110 paths**
  because `build()` started deduping by realpath, and then to fewer documents again
  when the flyer retirement removed 40 files. Compare the run against itself.
  Every candidate's realpath is resolved first and refused if it leaves the project
  or enters `_repo/` — `论文文件/papers` is a reparse point into the repository and
  `os.path.islink` does not say so on Windows.
- **A document that is not the paper is retired by name, with a manifest.**
  `wechat-wiley-chem.pdf` (189,436 B, a WileyChem WeChat QR-code promotional page)
  had been committed as `__main.pdf` for **13** Wiley DOIs, with 36 DB rows resting on
  it. Nothing written depended on it — every one of those rows had
  `paper_evidence: None` — but "do we have this DOI's article?" was being answered
  *yes* by a QR code. Removing a repo document is the user's decision, and once given
  it goes through `retire_caches.py --name <basename> --apply --reason "<why>"`, never
  `rm`: `naming_regression.py` section B classifies an absent name as moved, retired
  or **missing**, and only a manifest makes it "retired". The 13 DOIs then go back
  into the fetch queue as `need_body=True`, so `gap_survey.py` reports them `no_main`
  instead of `covered`. Check the same bytes are not hiding under other DOIs first —
  `repo_lint.py` hashes every document for exactly that ("same bytes under >1 DOI").

2026-10-30 result: downloads **72 retired / 217.9 MB**, 17 left alone (another
project's 1.23 GB archives, 7 installers, the user's own manuscript and cover
letter, an invoice, `desktop.ini`); root **275 archived / 4 deleted**, leaving only
the project's own folders. `verify_evidence.py` read the same afterwards as before —
**781 rows / 350 verbatim / 7 partial**, `text_file` **195/195** — because moving
debris changes where files are, not what the evidence says.

## Crystallographic data: the CIF half of an SI package

A crystal structure is part of the supporting information, so it is named like
one — `<doi>__SI-<n>.cif`, with `n` continuing the package's numbering (a paper
whose SI is `__SI.pdf` starts its CIFs at 2). `cofnames.parse_name` reads the
name and `textindex` lists the file beside the SI it belongs to, so "does this
paper ship a structure?" is answerable without opening a PDF.

```bash
python 工作_si_main/cif_fetch.py                     # inventory: held / deposition numbers / missing
python 工作_si_main/cif_fetch.py --queue             # -> 数据文件/_cif_queue_<date>.json
python 工作_si_main/cif_fetch.py --from-zip <zip> --doi <doi> [--apply]
python 工作_si_main/cif_fetch.py --from-file <file> --doi <doi> [--apply]   # repeatable
```

Four ways a CIF arrives, in the order the tool tries them:

1. **The SI archive we already hold** — RSC and Nature ship CIFs inside the SI
   zip; `--from-zip` expands them and lands each member under its own canonical
   name, sha-checked, nothing downloaded. Parts are taken from every part already
   visible for that DOI, whatever its suffix, so a `__SI-1.zip` package is never
   overwritten by a `__SI-1.cif`.
1b. **A single file the browser already downloaded** — `--from-file`. ACS puts
   each structure in its own download beside the SI PDF and names it
   `am0c04957_si_001.pdf`, so the extension is the publisher's and not the truth:
   the bytes decide (a CIF opens `data_<block>`, a SHELX/FCF opens `#`), the copy
   lands under `.cif` whatever it was called, and a real PDF reaching this mode is
   refused rather than renamed. Two structures of `10.1021/acsami.0c04957` came in
   this way on 2026-10-30 as `__SI-1.cif` / `__SI-2.cif`.
2. **The publisher's SI file list** — ACS publishes the structure as its own
   `*_si_002.cif` next to the SI PDF; that page is Cloudflare-protected, so it is
   a browser job (`browser_intake.py` already accepts `.cif`/`.fcf` magic).
3. **CCDC Access Structures** by deposition number — `CCDC 1818058` in the
   paper's text is the lead (`cif_fetch.py --queue` prints the search URL per
   number). The service answers with a **CAPTCHA**, and that is the user's to
   type: this pipeline never transcribes one, and never retries it (the page
   shows how many attempts are left). Once the user has passed it in their own
   browser the session is validated and the "Download structures" archive can be
   fetched from the same session, then unpacked with `--from-zip`.

A DOI enters the queue only when its text prints a deposition number or it
already holds a CIF. No number and no shipped file means the paper has no CIF to
fetch — that is a fact about the paper, not a failed run.

## Output contract

Each run merges into the manifest:

```json
{"10.1016/j.aca.2024.342502": {"source": "elsevier",
  "files": [{"file": "10.1016_j.aca.2024.342502__SI.docx", "bytes": 17099274}]}}
```

Rows with `"source": null` and `"error": "no open copy"` mean the open channels
were exhausted; for 10.1021 / 10.1002 / 10.1039 / 10.1126 / 10.26434 they are
also appended to the `--blocked-out` browser queue with ready-to-paste URLs.

## After the files land

A downloaded SI is only useful once it is read against the rows it should
settle. Put the batch in a folder, then:

```bash
SI_DIR=工作_si_main/si_20261027b/SI_downloads python 工作_si_main/si_probe.py
python 工作_si_main/build_si_jobs.py
AUDIT_JOBS=数据文件/_audit_si_apply.json AUDIT_ROUND=si_audit_20261028 \
  python 工作_si_main/apply_body_audit.py --apply
python 工作_si_main/reconcile_si.py          # refresh has_si2 / rebuild browser queue
```

`si_probe.py` parses PDF, .docx and Wiley's renamed-docx `.zip`; caches the text
under `工作_si_main/text_si/`; scores with the `cof-body-audit` matcher and only
touches rows the body pass left open. See the `cof-body-audit` skill for the gate.

The chain a batch actually walks (run-book 4b in `REPRODUCING.md`) is longer than
"landed": `normalize_names.py --dirs 工作_si_main/pdf --as SI --apply` (intake
rename — a **no-op that still has to run and leave a manifest**; on 2026-10-30 two
such manifests read `renamed: 0`, because the fetcher wrote canonical names itself,
and that is the writer contract doing its job) → `fix_doc_ext.py` → 
`extract_new.py --write` (pass `si/<doi>` subfolders explicitly: its directory walk
is not recursive) → `index_ls.py --doi <doi>` (`documents without a cache of the
same part` must be 0) → `gap_survey.py --show 40 --queue` → `si_probe.py` /
`noquote_evidence.py` → `noquote_jobs.py --cut-check` → the two gates.

Measured on that 2026-10-30 batch of 50 open-channel DOIs: Elsevier answered 16 DOIs
and returned `no mmc found` for 12 (a fact about those papers), Springer/Nature 8 of
14, MDPI 0 of 7. 25 DOIs of SI landed; the gap moved `no_document` 54 → 35 and
`covered` 331 → 337, while `no_main` went 147 → **166** — new SI for a body we do not
have is counted as a *different* gap, which is the ledger getting more accurate, not
worse. The browser half stayed at exactly 242 because none of it was logged in.

## Provenance

`scripts/` is the consolidated rewrite of the one-off fetchers kept in
`工作_si_main/`: `fetch_elsevier.py`, `fetch_epmc_si.py`,
`fetch_springer_nature.py` and the MDPI routine. Those files stay where they
are for auditability (and in `_repo/cof-smiles-cleaner/scripts/audit/`, which is
a byte-identical copy); they now emit canonical names via `cofnames.si_filename`,
so new work can use either this skill or the originals and get the same file
name.
