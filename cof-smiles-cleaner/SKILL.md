---
name: cof-smiles-cleaner
description: 为 COF 材料数据库中的 ligands/solvents/catalyst 等含 name 字段的条目批量添加 SMILES,含金属配合物模板重建与全量质量审计。输入 JSON 数据库,输出带 smiles 字段的清洗后数据库与报告。用法:/cof-smiles-cleaner <json文件路径>
---

# COF 数据库 SMILES 清洗

为 COF(covalent organic framework)材料数据库中所有含 `name` 字段的对象
(ligands、solvents、catalyst 等)添加 `smiles` 字段,并对金属配合物/
大环家族做模板级重建与质量审计。

## 输入

用户给出一个 JSON 数据库路径(或 `$ARGUMENTS`)。每个条目通常含:
`ligands[].name`、`synthesis_conditions.solvents[].name`、
`synthesis_conditions.catalyst.name`。脚本会递归扫描**所有**含 `name` 的 dict,
不依赖固定 schema。

## 使用

skill 自带脚本在 `scripts/` 下,复制到目标 JSON 所在目录运行。
基础三步仅需 Python 3 标准库;金属配合物阶段需 RDKit。

### 第 1 步:提取唯一名

```bash
python add_smiles.py extract
```

递归扫描所有含 `name` 的 dict -> `unique_names.json`(按角色统计 + 出现次数)。

### 第 2 步:查询 SMILES

```bash
python add_smiles.py lookup
```

四级匹配,结果写入 `smiles_map.json`:
1. **内置词典** `smiles_dict.py`(SOLVENTS/CATALYSTS/LIGANDS/ABBR_SAFE):
   归一化小写匹配,离线可用,人工核对过
2. **别名表** `ALIAS_DICT`:数据库里见过的乱拼原名
3. **PubChem 缓存** `pubchem_cache.json`
4. **PubChem PUG REST** 在线查询(+ OPSIN 兜底 IUPAC 名):
   - `clean_query()` 清洗候选名(去缩写括号、去 glacial/aqueous/(6 M) 等修饰、
     归一化拼写),按 / + 拆分混合溶剂分别查询后用 `.` 连接
   - `is_bare_abbreviation()` 防护:纯缩写(TTA、3a、SA、TTF-4CHO、含@的
     复合材料名)**不在线查询**——PubChem 会把缩写"尽力"匹配到无关分子,
     错误 SMILES 比空值更有害;这些留给词典或人工
   - 限速 <5 req/s;503/超时自动重试且不缓存临时失败

### 第 3 步:金属配合物 / 大环家族(需 RDKit)

PubChem 对卟啉/酞菁/金属配合物的记录质量差(互变异构体、N-取代异构体、
坏沉积),此阶段用可靠模板原子级重建:

```bash
python build_complexes.py        # 模板重建 -> rebuilt_templates.json
python resolve_metal_complexes.py  # TASKS 映射合并 -> smiles_map.json
```

- `build_complexes.py`:以验证过的自由碱(如 TAPP)和 CAS 验证记录
  (如 CuPcF16 离子对)为模板,原子级替换官能团(NH2->CHO、F->OH/COOH/NH2)
- `resolve_metal_complexes.py`:
  - `metallate()` 去质子化两个大环 N-H,追加 `.[M+2]` 离子对组件
    (卟啉=4 个大环 N,酞菁=8 个,函数两者都支持)
  - `swap_metal()` 换中心金属;`protonate_freebase()` 反向去金属
  - `TASKS` 字典是**数据库特定**的名称->(类型, 模板, 金属)映射,换库需重新策划
- 每个产物做三重验证:**分子式 + 大环 N 连接性(恰好 2 个重邻居)+ 电荷**

### 第 4 步:全量质量审计

对 `smiles_map.json` 全图扫三类问题(RDKit):
1. 不可解析的 SMILES(lookup 阶段存 PubChem 原始返回,无校验)
2. 大环 N 有 >2 重邻居(取代基接到环内氮 = 互变异构体坏记录)
3. 分子式与名称预期不符 / 自由基原子(卟啉原类坏记录)

发现的坏记录回到第 3 步用模板覆盖。

### 第 5 步:写回数据库

```bash
python add_smiles.py apply
```

