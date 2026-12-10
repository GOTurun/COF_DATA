# Evidence traps found while auditing COF bodies

Every entry below produced a wrong `auto` or a wrong `fix` at least once.
Keep the guard when the matcher is edited.

## Attribution

- **Sibling COF steals the recipe.** `3D-CuPor-COF` was handed
  `3D-Por-COF`'s "120 °C for 7 days"; `PTH-S-COF` got `PTH-SO-COF`'s
  "120 °C, 6 days"; `Py-DBA-COF 2` got `Py-DBA-COF 1`'s "105 °C, 3 days".
  Guard: `binds_ok` — if another COF name sits between our name and the first
  condition, reject. Generic names (`the COF`, `crystalline COF`) are exempt.
- **Name boundaries.** `Py-COF` must not match inside `DPPT-Py-COF`, and
  `TMT-COF` must not match `BQ- TMT COF`. Use `(?<![A-Za-z0-9-])…s?(?![A-Za-z])`.
  The apply gate additionally rejects a row whose name is absent from the
  quote (row 314 TMT-COF was rejected twice for this).
- **Name appears only after the conditions.** The value-anchored pass must
  require a name match *before* `value_pos`, otherwise `binds_ok` passes
  vacuously on an empty slice.

## Time

- **Drying and Soxhlet times.** `stood for 3 days at room temperature … dried
  at 120 °C for 12 h` — the 12 h is drying, the 120 °C is drying. COF-LZU1
  rows 783/1174 carried 120 °C / 72 h because of this. Guard: `paired` —
  temperature and time must share a sentence.
- **`3D` is not 3 days.** A day unit needs whitespace before `d|days`.
- **Spelled-out durations.** "heated at 120 °C for three days" is 72 h;
  `TIME_W` converts one…twelve, twenty-four, forty-eight, seventy-two.
- **Cumulative staged heating.** CTF-BTT: 100 °C/24 h → 140 °C/12 h →
  170 °C/48 h. A stored 84 h is the sum; the final stage is 48 h. Not
  automatically fixable.
- **Soxhlet 12 h next to "three days"** was the whole reason JUC-675/677 sat
  in the `fix` bucket until `TIME_W` landed.

## Temperature

- **Letter o instead of degree sign.** `180 oC` and `120 oC` appear in several
  Angewandte/Small bodies; `TEMP_RE` accepts `o\s*C`.
- **Room temperature vs 25 °C.** Rows storing 25 °C match the paper's "room
  temperature" (`rt_hit`), and `paired` must accept that too.
- **Kelvin rows.** 393 K stored against a paper's 393 °C is a unit error, not
  a miss → `fix`, never `auto`.

## Windows that are not synthesis paragraphs

- **Abstracts.** 133 / 2568 / 136 were promoted on abstract text alone before
  `witnessed` was added.
- **Figure captions.** TpPa-1/Alumina was matched on "obtained after 8 h
  reaction at 170 oC" inside a caption; CN-COF-1 (2701) starts mid-caption.
  Guard: `CAPTION` rejects a window whose first 250 chars carry
  `Figure|Fig.|Scheme|Table S<n>` unless a synthesis header comes first.
- **Characterization and activation sentences.** `BAD` (soxhlet, degassed,
  soaked, activated at, …) rejects windows with no amounts.
- **Intermediates.** TBp-COF's window was the TBP-Br monomer synthesis.
- **The COF as a catalyst.** Cu(II)@COF-DM row 631 matched "stirring at 80 °C
  for 12 h" — a catalysis run using the COF, not its synthesis. Guard:
  `CATALYSIS` (isolated by column chromatography, catalyst was recovered,
  recyclability, …).
- **The SI's own catalysis section.** SI files put the substrate scope right
  after the synthesis, so the same false window recurs there: 3D-HNU5 row 1442
  took 25 °C / 12 h out of "Typical procedures for the cycloaddition of
  propargylic alcohols with CO2 … the catalyst were added … stirred at 25 oC
  for 12 h under CO2 atmosphere (balloon)". `CATALYSIS` now also rejects
  `typical procedures? for`, `under CO2 atmosphere`, `(balloon)` and
  `the catalyst were added`.
