# 无 DOI 行 - 本地语料反向扫描候选（2026-10-29）

判据：a DOI counts as a lead only where the name is the product of the sentence (procedure heading, making-verb before the name, or the name as the subject of "was obtained/synthesized") AND the sentence is not inside the reference list, not a journal-year-volume citation, not publisher download boilerplate and not a "according to the previously reported procedure" defer; caches whose stem is not a DOI are counted separately - they cannot hand a row a DOI

- 扫描文档 1128 份，无 DOI 行 1672 条
- 句子级否决丢掉的行数：{'cited-in-reference': 198, 'citation-tail': 270, 'publisher-boilerplate': 284, 'defer': 102}
- 名字以产物身份出现（heading/product-clause）：231 行
- 产物身份 + 本行条件值印证：101 行
- 本脚本排队（通过门1全部检查）：78 行 / 62 个 DOI
- 本脚本拦下（门1会拒、或门2认不出身份）：23 行
- 有两个 DOI 同时印证、需要人来选：0 行

门2那一列是 DOI 身份判定：`doi-printed` 表示文档自己印了这个 DOI，`crossref-title` 表示只靠 Crossref 标题对上（行内无 `paper_title`，标题信号用不上），`no_identity_mark` 表示文档里既没有 DOI 串、题头也对不上——这种行不排队，交人工。