生成 `cof_data_smiles.json`(**不覆盖原文件**),每个含 `name` 的对象添加
`smiles` 字段(查不到 = `null`)。

### 第 6 步:报告素材(需 RDKit + PIL)

```bash
python map_and_render.py
```

- `cof_index.json`:每个名称出现在哪些 COF(数据库无 DOI 字段时,cof_name
  是唯一溯源标识)
- `structures/`:手工构建分子的结构图 + `manifest.json`(文件、分子式、
  所属 COF、别名)

向用户汇总:已填充/null 数量、手工构建清单(含结构图)、null 分类
(COF 材料名 / 论文缩写 / 溶剂变体 / 金属盐水合物 / 需拼接配合物 /
论文编号 / 材料表面 等)。

### 第 7 步(可选):cof_name 反查论文 DOI(V3)

数据库没有 DOI 字段时(本库 2709 条即如此),用 cof_name 反查
首次报道该材料的论文:

```bash
python resolve_dois.py            # -> doi_map.json / dois.json / doi_report.md
```

- **双源自动切换**:OpenAlex 优先(标题检索 + 全文兜底两遍);
  共享 IP 触发每日配额(Retry-After > 10 min)自动切 Crossref
  (`query.title` + `query.bibliographic` 两遍),断点缓存 doi_cache.json 可续跑
- **打分**:标题含名 +5 / 摘要含名 +2 / COF 语境 +1 / 综述 -3;
  best <2 分(仅正文提及)判为未找到;同分取最早年份(首次报道)
- 产物:`doi_map.json`(含候选列表)、`dois.json`(唯一 DOI 表,
  可直接喂给 extract_dois.py)、`doi_report.md`(摘要命中待人工确认 +
  未找到清单)

### 第 8 步(可选):文献下载(V2 起搭配 sage-journal-downloader)

数据库本身含 DOI,或第 7 步已反查出 DOI:

```bash
python extract_dois.py <database.json>            # 提取 DOI
python extract_dois.py doi_map.json               # 第 7 步产物直接用
# -> dois.json + download_links.txt(可选 download_links_oa.txt)
# 然后按 sage-journal-downloader/SKILL.md 用已登录的 Chrome 批量下载 PDF
```

- DOI 提取是 schema-free 递归扫描所有字符串值,末尾标点自动清理
- 下载链接模板可选:`--platform doi|sage|acs|rsc|wiley|springer`
  (默认 `doi.org`,任何出版社都能解析;出版社直链需配合机构订阅登录)
- 输入是 `doi_map.json` 时,开放获取论文的出版社/仓库直链另存
  `download_links_oa.txt`,无需登录直接下载
- 拿不到的论文走图书馆馆际互借、向通讯作者索取或找预印本,
  **不要接 Sci-Hub 之类盗版镜像**(版权风险 + 镜像域名常为钓鱼站)

### 第 9 步(可选):论文匹配检验(三 agent,V3)

对已写入 `paper_doi` 且下载到 PDF 的条目,用三个角色验证
"论文报道的反应 = 数据库这条记录":

```bash
python apply_dois.py        # DOI 写回 -> cof_data_smiles_dois.json
python download_papers.py   # OA 直链/出版社 IP/HKU 图书馆 三层下载
# 然后按 agents/verify_pipeline.md 跑三 agent(Reader/Summarizer/Judge)
```

人格与提示词在 `agents/personas/`,编排与痕迹保留方案见
`agents/verify_pipeline.md`。**所有对话痕迹逐条落盘**
(`verification_traces/<cof_name>/transcript.jsonl` + 各 agent 输出),
供人工复核。

## 维护

- 人工确认新映射 -> 加进 `smiles_dict.py` 对应字典(注意 key 必须是
  `norm()` 后的形式:小写、单空格)
- 重跑 `lookup`:词典命中优先,已缓存的在线结果自动跳过
- SMILES 写法约定:盐类用离子对(如 `CC(=O)[O-].[Na+]`、`[Fe+2]` + 2 OTf-),
  混合溶剂用 `.` 连接,金属化大环用 `[n-]...[n-].[M+2]`
- 换新数据库时:`TASKS`/`DIRECT`/模板选择需按新库的名称重新策划;
  `build_complexes.py` 的重建函数(swap_amino / rebuild_pc / selective_pc)是通用的
