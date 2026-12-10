# COF 论文↔数据库 审计判定规则（1022_1 批次）

你是隔离运行的一个 agent，只负责一篇论文。输入文件（JSON）里有：

- `doi`、`title`：论文本身
- `db_records`（A 队列）：库里 `paper_doi` 已经等于这个 DOI 的条目
- `candidates`（B 队列）：库里靠单体名重合筛出的候选条目（含 `idx`、`cof_name`、`db_doi`）
- `paper_text`：论文正文（PDF 抽取，可能有断行/乱码）

## 唯一允许的"匹配"证据：正文合成段落

**摘要/引言/结果讨论里点到材料名，不算。** 必须在 Experimental /
General Procedure / Synthesis of XXX 一类段落里找到该材料自己的制备操作
（单体 + 用量 + 溶剂 + 催化剂/酸 + 温度 + 时间），才判 `SYNTHESIZED`。

每条材料必须给出 `evidence_quote`：从 `paper_text` 里**逐字抄出**的那句/那几句
（不要转写、不要翻译、不要凭记忆）。找不到逐字证据 → 判 `CITED_ONLY`。

三种状态：

| status | 含义 | 处理 |
|---|---|---|
| `SYNTHESIZED` | 正文实验段给出这个材料自己的制备 | 可以写条件；B 队列可以写 paper_doi |
| `CITED_ONLY` | 只在摘要/引言/讨论里提到，或用别处买/借来的材料 | 什么都不写 |
| `NOT_IN_PAPER` | 论文里没有这个材料 | 什么都不写 |

## B 队列还要过单体关

除了合成段落，论文里该材料的单体集合要和库条目 `ligands` 一致（单体名可以不同写法，
但化学上得是同一批单体；比例可以对不上但要在文中能对上）。
单体不一致 → 判 `AMBIGUOUS`，不写 DOI，只在 `notes_zh` 说明差在哪。

## 一篇论文多条 COF：各提各的

- 每个材料**单独**提一条，条件按它自己那段写。
- 论文说"同法制备/typical procedure 一样"、条件确实相同 → 把同一套条件写入这几条库记录（每条都写）。
- 条件不同（不同单体、不同溶剂体系、不同温度时间、不同步骤如金属化/后修饰/放大制备）
  → **各自留一条**，各写各的条件；库里缺的那条要新建（`new_records`）。
- 不许把前驱步的条件抄到后修饰步上，也不许把 A 材料的条件盖到名字相近的 B 材料上。

## 条件字段怎么写

```json
{"ligands": [{"name": "...", "amount": "126 mg, 0.20 mmol", "molar_ratio": "1"}],
 "solvents": [{"name": "mesitylene", "volume_or_ratio": "0.5 mL"}],
 "temperature": {"value": 120, "unit": "C"},
 "time": {"value": 3, "unit": "day"},
 "catalyst": {"name": "6 M acetic acid aq.", "amount": "0.1 mL"},
 "method": "solvothermal, vacuum-sealed, freeze-pump-thaw x3"}
```

- 数值只写论文给的，单位照论文（°C / h / day）。论文没写的字段**留 null，不要猜**。
- `aqueous HAc (6 M) 0.1 mL` 这类催化剂照原样写名称加体积。
- 界面聚合/机械化学/气相生长等非溶剂热路线，写进 `method`，不要硬套 solvothermal。

## 输出

把结果用 Write 工具写到指定路径（一个 JSON，UTF-8，不要包 markdown 代码块）：

```json
{"doi": "...", "paper_title_zh": "...", "materials": [
  {"material_name_in_paper": "...",
   "status": "SYNTHESIZED|CITED_ONLY|NOT_IN_PAPER|AMBIGUOUS",
   "evidence_section": "General Procedure",
   "evidence_quote": "逐字原文",
   "db_idx": [123, 456],
   "share_recipe_with": ["另一个材料名"],
   "conditions": { ... },
   "new_records": [{"cof_name": "...", "why": "库里没有这条", "ligands": [...], "conditions": {...}}],
   "confidence": "high|medium|low",
   "notes_zh": "为什么这样判，中文一句"}
 ],
 "unmatched_db_idx": [...],
 "review_paper": false}
```

- `db_idx` 用输入文件里给的整数，不要自己编号。
- 综述论文（没有自己的实验段）→ `review_paper: true`，`materials` 里全判 `CITED_ONLY`。
- 判不准就判不准，宁可留空也不要写好读的假数据。
