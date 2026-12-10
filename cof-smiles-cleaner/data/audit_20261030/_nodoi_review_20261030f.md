# 无 DOI 行 - 本地语料反向扫描候选（2026-10-29）

判据：a DOI counts as a lead only where the name is the product of the sentence (procedure heading, making-verb before the name, or the name as the subject of "was obtained/synthesized") AND the sentence is not inside the reference list, not a journal-year-volume citation, not publisher download boilerplate and not a "according to the previously reported procedure" defer; caches whose stem is not a DOI are counted separately - they cannot hand a row a DOI

- 扫描文档 1272 份，无 DOI 行 1594 条
- 句子级否决丢掉的行数：{'cited-in-reference': 316, 'citation-tail': 293, 'publisher-boilerplate': 272, 'defer': 110}
- 名字以产物身份出现（heading/product-clause）：222 行
- 产物身份 + 本行条件值印证：68 行
- 本脚本排队（通过门1全部检查）：40 行 / 23 个 DOI
- 本脚本拦下（门1会拒、或门2认不出身份）：28 行
- 有两个 DOI 同时印证、需要人来选：0 行

门2那一列是 DOI 身份判定：`doi-printed` 表示文档自己印了这个 DOI，`crossref-title` 表示只靠 Crossref 标题对上（行内无 `paper_title`，标题信号用不上），`no_identity_mark` 表示文档里既没有 DOI 串、题头也对不上——这种行不排队，交人工。

