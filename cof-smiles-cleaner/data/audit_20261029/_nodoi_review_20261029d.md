# 无 DOI 行 - 本地语料反向扫描候选（2026-10-29）

判据：a DOI counts as a lead only where the name is the product of the sentence (procedure heading, making-verb before the name, or the name as the subject of "was obtained/synthesized") AND the sentence is not inside the reference list, not a journal-year-volume citation, not publisher download boilerplate and not a "according to the previously reported procedure" defer; caches whose stem is not a DOI are counted separately - they cannot hand a row a DOI

- 扫描文档 1134 份，无 DOI 行 1594 条
- 句子级否决丢掉的行数：{'cited-in-reference': 109, 'citation-tail': 227, 'publisher-boilerplate': 233, 'defer': 84}
- 名字以产物身份出现（heading/product-clause）：153 行
- 产物身份 + 本行条件值印证：23 行
- 本脚本排队（通过门1全部检查）：3 行 / 2 个 DOI
- 本脚本拦下（门1会拒、或门2认不出身份）：20 行
- 有两个 DOI 同时印证、需要人来选：0 行

门2那一列是 DOI 身份判定：`doi-printed` 表示文档自己印了这个 DOI，`crossref-title` 表示只靠 Crossref 标题对上（行内无 `paper_title`，标题信号用不上），`no_identity_mark` 表示文档里既没有 DOI 串、题头也对不上——这种行不排队，交人工。

| 行号 | COF 名 | 候选 DOI | 来源 | 角色 | 印证的本行值 | 门2 | 逐字引文 |
|---|---|---|---|---|---|---|---|
| 1466 | TTT-DTDA COF | 10.1002/anie.202410300 | si | heading | ligand | verified/crossref-only | Synthesis of TTT-DHTD and TTT-DTDA COF ................................................................... |
| 2151 | TTT-DTDA COF | 10.1002/anie.202410300 | si | heading | ligand | verified/crossref-only | Synthesis of TTT-DHTD and TTT-DTDA COF ................................................................... |
| 2290 | amide-COF-709 | 10.1021/jacs.4c14971 | si | heading | solvent | verified/crossref-only | Synthesis of amide-COF-709 To a suspension of imine-COF-709 (30 mg, 0.099 mmol by imine linkage) in dioxane (3 mL) was added 2-methyl-2-butene (1054 µL, 9,91 mmol, 100 eq |

## 拦下的（门1会拒或门2认不出，所以没排队）

| 行号 | COF 名 | 候选 DOI | 为什么 |
|---|---|---|---|
| 67 | TTF-pT-COF | 10.1002/anie.202218868 | gate 2: no_identity_mark |
| 256 | TAPT-DATA-DMTA-50 | 10.1002/anie.202108522 | quote too short (40) |
| 284 | Cu3-BT-COF | 10.1002/anie.202303606 | gate 2: no_identity_mark |
| 285 | Cu3-pT-COF | 10.1002/anie.202303606 | gate 2: no_identity_mark |
| 388 | TPB-DBBA-COF | 10.1002/chem.202000722 | quote too short (70) |
| 604 | TFPB-HZ (SSA) | 10.1021/acs.chemmater.6b01954 | COF name absent from quote |
| 605 | TFB-HZ (SSA) | 10.1021/acs.chemmater.6b01954 | COF name absent from quote |
| 678 | DBD-BTT | 10.1021/acsami.1c04419 | quote too short (21) |
| 717 | Hydrazide-MTH-TFPB COF | 10.1021/acsapm.2c00543 | COF name absent from quote |
| 742 | NH2-Th-Bta COF | 10.1021/acsmacrolett.1c00607 | COF name absent from quote |
| 818 | NTU-COF-1 | 10.1021/ja510926w | COF name absent from quote |
| 1296 | 3D-ETTA-TFPB | 10.1038/s41467-018-07720-x | quote too short (26) |
| 1297 | 3D-ETTA-TFPA | 10.1038/s41467-018-07720-x | quote too short (26) |
| 1298 | 2D-TTFB-TAPB | 10.1038/s41467-018-07720-x | quote too short (26) |
| 1299 | 2D-TTFB-TAPA | 10.1038/s41467-018-07720-x | quote too short (26) |
| 1377 | AEM-COF-2 | 10.1039/c5sc00894h | COF name absent from quote |
| 1556 | TFB-BD(Me)2 | 10.1039/d1cc04650k | COF name absent from quote |
| 1664 | Tb-Sa | 10.1039/d1ta06732j | quote too short (69) |
| 2153 | TFB-TAPB COF | 10.1002/anie.202406855 | COF name absent from quote |
| 2446 | COF-304 | 10.21203/rs.3.rs-3402628_v1 | gate 2: no_identity_mark |
