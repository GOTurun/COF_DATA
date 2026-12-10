# 论文匹配检验汇总(试点,2026-09-04)

| COF | DOI | 裁决 | 置信度 | 匹配分 |
|---|---|---|---|---|
| COF-SO3H | 10.1038/s41598-023-49628-7 | MISMATCH | high | 0.1 |
| COFilm | 10.12962/j26139960.v7i4.678 | MISMATCH | high | 0.05 |

## 试点结论

两条试点记录全部判 MISMATCH——**这正是三 agent 流水线的价值证明**:
两条都是反查阶段的"标题命中"(看起来最可信的一类),但裁判逐项
对比后发现都是同形异义撞名:

1. **COF-SO3H**:论文实际合成 MnFe2O4@COF-SO3H(三聚氰胺+对苯二甲醛
   + 氯磺酸后磺化),数据库记录是 Tp+对氨基苯磺酸直接缩合——两套配方
   完全不同;且裁判发现数据库配比的化学计量疑点(CHO:NH2 = 2:1),
   建议核对胺单体名是否应为 2,5-二氨基苯磺酸。
2. **COFilm**:论文是印尼语纳米铜抗菌涂层应用文("CoFilm+"为产品名),
   与 COF 薄膜同名不同物;裁判抽查原文确认无任何 COF 字样。

**启示**:名称/标题级 DOI 反查的 title 匹配也可能撞名,入库前应过
三 agent 检验;反查脚本已同步收紧短名语境检查(名字自身含 cof 子串
不再自证语境,COFilm 类撞名今后会在反查阶段就被拒绝)。

## 痕迹说明

每条记录一个目录:`entry.json`(被验条目)、`reader_output.md`(论文
合成报道提取)、`summarizer_output.md`(数据库条目总结)、
`judge_output.md`(逐项对比 + 理由)、`verdict.md`(快速浏览版)。
本次试点经 Claude Code 三 agent(Claude Code 路径,对应
agents/verify_pipeline.md 方式 A)运行,含中间推理与工具调用的完整
原始对话保存在当次会话记录(`~/.claude/projects/<本项目>/<session>/`)
的 agent-*.jsonl 中;无头批量运行(方式 B)则由 agents/verify_pipeline.py
自动逐条写入各目录的 transcript.jsonl。
