# Europe PMC 候选：无 DOI 行的材料名，开放获取全文里出现了它（2026-10-30）

这一张表**不写库**。Europe PMC 检索的是**全文包含**，包含不等于合成——它可能只是在讨论、对比或引用这个材料。所以只有标题里就印着材料名的那一部分（`title-names-it`）会被排进下载清单；`--include-fulltext` 才会把"正文里出现过"的也排进去。排进清单也不等于写库：DOI 要先由 `nodoi_body_intake.py` 把正文落地（`%PDF` 且 >=10 KB、规范命名、不覆盖已有名字），再走改名→解析→重扫→三道门→第二双眼睛。

- 本轮询问的材料串：70（还有 1259 个未问）
- 全池 1404 个名字里，**没有任何样品号形状的词、无法作为标题检索**的：18 个（覆盖 19 行）——它们的名字是"某方法做的、用于某用途的 COF"这类被截断的描述，不是名字；这一路由 `resolve_dois.py` 的标题/摘要匹配负责，不在这里问
- 库里已握着正文/SI 的候选：0 个（不再下载）
- 标题印着材料名、但**没有 COF 语境**而同名拒绝的：0 个（`CCF-1`、`AZO-1` 这类短名字在生物学文献里也是样品号）
- 排入下载清单：0 个 DOI（title-names-it 0，full-text-only 0）
- Europe PMC **知道但没有开放全文**的命中：2 个 DOI（`_epmc_closed_20261030d.txt`）——这些是"这一行出自哪篇文章"的指针，抓取器打不开，只能由人去取；拿到 DOI 不等于写库，仍要落地→解析→三门→第二双眼睛

| 检索串 | 形状 | 行数 | OA 命中 | 全部命中 | 其中 OA 记录 | 标题印着它 | 排入清单 | 闭源指针 |
|---|---|---|---|---|---|---|---|---|
| TMHzcB-TA2/DMeOTA1/DHTA2-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| TMHzcB-TA3/DMeOTA1/DHTA2-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| TMHzcB-TA4/DMeOTA1/DHTA4-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [E-4F-Azo]0.17-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [E-4F-Azo]0.34-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [E-4F-Azo]0.50-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| TMHzcB-DMeOTA1/DHTA1-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| TMHzcB-DMeOTA1/DHTA2-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| TMHzcB-DMeOTA2/DHTA1-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| sp2c-COF-5@ETTF-DABP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HC≡C]0.17-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HC≡C]0.34-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HC≡C]0.50-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| sp2c-COF-4@TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| Graphene/DBTB-DETH-COF | label | 1 | 1 | 1 | 1 | 0 | - | - |
| VCOF-PyrBpy-Piperidine | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [(BPyDC)]100%-ETTA COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HC≡C]1.0-TPB-DMTP-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HC≡C]100-TPB-BPTA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [PF6-]100-TPB-BPTA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| sp2c-COF@TFPPy-PDA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| COF(TpBD)-Pyrrolidine | label | 1 | 0 | 0 | 0 | 0 | - | - |
| ZnFe2O4-seed@TpTt-COF | label | 1 | 1 | 1 | 1 | 0 | - | - |
| [(BPyDC)]25%-ETTA COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [(BPyDC)]50%-ETTA COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [(BPyDC)]75%-ETTA COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HC≡C]50-TPB-BPTA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [OD-]100-TPB-BPTA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [OH-]100-TPB-BPTA-COF | label | 2 | 0 | 0 | 0 | 0 | - | - |
| [PF6-]50-TPB-BPTA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| BCCTP-COF-Cu/Au(111) | label | 1 | 0 | 0 | 0 | 0 | - | - |
| HPs@RCOFS-SH@BA-MIPs | label | 1 | 0 | 0 | 0 | 0 | - | - |
| Polyimide-linked COF | label | 2 | 1 | 4 | 1 | 0 | - | 10.1002/smll.202407525<br>10.1002/anie.202207043 |
| TMHzcB-TA2/DHTA1-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [(BPyDC)]0%-ETTA COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [OH-]50-TPB-BPTA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| Fe/Fe3C@COFTAPB-PDA | label | 1 | 0 | 0 | 0 | 0 | - | - |
| COF-616-CON(CH3)R1 | label | 1 | 0 | 0 | 0 | 0 | - | - |
| DE-NM/Pt@TpBpy-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| DI-NM/Pt@TpBpy-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| OC-NM/Pt@TpBpy-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| Py-COFo-DCB/n-BuOH | label | 1 | 0 | 0 | 0 | 0 | - | - |
| TAPP(Co)-B18C6-COF | label | 1 | 1 | 1 | 1 | 0 | - | - |
| TAPP(H2)-B18C6-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| VCOF-PyrBpy-Cs2CO3 | label | 1 | 0 | 0 | 0 | 0 | - | - |
| dCOF-10.5 Membrane | label | 1 | 0 | 0 | 0 | 0 | - | - |
| (R)-NHC-Au-SA-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| (S)-NHC-Au-SA-COF | label | 1 | 1 | 1 | 1 | 0 | - | - |
| 3D-Py-BDA-S-COF-1 | label | 1 | 0 | 0 | 0 | 0 | - | - |
| A2B2-Por-COFCHCl3 | label | 1 | 0 | 0 | 0 | 0 | - | - |
| Am-COF-BTCA-TATTA | label | 1 | 0 | 0 | 0 | 0 | - | - |
| BCCTP-COF-Cu(111) | label | 1 | 0 | 0 | 0 | 0 | - | - |
| COF-366-(OMe)2-Co | label | 1 | 5 | 5 | 5 | 0 | - | - |
| COF-BTT-TAPT@PTSA | core-token+label | 2 | 0 | 0 | 0 | 0 | - | - |
| COFTTA-DHTA@MWCNT | label | 1 | 0 | 0 | 0 | 0 | - | - |
| NiSN3Por-PDAN-COF | label | 1 | 1 | 1 | 1 | 0 | - | - |
| TB-COF-Zn2+-2-MIM | core-token | 1 | 0 | 0 | 0 | 0 | - | - |
| TMHzcB-DMeOTA-COF | label | 1 | 0 | 1 | 0 | 0 | - | - |
| [HC≡C]100-H2P-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [HO]100%-TAPH-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| [N=N]25%-TAPH-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| dCOF-8.5 Membrane | label | 1 | 0 | 0 | 0 | 0 | - | - |
| ACOF-1/PI2000-24 | core-token | 1 | 0 | 0 | 0 | 0 | - | - |
| Am-COF-BFTPD-MDA | label | 1 | 0 | 0 | 0 | 0 | - | - |
| Am-COF-TFPPy-PDA | label | 1 | 0 | 0 | 0 | 0 | - | - |
| COF-BTT-BPy@PTSA | core-token+label | 2 | 0 | 0 | 0 | 0 | - | - |
| COF@NHC-CuCl/CO2 | label | 1 | 0 | 0 | 0 | 0 | - | - |
| CoPcF8-CoNPc-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| CuPcF8-CuNPc-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
| CuPcF8-H2NPc-COF | label | 1 | 0 | 0 | 0 | 0 | - | - |
