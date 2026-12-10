# 无 DOI 行台账 20261031

库 `cof_data_smiles_dois.json`，短清单 `_nodoi_shortlist_net20261031.json`。无 DOI 行 **1517**；今日各次写库新给 DOI **44** 行。

| 桶 | 行 | 处置 |
|---|---|---|
| `queued-pending-write` | 12 | 已有通过打包的作业，等写库，不要再搜 |
| `blocked-hold` | 19 | 被打包器/门拒绝，理由在 JSON 里 |
| `fine-review-pending` | 141 | 细筛给了 review/conflict/fix/defer → 等独立阅读裁决，不是搜索任务 |
| `lead-readable` | 120 | 有可读候选还没被细筛读过 → 跑 noquote_evidence，不必下载 |
| `lead-fetchable` | 247 | 候选是正刊 DOI 但文本不在盘上 → 下载后细筛 |
| `read-on-disk-none` | 69 | 盘上候选已被细筛判 none（名字不在文中）→ 语料对这行已问尽 |
| `candidate-junk` | 909 | 只有 Crossref 附件(.s00N)候选，等同没搜过 |

## 挂起理由

| 理由 | 行 |
|---|---|
| appears only as mention - a procedure uses this material, none makes it; that quote belongs to the next step | 5 |
| this SI never names the material as its own token (a longer or shorter name is a different step or a different material) | 5 |
| Downloaded from pubs | 3 |
| Downloaded from pubs.​acs.​org/​cmatex/​article-supplement/​787054/​pdf/​cm6b01954_si_001/​ by guest on 26 October 2026  | 2 |
| the cut is only 77 chars | 1 |
| the cut is only 34 chars | 1 |
| the cut is only 33 chars | 1 |
| 'Scheme S3.' 紧接引文之前 | 1 |

## 今日写库

| gate 3 | 新给 DOI | 行 |
|---|---|---|
| _rowdiff_nodoi_r1_20261031.txt | 26 | 11, 12, 14, 15, 67, 185, 266, 267, 269, 271, 284, 285 |
| _rowdiff_nodoi_r1drop_20261031.txt | 8 | 141, 174, 179, 564, 587, 1066, 1313, 1818 |
| _rowdiff_nodoi_r2_20261031.txt | 2 | 795, 1314 |
| _rowdiff_webleg2_20261031.json | 1 | 602 |
| _rowdiff_webleg_20261031.json | 7 | 238, 239, 240, 241, 242, 243, 244 |
