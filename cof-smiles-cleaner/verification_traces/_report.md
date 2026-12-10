# COF 论文-数据匹配审计报告(2026-09-07,第二批 12 条)

三角色流水线(paper-reader / data-summarizer / match-judge,互相隔离):
从 644 条"已下载 PDF 的条目"中随机抽 12 条(seed=42)审计。
(2026-09-04 试点 2 条 COF-SO3H/COFilm 均 MISMATCH,见文末历史)

## 汇总:8 MATCH / 2 PARTIAL / 2 MISMATCH(命中率 67%)

| # | COF | DOI | 裁决 | 分数 | 置信 | 备注 |
|---|-----|-----|------|------|------|------|
| 1 | 2,3-DhaTab | 10.1002/anie.201600087 | **MATCH** | 0.95 | high | 单体/溶剂/条件逐字一致,76% 产率 |
| 2 | 2D-BPTA-COF | 10.1021/jacs.9b13824 | **MATCH** | 0.95 | high | 用量 MW 自洽,PXRD/晶胞逐字命中 |
| 3 | TP-COF-BZ | 10.1021/jacs.7b02303 | **MATCH** | 0.95 | high | 乙酸 0.2/0.154=1.30 精确复现论文 1/12/1.3 |
| 4 | DHP-COF | 10.1021/jacs.1c13534 | **MATCH** | 0.95 | high | 19/1 溶剂比精确复现,化学计量自洽 |
| 5 | DPP2-HHTP-COF | 10.1021/acs.chemmater.8b02882 | **MATCH** | 0.95 | high | 晶胞六参数逐字一致;但 DB DPP2 mmol 疑录错 |
| 6 | TG-PD COF | 10.1038/s41467-024-53945-4 | **MATCH** | 0.97 | high | 超声参数(40%/550W/3mm/连续)逐项吻合 |
| 7 | JUC-677 | 10.1002/anie.202416240 | **MATCH** | 0.98 | high | 单体 mg 逐字一致,Rietveld 晶胞相同 |
| 8 | COF-808 | 10.1002/anie.201909020 | **MATCH** | 0.95 | high | 首次报道名;四醛 SMILES 库内错误需修 |
| 9 | TPB-TP-COF | 10.1021/jacs.6b08377 | **PARTIAL** | 0.60 | medium | 反应一致但记录表征块来自他文;库内 3 条同名条目 DOI 错配 |
| 10 | TP-Por CON | 10.1021/acsami.1c10031 | **PARTIAL** | 0.45 | low | 名/温度/时间吻合但单体组合两侧对调,疑字段录入错误 |
| 11 | TAPT-COF | 10.1039/d4cp01963f | **MISMATCH** | 0.10 | high | 论文合成 CC-TAPT-COF(三聚氯氰+TAPT,THF/DIPEA 回流),非本条目材料 |
| 12 | g-C3N4@COF | 10.21203/rs.3.rs-4558412_v1 | **MISMATCH** | 0.15 | high | 论文 melamine+邻苯二甲醛/DMSO/180°C/釜,库为 TFP+TAPT/均三甲苯体系/120°C/封管 |

## 关键发现

1. **EPMC 摘要级匹配会错配同名材料**(3/12 出错或存疑):TAPT-COF、
   g-C3N4@COF、TP-Por CON 的 DOI 均为 EPMC abstract 命中反赋。
   摘要里提到该名字 ≠ 该论文合成了该材料。
2. **TPB-TP-COF 暴露同名条目错位**:cof_data.json 内 3 条同名
   (TPB-TP-COF / "TPB-TP-COF (1)" / 原始文献簇),当前 DOI 应改配给
   "TPB-TP-COF (1)",原始来源应为 Nat. Chem. 2015, 7, 905 / Chem. Commun. 2016, 52, 3690。
3. **数据库侧系统性质量缺陷**:
   - 多条单体 SMILES 为片段式(TPB、BPTA、TPB-H)或明显错误
     (COF-808 四醛 C1=C=CC=C=C1 不含氧)
   - DPP2 用量 25.02 mg ↔ 0.153 mmol 隐含 MW≈163,实际 ≈612,疑小数点错
   - TAPT-COF 条目 TAPT 141.2 mg 记 0.04 mmol(应 ~0.4 mmol)
   - 气氛/后处理/产率字段普遍缺失
4. **匹配正确的条目质量很高**:8 个 MATCH 多数有晶胞/PXRD 逐字级佐证,
   主流程(数据库条目 ↔ 论文)总体可靠。

## 建议

- EPMC abstract 命中的 DOI 赋值增加合成细节比对或人工复核后再入库
- 对 644 条全量跑此审计(reader 走 pdfminer 文本抽取即可)
- 修复各条目 judge_output.json 中 check_next 列出的 SMILES/用量错误

---

## 历史:2026-09-04 试点(2 条,均 MISMATCH)

| COF | DOI | 裁决 | 置信度 | 匹配分 |
|---|---|---|---|---|
| COF-SO3H | 10.1038/s41598-023-49628-7 | MISMATCH | high | 0.1 |
| COFilm | 10.12962/j26139960.v7i4.678 | MISMATCH | high | 0.05 |

- COF-SO3H:论文实际合成 MnFe2O4@COF-SO3H(三聚氰胺+对苯二甲醛+氯磺酸后磺化),
  数据库记录是 Tp+对氨基苯磺酸直接缩合——两套配方完全不同;且数据库配比的
  化学计量疑点(CHO:NH2 = 2:1),建议核对胺单体名是否应为 2,5-二氨基苯磺酸。
- COFilm:印尼语纳米铜抗菌涂层应用文("CoFilm+"为产品名),与 COF 薄膜同名不同物。

**启示**:名称/标题/摘要级 DOI 反查都可能撞名,入库前应过三 agent 检验;
反查脚本已收紧短名语境检查(名字自身含 cof 子串不再自证语境)。

## 痕迹说明

每条记录一个目录:`reader_output.json`(论文合成报道提取)、
`summarizer_output.json`(数据库条目总结)、`judge_output.json`
(逐项对比 + 理由 + check_next)。经 Claude Code 三 agent 运行
(agents/verify_pipeline.md 方式 A),完整原始对话在会话记录
(`~/.claude/projects/<本项目>/<session>/`)的 agent-*.jsonl 中。
