# Europe PMC 候选：无 DOI 行的材料名，开放获取全文里出现了它（2026-10-30）

这一张表**不写库**。Europe PMC 检索的是**全文包含**，包含不等于合成——它可能只是在讨论、对比或引用这个材料。所以只有标题里就印着材料名的那一部分（`title-names-it`）会被排进下载清单；`--include-fulltext` 才会把"正文里出现过"的也排进去。排进清单也不等于写库：DOI 要先由 `nodoi_body_intake.py` 把正文落地（`%PDF` 且 >=10 KB、规范命名、不覆盖已有名字），再走改名→解析→重扫→三道门→第二双眼睛。

- 本轮询问的材料名：40（还有 1352 个名字未问）
- 库里已握着正文/SI 的候选：0 个（不再下载）
- 标题印着材料名、但**没有 COF 语境**而同名拒绝的：0 个（`CCF-1`、`AZO-1` 这类短名字在生物学文献里也是样品号）
- 排入下载清单：0 个 DOI（title-names-it 0，full-text-only 0）

| 材料名 | 行数 | EPMC 命中 | 其中 OA 记录 | 标题印着它 | 排入清单 |
|---|---|---|---|---|---|
| Anionic COF for organic pollutant  | 1 | 0 | 0 | 0 | - |
| COFTAPB-PDA on Fe/Fe3C@SiO2-NH2 te | 1 | 0 | 0 | 0 | - |
| HBAB-TAPA-COF Membrane without nan | 1 | 0 | 0 | 0 | - |
| Mechanochemical COF for U(VI) remo | 1 | 0 | 0 | 0 | - |
| ACOF-1/PI2000-7 separation membran | 1 | 0 | 0 | 0 | - |
| Freestanding ZIF-8@TB-COF membrane | 1 | 0 | 0 | 0 | - |
| Sonochemical Boronate Ester COF | 1 | 0 | 0 | 0 | - |
| Free-standing ACOF-1 membrane | 2 | 0 | 0 | 0 | - |
| Isoreticular COFs based on TP | 2 | 0 | 0 | 0 | - |
| ACOF-1-72 composite membrane | 1 | 0 | 0 | 0 | - |
| Freestanding TB-COF membrane | 1 | 0 | 0 | 0 | - |
| TMHzcB-TA2/DMeOTA1/DHTA2-COF | 1 | 0 | 0 | 0 | - |
| TMHzcB-TA3/DMeOTA1/DHTA2-COF | 1 | 0 | 0 | 0 | - |
| TMHzcB-TA4/DMeOTA1/DHTA4-COF | 1 | 0 | 0 | 0 | - |
| COF-BTT-TAPT@PTSA thin film | 1 | 0 | 0 | 0 | - |
| TFPB-NBPDA COF nanocrystals | 1 | 0 | 0 | 0 | - |
| Triazine-based COF membrane | 1 | 1 | 1 | 0 | - |
| [E-4F-Azo]0.17-TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| [E-4F-Azo]0.34-TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| [E-4F-Azo]0.50-TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| COF-BTT-BPy@PTSA thin film | 1 | 0 | 0 | 0 | - |
| TB-COF-Zn2+-2-MIM membrane | 1 | 0 | 0 | 0 | - |
| ACOF-1/PI2000-24 membrane | 1 | 0 | 0 | 0 | - |
| Benzothiadiazole-HHTP COF | 1 | 0 | 0 | 0 | - |
| TMHzcB-DMeOTA1/DHTA1-COF | 1 | 0 | 0 | 0 | - |
| TMHzcB-DMeOTA1/DHTA2-COF | 1 | 0 | 0 | 0 | - |
| TMHzcB-DMeOTA2/DHTA1-COF | 1 | 0 | 0 | 0 | - |
| sp2c-COF-5@ETTF-DABP-COF | 1 | 0 | 0 | 0 | - |
| COF Onion Nanostructure | 1 | 1 | 1 | 0 | - |
| DAAQ-TFP COF film on Au | 1 | 0 | 0 | 0 | - |
| TAM-BFBIm-iCOF Membrane | 1 | 0 | 0 | 0 | - |
| TpPa-COF microparticles | 1 | 0 | 0 | 0 | - |
| [HC≡C]0.17-TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| [HC≡C]0.34-TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| [HC≡C]0.50-TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| sp2c-COF-4@TPB-DMTP-COF | 1 | 0 | 0 | 0 | - |
| COF-BTT-TAPT thin film | 1 | 0 | 0 | 0 | - |
| Graphene/DBTB-DETH-COF | 1 | 1 | 1 | 0 | - |
| HBAB-TAPA-COF Membrane | 1 | 1 | 1 | 0 | - |
| Hydrazide-MTH-TFPB COF | 1 | 0 | 0 | 0 | - |
