# COFilm 检验裁决(试点)

**裁决: MISMATCH**(置信度 high,匹配分 0.05)

- DOI: 10.12962/j26139960.v7i4.678(印尼语期刊,2023)
- PDF: papers/10.12962_j26139960.v7i4.678.pdf
- 检验时间: 2026-09-04(Claude Code 三 agent 试点)

## 裁决意见

这是一次**标题字符串撞名**误配:反查靠论文标题里的 "(CoFilm+)" 以
title 方式匹配进来,但论文的 "CoFilm+" 是作者自合成纳米铜 + 有机涂料
的抗菌喷涂涂层产品名(印尼语社区服务文章),与数据库的 COFilm
(DFB + TMT、KOH 催化、石英基底气相辅助外延 COF 薄膜,同族还有
COFilm/R-BBNA、R-chirCOFilm)是**同名不同物**。裁判抽查论文全文,
未检出 covalent / organic framework / COF / triazine / terephthalaldehyde /
epitax 任何字样。逐项对比:名称实指、单体、配比、溶剂、催化剂、温度、
方法、合成类型全部不一致。

## 建议后续

- 剔除该 DOI 与 COFilm 条目的关联;按合成条件(TMT + 对苯二甲醛、KOH、
  n-butanol/1,2-dichlorobenzene、vapor-assisted epitaxial)重检真实出处
- 给数据库条目加注撞名风险标记,复核 doi_map 中其他低分 title 匹配

## 痕迹清单

- `entry.json` / `reader_output.md` / `summarizer_output.md` / `judge_output.md`
- 原始对话见 Claude Code 会话记录(当日 agent-*.jsonl)
