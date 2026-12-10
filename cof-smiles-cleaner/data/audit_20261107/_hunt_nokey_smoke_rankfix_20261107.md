# Recipe-hunt leads from `_cond_hunt_nokey_smoke_20261107.json`

Rule: a document must print >= 80% of >= 4 recipe values. Distinct DOI hits above the line are kept in hunt order (up to 5 per row after main/SI deduplication, including ties within that cap); the fine pass (`noquote_evidence.py`) decides, not this list.

- rows in the hunt report: 25
- rows with a lead: **11** | distinct row/DOI pairs emitted: **29**
- duplicate document-half hits omitted (qualifying returned hits, before cap): 1
- distinct documents named: 26
- rank files: `数据文件/_hunt_nokey_smoke_rankfix_20261107_r1.json`, `数据文件/_hunt_nokey_smoke_rankfix_20261107_r2.json`, `数据文件/_hunt_nokey_smoke_rankfix_20261107_r3.json`, `数据文件/_hunt_nokey_smoke_rankfix_20261107_r4.json`, `数据文件/_hunt_nokey_smoke_rankfix_20261107_r5.json`
- ties: distinct DOIs printing the same count within the hunt's returned top-list only, not full-corpus or unlimited ties

| idx | material | document | half | prints | returned-top-list ties |
|---|---|---|---|---|---|
| 68 | TPE-BT-COF | `10.1002_anie.202218868` | SI | 9/9 | 1 |
| 68 | TPE-BT-COF | `10.1002_anie.202216719` | SI | 8/9 | 1 |
| 317 | FS-OH-COF | `10.1002_anie.202403926` | SI | 12/12 | 1 |
| 317 | FS-OH-COF | `10.1002_anie.202305355` | SI | 11/12 | 1 |
| 317 | FS-OH-COF | `10.1021_jacs.1c02932` | SI | 10/12 | 1 |
| 418 | JUC-556-[HZ]0.50 (E) | `10.1002_anie.202411546` | SI | 8/9 | 4 |
| 418 | JUC-556-[HZ]0.50 (E) | `10.1021_acscatal.4c00278` | SI | 8/9 | 4 |
| 418 | JUC-556-[HZ]0.50 (E) | `10.1021_jacs.7b07457` | SI | 8/9 | 4 |
| 418 | JUC-556-[HZ]0.50 (E) | `10.1126_science.aat7679` | SI | 8/9 | 4 |
| 588 | DTP-TF-COF | `10.1039_d0gc02670k` | SI | 8/10 | 1 |
| 895 | (S)-TTP-COF | `10.1021_jacs.0c07461` | SI | 11/12 | 1 |
| 956 | Am-COF-PTTA-TPA | `10.1002_anie.202304356` | SI | 4/4 | 1 |
| 1148 | Py-COFTHF | `10.1002_adma.202406256` | SI | 4/5 | 5 |
| 1148 | Py-COFTHF | `10.1002_advs.201902988` | SI | 4/5 | 5 |
| 1148 | Py-COFTHF | `10.1002_anie.202107915` | SI | 4/5 | 5 |
| 1148 | Py-COFTHF | `10.1002_anie.202216719` | SI | 4/5 | 5 |
| 1148 | Py-COFTHF | `10.1002_anie.202303606` | SI | 4/5 | 5 |
| 1627 | BABF-SP COF (Mesitylene, 75 mM) | `10.1002_smll.202003970` | main | 7/7 | 1 |
| 1627 | BABF-SP COF (Mesitylene, 75 mM) | `10.1002_adfm.202401895` | SI | 6/7 | 4 |
| 1627 | BABF-SP COF (Mesitylene, 75 mM) | `10.1021_acsami.1c09238` | main | 6/7 | 4 |
| 1627 | BABF-SP COF (Mesitylene, 75 mM) | `10.1021_jacs.7b07457` | main | 6/7 | 4 |
| 1627 | BABF-SP COF (Mesitylene, 75 mM) | `10.1039_d1ta06732j` | SI | 6/7 | 4 |
| 2166 | COF-BTT-TAPT thin film | `10.1002_anie.202409926` | SI | 9/9 | 1 |
| 2626 | TB-COF-Zn2+ membrane (modification) | `10.1002_anie.202419946` | SI | 4/4 | 1 |
| 2659 | COF@g-C3N4-0.05 | `10.1002_adma.202001284` | main | 4/4 | 5 |
| 2659 | COF@g-C3N4-0.05 | `10.1002_adma.202406256` | SI | 4/4 | 5 |
| 2659 | COF@g-C3N4-0.05 | `10.1002_ange.202015130` | SI | 4/4 | 5 |
| 2659 | COF@g-C3N4-0.05 | `10.1002_anie.201310500` | SI | 4/4 | 5 |
| 2659 | COF@g-C3N4-0.05 | `10.1002_anie.201905886` | SI | 4/4 | 5 |

Dropped, by what the best document printed:

- `row-stores-only-1-recipe-values`: 3 rows
- `row-stores-only-2-recipe-values`: 2 rows
- `best-prints-6-of-9-below-share`: 2 rows
- `best-prints-6-of-10-below-share`: 1 rows
- `best-prints-4-of-6-below-share`: 1 rows
- `best-prints-4-of-7-below-share`: 1 rows
- `best-prints-5-of-8-below-share`: 1 rows
- `best-prints-8-of-11-below-share`: 1 rows
- `row-stores-only-3-recipe-values`: 1 rows
- `best-prints-3-of-4-below-share`: 1 rows

`ties` counts distinct DOIs in that row's returned top-list printing
exactly that many values, not full-corpus or unlimited ties. A tie above 1
means the numbers do not identify one paper on their own. Nothing here is
a write: gate 1 still wants the row's name verbatim in a synthesis sentence,
gate 2 wants the DOI proved from inside the document, gate 3 wants the user.

## Fine-pass union

Fine pass: 29/29 selected pairs scored across 11 rows; statuses {"conflict": 1, "defer": 1, "fix": 1, "none": 24, "review": 2}; pairs with quote 5; rows with any auto []; database writes 0.