| 行号 | COF 名 | 候选 DOI | 来源 | 角色 | 印证的本行值 | 门2 | 逐字引文 |
|---|---|---|---|---|---|---|---|
| 34 | CTF-2 | 10.1002/adma.200903436 | body | heading | catalyst | verified | Synthesis of CTF-2: A quartz ampoule of the dimensions l ¼ 120 mm, o.d. ¼ 30 mm, i.d. ¼ 27 mm was charged with 2,6-naphthalenedicarbonitrile (0.66 g, 3.7 mmol) and zinc c |
| 35 | mp-CTF-2 | 10.1002/adma.200903436 | body | heading | catalyst | verified | Synthesis of mp-CTF-2: A quartz ampoule of the dimensions l ¼ 120 mm, o.d. ¼ 30 mm, i.d. ¼ 27 mm was charged with 2,6-naphthalenedicarbonitrile (0.50 g, 2.8 mmol) and zin |
| 85 | CuP-SQ COF | 10.1002/ange.201300256 | body | product-clause | solvent | verified | The CuP-SQ COF was synthesized under solvothermal conditions through the condensation of SA and TAP-CuP in o-dichlorobenzene/n-butanol (1:1 by vol.) at 858C for 7 days. |
| 135 | 4PE-2P | 10.1002/anie.201909554 | si | product-clause | temperature | verified/crossref-only | The powder was collected by hot filtration and dried in a vacuum chamber at 120 °C overnight to give 4PE-2P (29.5 mg) as orange powder in 94% yield. |
| 151 | sp2c-COF-4 | 10.1002/ange.202004728 | body | product-clause | catalyst、solvent | verified | The hexagonal sp2c-COF-4 was isolated quantitatively by decomposing TPB-DMTP-COF in n-hexylamine (Figure 1b). |
| 176 | BDA-TN-AO | 10.1002/ange.202007895 | body | product-clause | catalyst | verified | Subsequently, NDA-TN and BDA-TN were reacted with N(CH2CH3)3 and NH2OH·HCl at 858C to graft amidoxime groups and we obtained NDA-TN-AO and BDA-TN-AO, respectively. |
| 204 | PyTz-amp | 10.1002/anie.202014408 | si | heading | catalyst、solvent、temperature | verified/crossref-only | Synthesis of PyTz-amp To a mixture of TzDA (35.0 mg, 0.1 mmol) with PyTA (28.3 mg, 0.05 mmol) in a mixed solvent of o-DBC and n-BuOH (3 mL, 2:1, v/v) in a ampoule tube wa |
| 335 | TACOF-2 | 10.1002/anie.202408802 | si | heading | catalyst、solvent | verified/crossref-only | Synthesis of TACOF-2 Typically, 39.7 mg (0.10 mmol) of TFPT, 39.3 mg (0.10 mmol) of TCPB, 60 mg of Cesium carbonate and 1.0 mL N,N-Dimethylformamide were charged into a 5 |
| 336 | TACOF-3 | 10.1002/anie.202408802 | si | heading | catalyst | verified/crossref-only | Synthesis of TACOF-3 Typically, 62.6 mg (0.10 mmol) of TFBT, 23.4 mg (0.15 mmol) of PDAN, 60 mg of Cesium carbonate and the solution of odichlorobenzene/N,N-Dimethylforma |
| 337 | TACOF-4 | 10.1002/anie.202408802 | si | heading | catalyst、solvent | verified/crossref-only | Synthesis of TACOF-4 Typically, 62.6 mg (0.1 mmol) of TFBT, 39.3 mg (0.10 mmol) of PDAN, 60 mg of Cesium carbonate and 1.0 mL N,N-Dimethylformamide were charged into a 5  |
| 347 | COF-JLU20 | 10.1002/anie.202411546 | si | heading | solvent | verified | Synthesis of COF-JLU20 TFPT (11.80 mg, 0.03 mmol) and TAPB (10.54 mg, 0.03 mmol) were added to a 2 ml of Pyrex tube, followed by mesitylene (0.7 mL) and 1,4-dioxane (0.3  |
| 369 | TPT-DAHQ COF | 10.1002/asia.201900296 | body | product-clause | ligand、solvent | verified | The TPT-DAHQ COF was synthesized in a Pyrex tube through one-pot solvothermal condensation between TPT-3CHO (Figures S1-S4) and DAHQ- 2HCl in N,N-dimethylformamide (DMF), |
| 376 | SIOC-COF-3 | 10.1002/chem.201603043 | body | product-clause | time | verified | Polymers with the highest crystallinity were obtained by heating a 1:3 mixture of TPA-6CHO and 1,4-diaminobenzene (giving SIOC-COF-3) or benzidine (giving SIOC-COF-4) in  |
| 377 | SIOC-COF-4 | 10.1002/chem.201603043 | body | product-clause | time | verified | Polymers with the highest crystallinity were obtained by heating a 1:3 mixture of TPA-6CHO and 1,4-diaminobenzene (giving SIOC-COF-3) or benzidine (giving SIOC-COF-4) in  |
| 401 | COF-HNU6 | 10.1002/chem.202100671 | body | heading | ligand | verified | Synthesis of COF-HNU6 and COF-HNU7: 1,3,5-Triformylbenzene (16.2 mg, 0.1 mmol) and (E)-2-(phenyldiazenyl)-terephthalohydrazide (44.7 mg, 0.15 mmol) were charged in a Pyre |
| 414 | Bd-DBD | 10.1002/smll.202006882 | si | heading | catalyst、ligand | verified | 10 Synthesis of Bd-DBD COF 2,5-Diamino-1,4-benzenediol dihydrochloride (DBD, 42.6 mg, 0.20 mmol), 2,4,6-triformylresorcinol (Bd, 26.0 mg, 0.134 mmol), and benzimidazole ( |
| 485 | COF-SDU2 | 10.1016/j.micromeso.2019.04.021 | body | heading | catalyst、ligand、solvent | verified | Preparation of COF-SDU2 A pyrex tube (o.d. × i. d. = 10 × 8 mm2 and length 200 mm) was charged with tri-(4-formacylphenoxy)-1,3,5-triazine (TRIF) (88.2 mg, 0.2 mmol), hyd |
| 486 | COF-SDU3 | 10.1016/j.micromeso.2019.04.021 | body | heading | catalyst、ligand、solvent | verified | Preparation of COF-SDU3 A pyrex tube (o.d. × i. d. = 10 × 8 mm2 and length 200 mm) was charged with tri-(4-formacylphenoxy)-1,3,5-triazine (TRIF) (88.2 mg, 0.2 mmol), Ter |
| 525 | TAPT-BTA-COF | 10.1016/j.jcis.2022.09.111 | body | heading | solvent | verified | Synthesis of TAPT-BTA-COF The TAPT-BTA-COF was synthesized by Schiff-base reaction as follows: TAPT (35.4 mg, 0.1 mmol) and BTA (16.2 mg, 0.1 mmol) were placed in a 10 mL |
| 606 | TFP-HZ (SSA) | 10.1021/acs.chemmater.6b01954 | body | product-clause | ligand | verified | Replacing PDA in COF-LZU1 (SSA) and TpPa-1 (SSA) with HZ afforded two COFs named TFB- HZ (SSA) (aka ACOF-1)47 and TFP-HZ (SSA) (aka NUS- 2),48 whose chemical structures c |
| 608 | CCOF-MPC (1) | 10.1021/acs.chemmater.7b02131 | body | product-clause | solvent、temperature、time | verified | As shown in Scheme 1, homochiral CCOF-MPC (1) was synthesized in high yield (95%) by heating the mixture of S-(+)-2-methylpiperazine and cyanuric chloride in anhydrous 1, |
| 620 | CTF-FUM-500 | 10.1021/acs.est.6b00425 | body | product-clause | temperature | verified | Trimerization of FUM at 350, 400, and 500 °C yielded CTF-FUM-350, CTF-FUM- 400, and CTF-FUM-500, respectively. |
| 622 | CTF-DCN-500 | 10.1021/acs.est.6b00425 | body | product-clause | temperature | verified | For DCN, the synthesis at 400 and 500 °C yielded CTF-DCN-400 and CTF-DCN-500, respectively. |
| 655 | CF3-TFP-TAPB | 10.1021/acsami.0c00013 | body | product-clause | temperature | verified | OH-TFP-TTA, CF3-TFP- TTA, and CF3-TFP-TAPB were synthesized in Schlenk tubes under N2 at 120 °C for 3 days with o-dichlorobenzene and 1butanol as the solvent and 6 M acet |
| 669 | CONNCO | 10.1021/acsami.0c21823 | body | product-clause | solvent、temperature、time | verified | CON, CONN, and CONNCO were isolated in 69, 89, and 85% from the Schiff-base polycondensation reaction between TFPC and AAB, ABH, and AABH, respectively, at 120 °C for 72  |
| 685 | ETTA-Td COF | 10.1021/acsami.2c04391 | si | product-clause | ligand | verified/crossref-only | The red solid of ETTA-Td COF was obtained after drying under vacuum at 60 ℃ for 12 h. |
| 694 | NUS-9(G) | 10.1021/acsami.6b06189 | body | product-clause | catalyst、solvent | verified | In a typical procedure, NUS-9(G) was synthesized by suspending TFP and DABA with a molar ratio of 2:3 in a small amount of mixed solvent containing equal volume of mesity |
| 700 | Pd@TpBpy | 10.1021/acsami.7b02355 | body | product-clause | ligand、solvent | verified | The Pd@TpBpy was synthesized by reacting 1,3,5-triformylphloroglucinol (Tp) (21 mg, 0.1 mmol) with 2,2'-bipyridine-5,5'-diamine palladium chloride (Bpy-PdCl2) (54.5 mg, 0 |
| 716 | Hydrazone-MTH-TFPB COF | 10.1021/acsapm.2c00543 | body | product-clause | catalyst、solvent、temperature、time | verified | As illustrated in Scheme 1, hydrazone-MTH-TFPB COF was obtained by the Schiff-base condensation of MTH and TFPB linkers at 120 °C for 72 h in the presence of aqueous acet |
| 782 | HHTP-DPB COF | 10.1021/ja206242v | body | product-clause | solvent | verified | The solvothermal condensation of 4,40-diphenylbutadiynebis(boronic acid) (1, DPB) with 2,3,6,7,10,11-hexahydroxytriphenylene (2, HHTP) in a 1:1 mixture of mesitylene:diox |
| 813 | Py-Azine COF | 10.1021/ja4103293 | body | product-clause | catalyst、ligand、solvent、temperature | verified | As an optimal condition, the Py-Azine COF was synthesized upon condensation of hydrazine with TFPPy under solvothermal condition in o-DCB/n-BuOH mixture (1.9/0.1, by vol) |
| 925 | CoTAPP-COF | 10.1021/jacs.1c02932 | si | heading | solvent、temperature | verified/crossref-only | Synthesis of CoTAPP-COF 15 mg Co(OAc)2·4H2O was dissolved in 10 mL DMF, then 50 mg TAPP-COF powder was immersed in the solution for 1 d under 45oC. |
| 1003 | COF-609-15N | 10.1021/jacs.2c05382 | body | product-clause | ligand | verified | We first synthesized terminal amine-15N-labeled TRPN (TRPN-15N, Section S2.1), which reacted with COF-609-THQ,Im to form 30% 15N-labeled COF-609, termed COF-609-15N (Figu |
| 1030 | LZU-72-Boc | 10.1021/jacs.6b07516 | si | product-clause | temperature | verified/crossref-only | 40 °C) and the solid was transformed into a vial, separated by centrifugation, washed with THF (3 × 6 mL) and acetone (3 × 6 mL), and dried at 90 °C under vacuum for 12 h |
| 1051 | COF-V | 10.1021/jacs.6b12885 | body | product-clause | catalyst、ligand、solvent、temperature | verified | Herein, COF-V was synthesized via an imine condensation reaction between 2,5divinylterephthalaldehyde (Dva) and 1,3,5-tris(4aminophenyl)benzene (Tab) using 1:1 n-butylalc |
| 1053 | COF-S-Ph-SH | 10.1021/jacs.6b12885 | si | heading | solvent | verified | Synthesis of COF-S-Ph-SH To the mixture of COF-V (100 mg), benzene-1,4-dithiol (500 mg), and azobisisobutyronitrile (AIBN, 10 mg) in a 25 mL Schlenk tube, trifluorotoluen |
| 1054 | COF-S-Et | 10.1021/jacs.6b12885 | si | heading | solvent | verified | Synthesis of COF-S-Et To the mixture of COF-V (100 mg) and azobisisobutyronitrile (AIBN, 10 mg) in a 25 mL Schlenk tube, ethanethiol (4.0 mL) was introduced under N2 atmo |
| 1088 | Tp-Ttba | 10.1021/jacs.7b06640 | body | product-clause | ligand | verified | Thicknesses of these transparent films obtained are ∼75 nm (Tp-Bpy), ∼90 nm (Tp-Azo), ∼45 nm (Tp-Ttba), and ∼90 nm (Tp-Tta), corresponding to a very high aspect ratio (Fi |
| 1092 | LZU-1 nanocrystals | 10.1021/jacs.7b07457 | body | product-clause | catalyst、ligand、solvent、temperature | verified | In a typical synthesis, NBPDA and TFB were dissolved in 2 mL of ethanol with 10 mg/mL of PVP (Mw = 360,000) and 240 μL TFA, which was heated at 120 °C for 30 min to give  |
| 1105 | COF-366-(F)4-Co | 10.1021/jacs.7b11940 | body | product-clause | ligand | verified | Obtained XAS cobalt L-edge spectra for (d) COF-366-Co, (e) COF-366-(F)4-Co, (f) Co(TAP), and (g) Co(TCPP) are in good agreement with their respective simulated patterns. |
| 1112 | 3D-IL-COF-1b | 10.1021/jacs.8b01320 | body | product-clause | catalyst | verified | Controlled experiments were also conducted by the isoreticular 3D-IL-COF-1 prepared through the solvothermal method (denoted 3D-COF-1a) and the other ionic liquid, 1-buty |
| 1117 | JUC-508 | 10.1021/jacs.9b00485 | body | product-clause | ligand | verified | (b) Condensation of tetrahedral tetrakis(3formyl-4-hydroxylphenyl)methane (TFHPM) and two linkers containing diamine, 4,5-difluorophenylene-1,2-diamine (DFPDA), or DCPDA, |
| 1118 | JUC-509 | 10.1021/jacs.9b00485 | body | product-clause | ligand | verified | (b) Condensation of tetrahedral tetrakis(3formyl-4-hydroxylphenyl)methane (TFHPM) and two linkers containing diamine, 4,5-difluorophenylene-1,2-diamine (DFPDA), or DCPDA, |
| 1154 | TAEPy-COF | 10.1021/jacs.9b03463 | si | heading | ligand、solvent | verified/crossref-only | Synthesis of TAEPy-COF TAEPy-COF was synthesized by the co-condensation of TAEPy and Py(CHO)4.S4 TAEPy (6.6 mg, 0.01 mmol) and Py(CHO)4 (6.2 mg 0.01 mmol) were added to a |
| 1311 | JUC-506 | 10.1038/s41557-019-0238-5 | body | product-clause | solvent、temperature、time | verified | Typically, PAE-COFs were synthesized by suspending HHTP (in anhydrous potassium carbonate) with TFTPN or TFAQ in a mixed solution of N-methyl- 2-pyrrolidone (NMP) and mes |
| 1407 | SIOC-COF-5 | 10.1039/c6cc06637b | body | product-clause | catalyst、solvent、time | verified | As a typical procedure, a mixture of ETTA and BTA in mesitylene/dimethylacetamide/6 M AcOH (15 : 5 : 2 by volume) or a mixture of ETTA and BDTB in mesitylene/dimethylacet |
| 1408 | SIOC-COF-6 | 10.1039/c6cc06637b | body | product-clause | catalyst、solvent、time | verified | As a typical procedure, a mixture of ETTA and BTA in mesitylene/dimethylacetamide/6 M AcOH (15 : 5 : 2 by volume) or a mixture of ETTA and BDTB in mesitylene/dimethylacet |
| 1409 | HAT-NTBA-COF | 10.1039/c6cc09906h | body | product-clause | catalyst | verified | A 1 : 2 (molar ratio) mixture of HAT-6NH2 and 4,40,400nitrilotribenzaldehyde (NTBA) in dimethylacetamide-mesityleneacetic acid (aq., 6 M) (5/5/1, v/v/v) ternary solvent i |
| 1421 | TRIPTA | 10.1039/c6ra01717g | body | heading | ligand | verified | Synthesis of covalent organic framework TRIPTA 1,3,5-Tris-(4-aminophenyl)triazine (TAPT) was synthesized by the trimerization reaction of 4-aminobenzonitrile using tri-  |
| 1429 | Tb-DANT-COF | 10.1039/c6ta07606h | body | product-clause | time | verified | Tp-DANT-COF and Tb-DANT-COF were synthesized by the Schiff-base reaction of DANT (45 mg, 0.15 mmol) with Tp (21 mg, 0.1 mmol) and Tb (16 mg, 0.1 mmol), respectively, in d |
| 1430 | SIOC-COF-7 | 10.1039/c7cc01045a | body | product-clause | catalyst、ligand、solvent | verified | SIOC-COF-7 was synthesized as an orange powder by condensation of 4,400-bis(bis(4-formylphenyl)amino)-[1,10:40,100-terphenyl]- 20,50-dicarbaldehyde (BFATD) and 1,4-diamin |
| 1440 | TPE-TAP-COF | 10.1039/c8tb02870b | body | heading | catalyst、ligand、solvent | verified | Synthesis of TPE-TAP-COF was carried out by the Schiffbase reaction between 4-(4-aldehyde phenyl)ethylene (TPE, 50 mg) and tetra-(4-aminophenyl)porphyrin (TAP, 40 mg) in  |
| 1444 | TABTA-COF-1 | 10.1039/c9cc07500c | body | product-clause | ligand | verified | Similar BET surface areas were obtained as 264 m2 g1 for TABTA-COF-1 and 432 m2 g1 for TABTA-COF-2 (Fig. |
| 1445 | TABTA-COF-2 | 10.1039/c9cc07500c | body | product-clause | ligand | verified | Similar BET surface areas were obtained as 264 m2 g1 for TABTA-COF-1 and 432 m2 g1 for TABTA-COF-2 (Fig. |
| 1461 | TA DBC-COF | 10.1039/c9nr08007d | body | heading | ligand | verified | Synthesis of TA DBC-COF In a 6 mL culture tube, terephthalaldehyde (4.02 mg, 30.0 µmol) and DBCTA (5.83 mg, 15.0 µmol) were suspended in a mixture of BnOH and mesitylene  |
| 1485 | BT-TAPT-COF (1) | 10.1039/d0cc05222a | body | product-clause | ligand | verified | The high crystallinity, excellent chemical stability, easily accessible BT functionalities and high porosity enable the obtained imine-linked BT-TAPT-COF (1) as an effici |
| 1486 | COF-C2v-NH2 | 10.1039/d0cc06536f | body | product-clause | ligand、solvent、time | verified | To implement our design for a COF-to-COF transformation through replacement of building blocks with different symmetries, a heteropore COF (named COF-C2v-NH2, Scheme 1),  |
| 1660 | (R)-CuTAPBP-COF | 10.1039/d1sc06045g | body | product-clause | ligand | verified | The integration of chiral BINOL-phosphoric acid and Cu(II)- porphyrin modules into a single COF framework endows the obtained (R)-CuTAPBP-COF with concomitant Brønsted an |
| 1663 | Tp-Sa | 10.1039/d1ta06732j | body | heading | ligand | verified | Synthesis of Tp-Sa/PDA 200 mg Tp-Sa samples were dispersed in Tris-buffer aqueous solution (50 mL, 10 mM; pH 8.5). |
| 1794 | MnFe2O4@COF | 10.1038/s41598-023-49628-7 | body | heading | ligand、solvent | verified | Preparation of ­MnFe2O4@COF The synthesis of magnetic covalent organic frameworks ­(MnFe2O4@COF) involved dissolving 0.20 g of ­MnFe2O4 nanoparticles in a solution of 50  |
| 1801 | HIAM-0001 | 10.1039/d3tc02305b | body | product-clause | catalyst | verified | HIAM-0002 was obtained using the same solvent combination as HIAM-0001, but using 40 mL of TBAH at 150 1C for three days. |
| 1826 | TPT-DAHQ COF | 10.1002/asia.201900296 | body | product-clause | solvent、time | verified | The TPT-DAHQ COF was synthesized in a Pyrex tube through one-pot solvothermal condensation between TPT-3CHO (Figures S1-S4) and DAHQ- 2HCl in N,N-dimethylformamide (DMF), |
| 2052 | Naph-COF-Cu | 10.1002/anie.202413030 | si | heading | catalyst、solvent | verified/crossref-only | Synthesis of Naph-COF-Cu TAPP-Cu (14.7 mg, 0.02 mmol), naphthalene-1,4-dicarboxaldehyde (7.4 mg, 0.04 mmol), 1, 2-dichlorobenzene (0.5 mL), methanol (0.5 mL) and 6 M aque |
| 2199 | (S)-BHTP-COF | 10.1039/d4cc02028f | si | heading | catalyst、solvent | verified/crossref-only | Synthesis of (R)- and (S)-BHTP-COF An o-dichlorobenzene (o-DCB)/n-BuOH (0.5/0.5 mL) mixture of (R)- or (S)-BINOLDH (0.12 mmol, 64.5 mg), TP (0.08 mmol, 16.8 mg) and aceti |
| 2255 | PM-TPI COF | 10.1016/j.cej.2024.155018 | body | heading | catalyst、ligand、solvent | verified | Preparation of PM-TPI COF film N,N,N',N'-tetrakis(4-aminophenyl)-1,4-phenylenediamine (TPPDA) (0.4892 g, 1.035 mmol), pyromellitic dianhydride (PMDA) (0.4515 g, 2.070 mmo |
| 2256 | NT-TPI COF | 10.1016/j.cej.2024.155018 | body | heading | catalyst、ligand、solvent | verified | Preparation of NT-TPI COF film N,N,N',N'-terakis(4-aminophenyl)-1,4-phenylenediamine (TPPDA) (0.4892 g, 1.035 mmol), 1,4,5,8-naphthalenetetracarboxylic dianhy­ dride (NTC |
| 2271 | TPB-PEO-9-COF-recovered | 10.1039/d4dt01424c | si | heading | solvent | verified/crossref-only | Preparation of TPB-PEO-9-COF-recovered TPB-PEO-9-COF-Mg (30 mg) was immersed in 0.5 M THF solution (30 mL) of 18-crown-6-ether at RT overnight. |
| 2401 | COF-OH-50 | 10.1002/anie.202108522 | si | product-clause | catalyst | verified/crossref-only | Typically, COF-OH-50 was prepared by mixing TAPT (2 mmol, 70.8 mg), DMTA (1.5 mmol, 29.1mg), and DHTA (1.5 mmol, 24.9 mg) in the presence of 6 M acetic acid (0.2 mL) with |
| 2459 | PIQ-COF | 10.1016/j.cej.2024.149986 | body | product-clause | ligand | verified | Results and discussion PIQ-COF was synthesized from NTCDA and TABQ via a solvothermal approach in a mixed solvent consisting of DMF and NMP at 180 ◦C, as depicted in Sche |
| 2475 | COF-Bmim | 10.1016/j.cej.2024.150913 | si | heading | solvent | verified/crossref-only | Preparation of COF-Bmim, COF-MC4trim, and COF-AC4trim by ionic liquid solution process To a solution of 65.7 mg of BmimBr dissolved in 10 mL of isopropyl alcohol was adde |
| 2476 | COF-MC4trim | 10.1016/j.cej.2024.150913 | si | heading | solvent | verified/crossref-only | Preparation of COF-Bmim, COF-MC4trim, and COF-AC4trim by ionic liquid solution process To a solution of 65.7 mg of BmimBr dissolved in 10 mL of isopropyl alcohol was adde |
| 2477 | COF-AC4trim | 10.1016/j.cej.2024.150913 | si | heading | solvent | verified/crossref-only | Preparation of COF-Bmim, COF-MC4trim, and COF-AC4trim by ionic liquid solution process To a solution of 65.7 mg of BmimBr dissolved in 10 mL of isopropyl alcohol was adde |
| 2518 | TNAu-COF | 10.1002/anie.202422869 | body | product-clause | solvent、temperature | verified | TNAu-COF was synthesized through treating TN-COF with KAuCl4 in DMF at 80°C for 1d (Scheme S1). |
| 2533 | APCOF-2 | 10.1016/j.jhazmat.2022.128831 | body | heading | catalyst、ligand、solvent、time | verified | Synthesis of APCOF-2 A mixture of 1,3,5-tri(4-aminophenyl) benzene (TAPB) (35.13 mg, 0.1 mmol), 2,5-dimethoxy terephthalaldehyde (DMTPA) (29 mg, 0.15 mmol), DP (49.72 mg, |
| 2546 | AICOF-1 | 10.1002/anie.202423220 | si | product-clause | ligand、temperature | verified/crossref-only | Under Ar atmosphere, the obtained AICOF-1 membrane was immersed in anhydrous THF solution (500 mL) containing BTCC (1.0 mmol, 265 mg) at 0 °C for 8 h. |
| 2618 | TPDA-BDD COF | 10.1002/anie.202424720 | si | heading | ligand、solvent | verified/crossref-only | Synthesis of TPDA-BDD COF In a dry Pyrex glass tube (10 mL) charged with N,N,N',N'-tetrakis(4-aminophenyl)-1,4- benzenediamine (TPDA) (141.78 mg, 0.3 mmol, 1.0 eq.) and [ |
| 2624 | TB-COF powder | 10.1002/anie.202419946 | si | heading | catalyst、solvent | verified/crossref-only | Preparation of TB-COF powder 42.0 mg trihydroxy-benzene-tricarbaldehyde (0.2 mmol) and 103.3 mg diamino-biphenyl-disulfonic (0.3 mmol) were added to a Pyrex tube containi |
| 2625 | ZIF-8@TB-COF powder | 10.1002/anie.202419946 | si | heading | ligand、solvent | verified/crossref-only | Preparation of ZIF-8@TB-COF powder 0.4576 g Zn(NO3)2·6H2O was dissolved in 25 ml methanol, i.e. solution A, and 0.5028 g 2-MIM was dissolved in 25 ml methanol, i.e. solut |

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
| 1466 | TTT-DTDA COF | 10.1002/anie.202410300 | gate 2: no_identity_mark |
| 1556 | TFB-BD(Me)2 | 10.1039/d1cc04650k | COF name absent from quote |
| 1664 | Tb-Sa | 10.1039/d1ta06732j | quote too short (69) |
| 2151 | TTT-DTDA COF | 10.1002/anie.202410300 | gate 2: no_identity_mark |
| 2153 | TFB-TAPB COF | 10.1002/anie.202406855 | COF name absent from quote |
| 2290 | amide-COF-709 | 10.1021/jacs.4c14971 | gate 2: no_identity_mark |
| 2446 | COF-304 | 10.21203/rs.3.rs-3402628_v1 | gate 2: no_identity_mark |
