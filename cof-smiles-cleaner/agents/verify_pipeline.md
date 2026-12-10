# 论文匹配检验流水线(三 Agent)

目标:对数据库中已反查到 DOI 并下载到 PDF 的条目,用三个独立角色
验证**"这篇论文报道的反应,是否就是数据库这条记录"**。

```
cof_data_smiles_dois.json 中一条记录 + papers/<doi>__main.pdf
        │
        ├─① paper-reader    读 PDF,只提取合成/反应部分报道
        ├─② data-summarizer 把数据库条目总结成一段话(独立进行,互不见面)
        └─③ match-judge     逐项对比两份输出,裁决 MATCH/PARTIAL/
                             MISMATCH/INSUFFICIENT + 理由 + 置信度
        │
        ▼
verification_traces/<cof_name>/   ← 全部痕迹,供人工检验
```

文件名即证据(2026-10-28 起的统一规范,见 `../REPRODUCING.md`):
`<doi 的 / 写成 _>__main.pdf` 是正文,`__SI.pdf` / `__SI-2.pdf` 是支撑信息,
解析出的文本再加工具标记 `__mu`(PyMuPDF 按 block 顺序,审计读这份)、
`__docx`、`__layout`。找文件一律走 `工作_si_main/textindex.py`
(`texts(doi, MAIN|SI)` / `pdfs(...)`),不要按目录猜,也不要手拼 `<doi>_mu.txt`
这种旧名——它既可能是正文也可能是 SI,历史上就是这样把 SI 当成正文引用的。
写新文件一律走 `工作_si_main/cofnames.py`(`si_filename` / `cache_path`),
`assert_canonical()` 会拒绝任何新拼法。

①与②**并行且隔离**:reader 不看数据库字段,summary 不看论文,
防止先入为主;裁判只拿两份独立产物。

## 角色定义

人格与提示词在 `personas/`(每个文件可直接用作 Claude Code 自定义
agent,放 `.claude/agents/` 即可;也可作为 API 系统提示词):

| 文件 | 角色 | 输入 | 输出 |
|---|---|---|---|
| `personas/paper-reader.md` | 资深实验化学家,只盯合成段落 | PDF 路径 + COF 名 | 合成报道 JSON + 中文概括 |
| `personas/data-summarizer.md` | 数据库策展人,镜子式忠实 | 单条数据 JSON | 反应条件段落 + JSON |
| `personas/match-judge.md` | 质检裁判,逐项裁决 | ①②两份 JSON | 裁决 + 对比表 + 理由 |

三个角色共同的铁律:**只报道真实写出的内容,缺失就标注缺失,绝不补全**;
裁判特别提防"综述概述他人合成"这种看似匹配的陷阱。

## 运行方式 A:在 Claude Code 里跑(推荐,零配置)

1. 把 `personas/*.md` 复制到项目的 `.claude/agents/` 下;
2. 确认 `papers/<doi>__main.pdf` 已在库中(正文;SI 是 `__SI.pdf` /
   `__SI-2.pdf`,不要凭目录猜,用 `textindex.pdfs(doi, kind)` 取),
   数据集已含 `paper_doi`;新到批次先走 intake:
   `python 工作_si_main/normalize_names.py --dirs <落地目录> --as SI --apply`
   → `python 工作_si_main/extract_new.py --write`;
   DOI 反查与下载仍是 `python scripts/apply_dois.py` +
   `python scripts/download_papers.py`(下完必须改名,见上)。
3. 对每条要检验的记录,依次调用三个 agent:
   - `paper-reader`:给它 PDF 路径与 cof_name;
   - `data-summarizer`:给它该条记录的 JSON 原文;
   - `match-judge`:给它前两者的 JSON 输出;
4. 把三份输出原样存入 `verification_traces/<cof_name>/`:
   ```
   verification_traces/<cof_name>/
   ├── entry.json          # 被检验的数据库条目(含 paper_doi)
   ├── reader_output.json  # agent ① 的完整输出
   ├── summarizer_output.json
   ├── judge_output.json
   └── verdict.md          # 裁决结论(方便人快速浏览)
   ```
5. **对话痕迹**:Claude Code 会把每个 agent 的完整对话(含中间推理、
   工具调用、引用的原文)记入会话目录的 `agent-*.jsonl`。跑完一批后,
   把当次会话目录整个复制进 `verification_traces/_session_snapshots/`
   即可离线存档。会话目录可用 `/status` 或
   `~/.claude/projects/<项目名>/` 下最新 `*.jsonl` 找到。

## 运行方式 B:无头批量(API 驱动,适合放量)

```bash
export ANTHROPIC_API_KEY=sk-...        # 或设 ANTHROPIC_BASE_URL 走中转
python agents/verify_pipeline.py --dataset cof_data_smiles_dois.json \
    --papers-dir papers --out verification_traces --limit 10
```

驱动脚本逐条串起三个 agent,**每次 API 请求与回复都原样追加进
`verification_traces/<cof_name>/transcript.jsonl`**(时间戳、角色、
完整消息体,一行一条),连同 `verdict.md`、三份 JSON 一起落盘。
PDF 文本抽取用纯 Python(`pdfminer.six`,pip 安装),不依赖外部服务。

## 抽检建议

- 先跑 `--limit 5` 试点,人工翻一遍 `verification_traces/`,
  确认裁判理由可追溯、JSON 字段齐全,再放量;
- MATCH 高置信条目抽 10% 人工复核;MISMATCH/INSUFFICIENT 全量人工复核;
- 裁决结果汇总表由驱动脚本生成:`verification_traces/_report.md`。
