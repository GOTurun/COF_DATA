# COF 论文提取（SI 补录轮 · 1022_1 批次）

你是隔离运行的一个 agent，负责输入清单里的 **4 篇论文**。这些论文上一轮已经提取过
一次，但当时**本地没有 Supporting Information**，大量制备细节拿不到。现在每篇 brief
里都带上了真实 SI（`si_excerpt` 字段，前面有 `===== SI =====` 标记）。你的任务是
**带着 SI 重新提取这篇论文**，把缺的条件补全。

- 输出目录：`traces_SI\<safe>\extract.json`（**新目录**）。
  **绝对不要读写 `traces_B\`**，那一批结果已经验收落库，是另一套东西。
- 判定门槛、字段结构、证据逐字要求与 B 队列完全一致，见下。

## 这一轮的目标（请按此优先级工作）

1. 上一轮判 `CITED_ONLY` 的材料，如果 SI 里能找到它的制备段/typical procedure，
   **改判 `SYNTHESIZED`**，`evidence_quote` 从 SI 逐字抄，`evidence_section` 写
   `Supporting Information, General procedure for ...` 这类 SI 里的小节名。
2. 条件字段尽力补全：`solvents`、`temperature`、`time`、`catalyst`、`method`。
   这是本轮存在的理由——上一轮 95 条新建记录里缺 catalyst 20、time 12、solvents 9、
   temperature 9，就从这里补。
3. SI 里给出的用量、摩尔比、溶剂比例优先用 SI 的（正文常常只写"参照通用方法"）。
4. 正文与 SI 都要看：`share_recipe_with`（论文说"同法制备"）在 SI 里同样成立。

`si_only` 只有在 brief 的 `si_excerpt` 里也确实没有该材料制备段时才填 `true`；
这一批都带 SI，正常情况下应当很少再出现 `si_only: true`。

## 判定门槛（不许放宽）

`SYNTHESIZED` 必须同时满足：

1. 材料出现在**实验段/方法段/正文或 SI 里的 "Synthesis of X" 制备段**
   （不是摘要、不是引言、不是"我们用了买来的/文献报道的 X"）；
2. 那一段里能读出**单体（醛/胺的前体）**；用量、温度、时间能给多少给多少。

`evidence_quote` 必须从 `paper_excerpt` / `si_excerpt` 里**逐字复制**（可长、可跨行、
保留原样），脚本按 24 字符分块回原文校验；改一个字、翻译、概括都会被判废。
**注意**：校验时正文和 SI 都算原文，但不得把两段拼接成一句。

| status | 什么时候用 |
|---|---|
| `SYNTHESIZED` | 上面两条都有，正文或 SI 里有逐字制备段 |
| `CITED_ONLY` | 只有摘要/引言/结果讨论点名，或明确是购买/引用来用 |
| `NOT_IN_PAPER` | 节选里根本没有 |

综述论文（没有任何自己的制备段）→ `review_paper: true`，材料全判 `CITED_ONLY`。

## 每个材料要提的字段

- `material_name_in_paper`：论文里怎么叫就怎么写。
- `monomers`：`name` 照论文写法，`full_name` 化学全名，`amount` 照论文
  （`104 mg, 0.20 mmol`），`molar_ratio` 照论文。论文没写的 **留 null，不许猜**。
- `conditions`：`solvents`（名字 + 体积/比例）、`temperature`（`{value,unit}`）、
  `time`（`{value,unit}`）、`catalyst`（`{name,amount}`）、
  `method`（一句话：溶剂热/界面聚合/机械化学/后修饰…）。
- `share_recipe_with`：条件确实一样的其它材料名。不同步骤（金属化、后修饰、膜/粉体、
  放大）算**不同材料不同条件**，不要合并。
- `si_only`、`confidence`、`notes_zh`。

## 输出

对每篇论文用 Write 工具写一个文件（UTF-8，纯 JSON，不要 markdown 代码块）：

`C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF\工作_1022_1\traces_SI\<safe>\extract.json`

```json
{"doi": "...", "safe": "...", "paper_title_zh": "中文一句话标题",
 "review_paper": false,
 "materials": [
   {"material_name_in_paper": "...",
    "status": "SYNTHESIZED",
    "evidence_section": "Supporting Information, General procedures",
    "evidence_quote": "逐字原文…",
    "monomers": [{"name": "TFB", "full_name": "1,3,5-triformylbenzene",
                  "amount": "104 mg", "molar_ratio": null}],
    "conditions": {"solvents": [{"name": "mesitylene", "volume_or_ratio": "1.7 mL"}],
                   "temperature": {"value": 120, "unit": "°C"},
                   "time": {"value": 72, "unit": "h"},
                   "catalyst": {"name": "6 M aq. acetic acid", "amount": "0.2 mL"},
                   "method": "solvothermal, vacuum-sealed, freeze-pump-thaw x3"},
    "share_recipe_with": ["…"],
    "si_only": false,
    "confidence": "high|medium|low",
    "notes_zh": "为什么这样判，中文一句"}
 ],
 "missed_zh": "没提取到的东西/缺什么，中文一到三句"}
```

宁可少写、留 null，也不要写看着顺眼但论文没给的数。每篇都要单独写文件。
做完把自己负责的 4 个文件路径逐一回报。