| 行号 | COF 名 | 候选 DOI | 来源 | 角色 | 印证的本行值 | 门2 | 逐字引文 |
|---|---|---|---|---|---|---|---|
| 105 | DaTp | 10.1016/j.aca.2022.340040 | body | heading | ligand | verified | Synthesis of the DaTp The DaTp was easily and quickly prepared based on the grinding and hydrothermal integrated method [30] by using Da and Tp as raw ma­ terials. |
| 198 | NKCOF-6 | 10.1002/anie.202012504 | body | product-clause | solvent、temperature | verified | Results and Discussion On this basis of the above design (Figure 1), the solvothermal reaction of TAA and TP in the mixed solvent of 1,2dichlorobenzene, 1-butanol, and ac |
| 416 | Tb-DBD | 10.1016/j.apsusc.2026.167193 | body | product-clause | ligand | verified | Additionally, Tb-DBD was formed by the aggregation of nanosheet structures (Fig. |
| 452 | BTT-Ph-COF | 10.1007/s12274-024-6897-6 | body | heading | catalyst、solvent | verified | Synthesis of BTT-Ph-COF BTT (0.1 mmol, 33 mg) and Ph-NH2 (0.15 mmol, 39 mg) were weighted into a Pyrex tube and to the mixture was added o-DCB (2 mL), n-BuOH (2 mL) and 0 |
| 453 | BTT-PD-COF | 10.1007/s12274-024-6897-6 | body | heading | catalyst、solvent | verified | Synthesis of BTT-PD-COF BTT (0.1 mmol, 33 mg) and PD-NH2 (0.15 mmol, 39.2 mg) were weighted into a Pyrex tube and to the mixture was added o-DCB (2 mL), EtOH (2 mL) and 0 |
| 454 | BTT-MD-COF | 10.1007/s12274-024-6897-6 | body | heading | catalyst、solvent | verified | Synthesis of BTT-MD-COF BTT (0.1 mmol, 33 mg) and MD-NH2 (0.15 mmol, 39.3 mg) were weighted into a Pyrex tube and to the mixture was added o-DCB (2 mL), EtOH (2 mL) and 0 |
| 489 | TDB-COF | 10.1016/j.apcatb.2023.122862 | body | heading | ligand | verified | Preparation of COFs photocatalyst TDB-COF was designed based on a multicomponent strategy [17] and prepared by using different functional monomers, including 4,4', 4''-(1 |
| 583 | COF-FD1 | 10.1021/acs.chemmater.2c00922 | body | product-clause | ligand、temperature | verified | Accordingly, COF-FD1 was synthesized by the reaction of 4-aminobenzyl cyanide and TFB in a methanolic NaOH solution at room temperature for 2 days, followed by the additi |
| 584 | COF-FD1 | 10.1021/acs.chemmater.2c00922 | body | product-clause | catalyst、temperature | verified | Accordingly, COF-FD1 was synthesized by the reaction of 4-aminobenzyl cyanide and TFB in a methanolic NaOH solution at room temperature for 2 days, followed by the additi |
| 638 | DaTp | 10.1016/j.aca.2022.340040 | body | heading | ligand | verified | Synthesis of the DaTp The DaTp was easily and quickly prepared based on the grinding and hydrothermal integrated method [30] by using Da and Tp as raw ma­ terials. |
| 1224 | TAPB-OMeTA-A | 10.1021/jacs.1c12708 | body | product-clause | ligand | verified | These samples were then characterized by N2 sorption (Figure S10), giving TAPB-OMeTA-A, -M, and -H SBET values of 98.5, 672.6, and 2535.2 cm2/g, respectively. |
| 1455 | PCOF-1 | 10.1039/c9nj04017j | body | heading | catalyst、solvent | verified | Synthesis of PCOF-1 A Pyrex tube was charged with TFBM (13.0 mg, 0.02 mmol) and TAPP (13.5 mg, 0.02 mmol) in a solution of 1.7 mL o-dichlorobenzene, 0.3 mL mesitylene and |
| 1457 | PCOF-1-Fe | 10.1039/c9nj04017j | body | heading | solvent | verified | Synthesis of PCOF-1-Fe PCOF-1 (40 mg) and FeCl24H2O (100 mg) were dispersed in DMF (20 mL) under a nitrogen atmosphere and refluxed for six hours. |
| 1459 | PCOF-1-Co | 10.1039/c9nj04017j | body | heading | ligand | verified | Synthesis of PCOF-1-Co PCOF-1-Co was synthesized using PCOF-1 (40 mg) and excess Co(CH3COO)24H2O (100 mg) following the procedures used for the preparation of PCOF-1-Fe. |
| 1460 | PCOF-2-Co | 10.1039/c9nj04017j | body | heading | ligand | verified | Synthesis of PCOF-2-Co PCOF-2-Co was synthesized using PCOF-2 (40 mg) and excess Co(CH3COO)24H2O (100 mg) following the procedures used for the preparation of PCOF-1-Fe. |
| 1466 | TTT-DTDA COF | 10.1002/anie.202410300 | si | heading | ligand | verified/crossref-only | Synthesis of TTT-DHTD and TTT-DTDA COF ................................................................... |
| 1554 | Ni-Salphen-COF | 10.1039/d1cc04369b | body | product-clause | ligand | verified | Then a metal-containing COF Ni-Salphen-COF was synthesized under similar reaction conditions by the addition of Ni(OAc)2 (Fig. |
| 1561 | TPPy-PBT-COF | 10.1039/d1cc06184d | body | product-clause | catalyst、solvent | verified | 1a, TPPy-PBT-COF was synthesized as darkred solids by imine condensation between PBT and TPPy under solvothermal conditions (o-dichlorobenzene/ethanol/acetic acid (6 M) ( |
| 1653 | RICE-2 | 10.1039/d1sc05379e | body | product-clause | ligand、solvent、time | verified | As shown in Scheme 1, RICE-1 and RICE-2 were prepared using TTAP with ETTA and BDTA, respectively, in a mixture of mesitylene, BzOH, and 6 M HOAc (v/v/v ¼ 6.7 : 3.3 : 1)  |
| 1657 | T-CON | 10.1039/d1sc05504f | body | product-clause | ligand | verified | The CON prepared from the condensation of 1,3,5-benzenetricarbaldehyde (BTCA) and 1,3,5-tris(4-aminophenyl)-benzene (TAPB) was named P- CON, while that from BTCA and 2,4, |
| 1658 | Tp-P-CON | 10.1039/d1sc05504f | body | product-clause | ligand | verified | The CON prepared from the condensation of Tp and TAPB was named Tp-P-CON, while that from Tp and TAPT was termed Tp-T-CON. |
| 1659 | Tp-T-CON | 10.1039/d1sc05504f | body | product-clause | ligand | verified | The CON prepared from the condensation of Tp and TAPB was named Tp-P-CON, while that from Tp and TAPT was termed Tp-T-CON. |
| 1803 | JUC-626 | 10.1016/j.cej.2023.147403 | body | heading | catalyst、solvent | verified | Synthesis of JUC-626 [1,1'-Biphenyl]-4,4'-dicarboxylic acid, dihydrazide (20.27 mg) and 2,4,6-trihydroxy-1,3,5-ben-zenetricarboxaldehyde (10.51 mg) were loaded into a pyr |
| 1820 | COF-TMPT | 10.1016/j.cej.2023.144211 | body | product-clause | ligand | verified | After­ wards the obtained neutral COF-TMPT was ionized by using iodo­ methane through the PIM reaction, resulting iCOF-TMPT (Fig. |
| 2151 | TTT-DTDA COF | 10.1002/anie.202410300 | si | heading | ligand | verified/crossref-only | Synthesis of TTT-DHTD and TTT-DTDA COF ................................................................... |
| 2195 | NiN4Por-PDAN-COF | 10.31635/ccschem.024.202404867 | body | heading | ligand | verified | Synthesis of NiN4Por-PDAN-COF A pyrex tube was charged with Ni-N4Por-CHO (15.66 mg, 0.02 mmol), PDAN (9.37 mg, 0.06 mmol), o-DCB (2 mL), ACN (10 μL), and aqueous DBU (100 |
| 2246 | Cu(II)-TADH COF | 10.1016/j.cej.2024.152271 | body | heading | solvent | verified | Synthesis of Cu(II)-TADH COF 50.0 mg TADH COF was dispersed in 5 mL absolute methanol by ultrasound for 10 min, and then 5 mL 0.3 M Cu(OAc)2 solution was added. |
| 2290 | amide-COF-709 | 10.1021/jacs.4c14971 | si | heading | solvent | verified/crossref-only | Synthesis of amide-COF-709 To a suspension of imine-COF-709 (30 mg, 0.099 mmol by imine linkage) in dioxane (3 mL) was added 2-methyl-2-butene (1054 µL, 9,91 mmol, 100 eq |
| 2486 | CoPc-EA-COF | 10.1016/j.cej.2024.150812 | body | product-clause | solvent、time | verified | Characterizations of COFs The CoPc-EA-COF was synthesized by using CoPc and EA monomers as building blocks through the nucleophilic aromatic substitution reac­ tion, in a |
| 2487 | CoPc-BP-COF | 10.1016/j.cej.2024.150812 | body | heading | catalyst、solvent | verified | Synthesis of CoPc-BP-COF A mixture of DMF (0.5 mL), mesitylene (0.5 mL), CoPc (18.38 mg, 20 mmol), [1,1'-biphenyl]-3,3',4,4'-tetraol (BP) (8.72 mg, 40 mmol), and Et3N (0. |
| 2496 | JLNU-303 | 10.1016/j.cej.2024.149347 | body | heading | catalyst、solvent | verified | Synthesis of JLNU-303 TAPT (0.04 mmol, 14.18 mg) and TTF-4CHO (0.06 mmol, 11.78 mg) were weighted into a Pyrex tube (volume: ca 20 mL with a both length of 10 cm, neck le |
| 2497 | JLNU-304 | 10.1016/j.cej.2024.149347 | body | heading | catalyst、solvent | verified | Synthesis of JLNU-304 In a similar procedure of JLNU-303, TAPB (0.03 mmol, 10.63 mg) and TTF-4CHO (0.045 mmol, 10.00 mg) were weighted into a Pyrex tube (volume: ca 20 mL |
| 2590 | TCA-COF | 10.1002/adfm.202421514 | body | heading | solvent | verified | Synthesis of TCA-COF: TBC (18.65 mg, 0.03 mmol), BDA (13.52 mg, 0.045 mmol), dioxane (0.2 mL), and mesitylene (0.8 mL) were put into an autoclave (total volume was 50 mL) |
| 2591 | TBA-COF1 | 10.1002/adfm.202421514 | body | heading | solvent | verified | Synthesis of TBA-COF1: TTB (11.8 mg, 0.03 mmol), BDA (13.52 mg, 0.045 mmol), dioxane (0.2 mL), and mesitylene (0.8 mL) were put into a 10 mL ampoule tube and sonicated. |
| 2592 | TCA-COF1 | 10.1002/adfm.202421514 | body | heading | solvent | verified | Synthesis of TCA-COF1: TBC (24.86 mg, 0.04 mmol), BDA (18 mg, 0.06 mmol), dioxane (1 mL), and mesitylene (1 mL) were put into a 10 mL ampoule tube and sonicated. |
| 2663 | TAM-BFBIm-iCOF | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | (b) Nyquist plots were obtained at different temperatures for the TAM-BFBIm-iCOF membrane. |
| 2664 | TAM-BFBZ-COF | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | This sacrificial template-assisted interfacial polymerization strategy is also applicable to the other two COF materials, as shown in Figure S33; the obtained TAM-BFBZ-CO |
| 2665 | TAM-TPDA-COF | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | This sacrificial template-assisted interfacial polymerization strategy is also applicable to the other two COF materials, as shown in Figure S33; the obtained TAM-BFBZ-CO |
| 2666 | TAM-BFBIm-iCOF Membrane | 10.1021/jacs.4c16029 | body | product-clause | ligand | verified | (b) Nyquist plots were obtained at different temperatures for the TAM-BFBIm-iCOF membrane. |
| 2708 | Cu3L3-TAPT-COF | 10.1016/j.cej.2025.159603 | body | heading | ligand | verified | Synthesis of Cu3L3-TAPT-COF The synthesis of D-A-conjugated Cu3L3-TAPT-COF was based on a previous work with several modifications (Fig. |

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
| 1656 | P-CON | 10.1039/d1sc05504f | COF name absent from quote |
| 1664 | Tb-Sa | 10.1039/d1ta06732j | quote too short (69) |
| 1804 | JUC-627 | 10.1016/j.cej.2023.147403 | COF name absent from quote |
| 2045 | TpPa powder | 10.1002/anie.202502513 | gate 2: no_identity_mark |
| 2153 | TFB-TAPB COF | 10.1002/anie.202406855 | COF name absent from quote |
| 2212 | COF-DAAQ-Tp | 10.1039/d4cc03216k | COF name absent from quote |
| 2213 | Hollow COF-DAAQ-Tp | 10.1039/d4cc03216k | COF name absent from quote |
| 2446 | COF-304 | 10.21203/rs.3.rs-3402628_v1 | gate 2: no_identity_mark |