- **The parent COF's recipe.** im-PY-BPY-COF row 2413 matched the 120 °C /
  72 h solvothermal synthesis of its parent PY-BPY-COF; the im- material is
  made by a later cycloaddition. Whenever the paper says "the base/neutral/parent
  COF was synthesized …" followed by a second step, the first recipe belongs to
  the parent, not the derived material.
- **Genuine deferrals.** "synthesized according to the reference [1]",
  "following earlier literature", "modified method" → `defer`.

## Provenance of the text itself

Which document a quote came from is itself evidence, and two live traps turned
up on 2026-10-28 while making the naming scheme machine-checkable.

- **A `__main` file whose text is the SI.** 182 of 186 `papers/<doi>__main.pdf`
  copies under the 94 flagged DOIs open their first page with
  "SUPPORTING INFORMATION": the SI was downloaded as `<doi>.pdf` into `papers/`
  with no kind token, and the folder decided. 85 of those 94 DOIs have no article
  text in the corpus at all. The quote is still verbatim and an SI is a legal
  source, so `synthesis-verified` holds — what is wrong is the `pdf-body` label
  on the 74 rows sitting on them (74 `epmc`, 9 `pdf`, 4 `pdf-si`, 1 `manual`,
  1 `crossref`). `normalize_names.py` now reads the header before the folder, so
  intake cannot repeat it; `naming_regression.py` section I counts what is
  already there. Relabel is a user decision, not a sweep.
- **A cache name that does not say where it came from.** `Ghostscript
  sDEVICE=txtwrite` and `out_dir + doi + '_mu.txt'` both produced files whose
  kind had to be re-guessed at read time, which is how one DOI came to have two
  different documents under `<doi>_mu.txt`. Caches are now derived from the
  source document (`cofnames.cache_path` / `write_cache`) and rejected at write
  time by `assert_canonical()`; `paper_evidence.text_file` records the cache a
  quote was matched in, and `verify_evidence.py` opens that file first.
- **A DOI that is only a citation.** Found 2026-10-29 on
  `10.1038_s41467-020-15918-1__SI__layout.txt`: the string is in it once, at the
  end of reference S9 — `…proton super flow. Nat. Commun. 2020, 11,
  DOI:10.1038/s41467-020-15918-1.` — while the cover page names a different paper
  (and Crossref gives that title, and those eight authors, to
  `10.1021/jacs.0c05970`). Six rows had already inherited the wrong DOI from the
  file name, and their four synthesis quotes were verbatim in that cache at
  coverage 1.000, so gate 1 passed them with full confidence. A DOI inside a
  reference list says which papers *this* paper read. `verify_job_doi_identity.py`
  now discards occurrences at or after the document's own References heading, or
  behind a `<journal> <year>, <volume>, doi:` tail, and labels them
  `cited-in-reference`. Corollary: when a batch's whole identity evidence is one
  DOI occurrence, read where it sits before believing it.
- **A translated `paper_title` yields no title signal.** The same six rows store
  the JACS paper's title in Chinese, so the title rule has nothing to match and
  reports `title-unusable` — the absence of a match is not a mismatch. That is
  why gate 2 has the Crossref signal, and why it is reported separately in
  `verified_by_crossref` rather than folded into the in-file count.

## Unit and value parsing

- `str(value)` probes (`"120.0"`) never matched; compare parsed numbers.
- Ligatures, en dashes and `˚`/`º`/`ᵒ` must be normalised in the body **and**
  in the quote, or a verbatim check fails on a text that looks identical.
- Section blocks start with page headers ("Article … Nature Communications |
  (2025) 16:1924 5"). `focused_start` pulls the quote back to the sentence
  that names the COF and carries the condition.
