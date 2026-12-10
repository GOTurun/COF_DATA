# COF 论文提取（B 队列 · 1022_1 批次）

你是隔离运行的一个 agent，负责输入目录里的 **4 篇论文**。每篇一个 brief JSON：

- `doi` / `title`：论文本身
- `paper_excerpt`：正文节选（题名摘要 + 实验段 + 正文里内嵌的 "Synthesis of …" 段落）
- `si_excerpt`：本地有 SI 时才有，标注 `===== SI =====`
- `has_si`：本文是否附带 SI 文本

B 队列的意思是：**这篇论文的 DOI 不在数据库里，它做的材料名字数据库里也没有。**
所以你不需要、也不要去猜数据库的下标。你只做一件事：**这篇论文到底合成了哪些
COF，每个是怎么做的**，并给出逐字证据。数据库对齐由后面的脚本确定性完成。

## 判定门槛（和 A 队列一样，不许放宽）

`SYNTHESIZED` 必须同时满足：

1. 材料出现在 **实验段/方法段/正文里的 "Synthesis of X" 制备段**（不是摘要、不是引言、
   不是"我们用了买来的/文献报道的 X"）；
2. 那一段里能读出**单体（醛/胺的前体）**；用量、温度、时间能给多少给多少。

`evidence_quote` 必须是从 `paper_excerpt` / `si_excerpt` 里**逐字复制**的原文（可以长，
可以跨行，保留原样），脚本会按 24 字符分块回到原文校验；改一个字、翻译、概括都会被判废。

| status | 什么时候用 |
|---|---|
| `SYNTHESIZED` | 上面两条都有，正文或本地 SI 里有逐字的制备段 |
| `CITED_ONLY` | 只有摘要/引言/结果讨论点名，或明确是购买/引用来用；**包括"实验细节在 SI 但本 brief 没有 SI"** |
| `NOT_IN_PAPER` | 节选里根本没有 |

综述论文（没有任何自己的制备段）→ `review_paper: true`，材料全判 `CITED_ONLY`。

## 每个材料要提的字段

- `material_name_in_paper`：论文里怎么叫就怎么写（`TpPa-1`、`COF-OH-50`、`TFB-DB COF`…）。
- `monomers`：该材料的单体，`name` 用论文里的写法（带缩写就照抄），`full_name` 写化学全名，
  `amount` 照论文（`104 mg, 0.20 mmol`），`molar_ratio` 照论文。论文没写的字段 **留 null，不许猜**。
- `conditions`：`solvents`（名字 + 体积/比例）、`temperature`（`{value,unit}`）、`time`（`{value,unit}`）、
  `catalyst`（`{name,amount}`）、`method`（一句话：溶剂热/界面聚合/机械化学/后修饰…）。
- `share_recipe_with`：论文说"同法制备/typical procedure 同上"且条件确实一样的其它材料名。
  不同步骤（金属化、后修饰、膜/粉体、放大）算**不同材料不同条件**，不要合并。
- `si_only`：布尔。`true` 表示制备细节在 SI、本 brief 没有 SI，此时判 `CITED_ONLY`。

## 输出

对每篇论文，用 Write 工具写一个文件（UTF-8，纯 JSON，不要 markdown 代码块）：

`C:\Users\zh447\OneDrive - The University of Hong Kong - Connect\桌面\phd\COF\工作_1022_1\traces_B\<safe>\extract.json`

```json
{"doi": "...", "safe": "...", "paper_title_zh": "中文一句话标题",
 "review_paper": false,
 "materials": [
   {"material_name_in_paper": "...",
    "status": "SYNTHESIZED",
    "evidence_section": "Experimental Section",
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
