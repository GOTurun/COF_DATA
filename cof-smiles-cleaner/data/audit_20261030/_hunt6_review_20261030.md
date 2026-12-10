# 无 DOI 行 - 本地语料反向扫描候选（2026-10-30）

判据：a DOI counts as a lead only where the name is the product of the sentence (procedure heading, making-verb before the name, or the name as the subject of "was obtained/synthesized") AND the sentence is not inside the reference list, not a journal-year-volume citation, not publisher download boilerplate and not a "according to the previously reported procedure" defer; caches whose stem is not a DOI are counted separately - they cannot hand a row a DOI

- 扫描文档 1383 份，无 DOI 行 1565 条
- 句子级否决丢掉的行数：{'cited-in-reference': 308, 'citation-tail': 291, 'publisher-boilerplate': 279, 'defer': 114}
- 名字以产物身份出现（heading/product-clause）：201 行
- 产物身份 + 本行条件值印证：44 行
- 本脚本排队（通过门1全部检查）：14 行 / 6 个 DOI
- 本脚本拦下（门1会拒、或门2认不出身份）：30 行
- 有两个 DOI 同时印证、需要人来选：0 行

门2那一列是 DOI 身份判定：`doi-printed` 表示文档自己印了这个 DOI，`crossref-title` 表示只靠 Crossref 标题对上（行内无 `paper_title`，标题信号用不上），`no_identity_mark` 表示文档里既没有 DOI 串、题头也对不上——这种行不排队，交人工。

| 行号 | COF 名 | 候选 DOI | 来源 | 角色 | 印证的本行值 | 门2 | 逐字引文 |
|---|---|---|---|---|---|---|---|
| 105 | DaTp | 10.1016/j.aca.2022.340040 | body | heading | ligand | verified | Synthesis of the DaTp The DaTp was easily and quickly prepared based on the grinding and hydrothermal integrated method [30] by using Da and Tp as raw ma­ terials. |
| 140 | COF-616-NS4' | 10.1002/anie.201912579 | body | product-clause | ligand | verified | Specifically, post-synthetic amidation using N,N-bis(2-((2-(ethylthio)ethyl)thio)ethyl)amine (NS4'), cyclam (CY), and 1-(1H-imidazol-2-yl)-Nmethylmethanamine (IMD), post- |
| 142 | COF-616-IMD | 10.1002/anie.201912579 | body | heading | ligand | verified | Synthesis of COF-616-NS4', COF-616-CY, COF-616-IMD, COF-616-MTE, and COF-616-DTT by post-synthetic modification of carboxyl-functionalized COF-616, along with illustratio |
| 143 | COF-616-MTE | 10.1002/anie.201912579 | body | heading | ligand | verified | Synthesis of COF-616-NS4', COF-616-CY, COF-616-IMD, COF-616-MTE, and COF-616-DTT by post-synthetic modification of carboxyl-functionalized COF-616, along with illustratio |
| 144 | COF-616-DTT | 10.1002/anie.201912579 | body | heading | ligand | verified | Synthesis of COF-616-NS4', COF-616-CY, COF-616-IMD, COF-616-MTE, and COF-616-DTT by post-synthetic modification of carboxyl-functionalized COF-616, along with illustratio |
| 638 | DaTp | 10.1016/j.aca.2022.340040 | body | heading | ligand | verified | Synthesis of the DaTp The DaTp was easily and quickly prepared based on the grinding and hydrothermal integrated method [30] by using Da and Tp as raw ma­ terials. |
| 1224 | TAPB-OMeTA-A | 10.1021/jacs.1c12708 | body | product-clause | ligand | verified | These samples were then characterized by N2 sorption (Figure S10), giving TAPB-OMeTA-A, -M, and -H SBET values of 98.5, 672.6, and 2535.2 cm2/g, respectively. |
| 1466 | TTT-DTDA COF | 10.1002/anie.202410300 | si | heading | ligand | verified/crossref-only | Synthesis of TTT-DHTD and TTT-DTDA COF ................................................................... |
| 1820 | COF-TMPT | 10.1016/j.cej.2023.144211 | body | product-clause | ligand | verified | After­ wards the obtained neutral COF-TMPT was ionized by using iodo­ methane through the PIM reaction, resulting iCOF-TMPT |
| 2151 | TTT-DTDA COF | 10.1002/anie.202410300 | si | heading | ligand | verified/crossref-only | Synthesis of TTT-DHTD and TTT-DTDA COF ................................................................... |
| 2663 | TAM-BFBIm-iCOF | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | (b) Nyquist plots were obtained at different temperatures for the TAM-BFBIm-iCOF membrane. |
| 2664 | TAM-BFBZ-COF | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | This sacrificial template-assisted interfacial polymerization strategy is also applicable to the other two COF materials, as shown in Figure S33; the obtained TAM-BFBZ-CO |
| 2665 | TAM-TPDA-COF | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | This sacrificial template-assisted interfacial polymerization strategy is also applicable to the other two COF materials, as shown in Figure S33; the obtained TAM-BFBZ-CO |
| 2666 | TAM-BFBIm-iCOF Membrane | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | (b) Nyquist plots were obtained at different temperatures for the TAM-BFBIm-iCOF membrane. |

## 拦下的（门1会拒或门2认不出，所以没排队）

| 行号 | COF 名 | 候选 DOI | 为什么 |
|---|---|---|---|
| 49 | COF-QA-6 membrane | 10.1002/adma.202001284 | COF name absent from quote |
| 65 | TF50-COF | 10.1002/anie.202202328 | COF name absent from quote |
| 67 | TTF-pT-COF | 10.1002/anie.202218868 | gate 2: no_identity_mark |
| 256 | TAPT-DATA-DMTA-50 | 10.1002/anie.202108522 | quote too short (40) |
| 284 | Cu3-BT-COF | 10.1002/anie.202303606 | gate 2: no_identity_mark |
| 285 | Cu3-pT-COF | 10.1002/anie.202303606 | gate 2: no_identity_mark |
| 388 | TPB-DBBA-COF | 10.1002/chem.202000722 | quote too short (70) |
| 392 | P-COF-1 | 10.1039/c9nj04017j | COF name absent from quote |
| 416 | Tb-DBD | 10.1016/j.apsusc.2026.167193 | quote too short (74) |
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
| 1523 | TFPPy-ETTA COF | 10.1039/c8sc04518f | COF name absent from quote |
| 1556 | TFB-BD(Me)2 | 10.1039/d1cc04650k | COF name absent from quote |
| 1656 | P-CON | 10.1039/d1sc05504f | COF name absent from quote |
| 1664 | Tb-Sa | 10.1039/d1ta06732j | quote too short (69) |
| 1804 | JUC-627 | 10.1016/j.cej.2023.147403 | COF name absent from quote |
| 2045 | TpPa powder | 10.1002/anie.202502513 | gate 2: no_identity_mark |
| 2153 | TFB-TAPB COF | 10.1002/anie.202406855 | COF name absent from quote |
| 2212 | COF-DAAQ-Tp | 10.1039/d4cc03216k | COF name absent from quote |
| 2213 | Hollow COF-DAAQ-Tp | 10.1039/d4cc03216k | COF name absent from quote |
| 2446 | COF-304 | 10.21203/rs.3.rs-3402628_v1 | quote ends in an unbalanced bracket once the stranded figure leader is removed |
