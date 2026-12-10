# COF_data-clean

COF(covalent organic framework,共价有机框架)材料数据库清洗工具集:
为数据库中所有命名实体(配体 / 溶剂 / 催化剂 / 单体)批量挂载
**SMILES 结构**,并用 `cof_name` **反查原始文献 DOI**,形成
"结构清洗 → 文献溯源" 的完整闭环。

- GitHub:<https://github.com/GOTurun/COF_data-clean>
- cnb 镜像:<https://cnb.cool/hku-files/smiles-finder>

## 处理效果(2026-08/09,2709 条 COF 数据)

| 阶段 | 指标 | 数量 |
|---|---|---|
| SMILES 清洗 | 含 name 的字段总数 | 12172 |
| | 唯一名称 | 3093 |
| | 已解析(有 SMILES) | 1962(63.4%) |
| | 未解析(null,已全部分类) | 1131(36.6%) |
| | 人工重建金属配合物/大环 | 65 条 |
| | 手工构建结构图 | 38 张 |
| 文献反查 | 唯一 cof_name | 2430 |
| | 反查到论文 DOI | 见 `data/doi_report.md` |

未解析的 1131 个名称不是"没做",而是**全部归类**:
COF 材料名本身(595)/ 论文自造缩写(327)/ 溶剂变体 / 金属盐水合物 /
需人工拼接的配合物 / 材料表面与复合物等,详见报告。

## 流水线

```
cof_data.json
   │
   ├─① add_smiles.py extract       递归提取唯一名
   ├─② add_smiles.py lookup        词典→别名→缓存→PubChem/OPSIN 四级匹配
   ├─③ build_complexes.py          金属配合物/大环模板原子级重建(RDKit)
   │   resolve_metal_complexes.py    名称→模板映射、金属化、合并
   ├─④ 全量质量审计                 分子式 + 大环连接性 + 电荷 三重验证
   ├─⑤ add_smiles.py apply         写回 → cof_data_smiles.json
   ├─⑥ map_and_render.py           COF 溯源索引 + 结构图渲染
   │
   ├─⑦ resolve_dois.py             cof_name → 论文 DOI 反查
   │                               (OpenAlex 优先,配额受限自动切 Crossref)
   └─⑧ extract_dois.py             任意 JSON 递归提取 DOI → 下载链接
                                   (衔接 sage-journal-downloader 批量下载)
```

## 快速开始

```bash
cd <目标 JSON 所在目录>
python add_smiles.py extract    # 提取唯一名 -> unique_names.json
python add_smiles.py lookup     # 四级查询 -> smiles_map.json
# (可选)金属配合物阶段,需 RDKit:
python build_complexes.py
python resolve_metal_complexes.py
python add_smiles.py apply      # 写回 -> *_smiles.json(不覆盖原文件)
# (可选)报告素材,需 RDKit + PIL:
python map_and_render.py
# (可选)cof_name 反查论文 DOI:
python resolve_dois.py          # -> doi_map.json / dois.json / doi_report.md
# (可选)生成文献下载链接(含 OA 直链):
python extract_dois.py doi_map.json      # -> dois.json + download_links*.txt
```

## 仓库结构

```
├── README.md                        # 本文件
├── SKILL.md                         # Claude 技能调用说明(/cof-smiles-cleaner)
├── scripts/                         # 全部脚本(可独立分发)
│   ├── add_smiles.py                # 主流水线:extract / lookup / apply
│   ├── smiles_dict.py               # 内置人工核对词典(溶剂/催化剂/配体/安全缩写)
│   ├── build_complexes.py           # 金属配合物模板重建(RDKit)
│   ├── resolve_metal_complexes.py   # 名称->模板映射与合并(RDKit)
│   ├── map_and_render.py            # COF 溯源索引 + 结构图渲染(RDKit + PIL)
│   ├── resolve_dois.py              # (V3)cof_name -> 论文 DOI 反查
│   │                                #      OpenAlex/Crossref 双源,可断点续跑
│   └── extract_dois.py              # (V2)任意 JSON 提取 DOI -> 下载链接
│                                    #      (V3)--platform 多出版社模板 + OA 直链
└── data/                            # 本库(COF-2709)实跑产物示例
    ├── doi_report.md                #   DOI 反查统计报告
    └── cof_name_to_doi.json         #   cof_name -> {doi,title,year,journal} 紧凑表
```

## 设计要点

- **纯缩写不在线查询**:TTA、SA、3a 这类缩写经 PubChem"尽力匹配"会得到
  无关分子,错误 SMILES 比空值更有害,留给人工分类
- **模板重建优于信任 PubChem**:卟啉/酞菁在 PubChem 上有大量互变异构体、
  N-取代异构体和坏沉积记录,金属配合物用验证过的模板原子级重建,
  产物做分子式 + 连接性 + 电荷三重验证
- **离子对表示金属化**:大环两个 N 去质子化为 `[n-]`,金属独立成
  `.[M+2]` 组件,RDKit 完全合法且避免配位键歧义
- **null 保持 null**:无法确认结构的名称宁可留空,不猜
- **DOI 反查宁缺毋滥**:match 只认归一化后名字真实出现在标题/摘要,
  检索通道本身不作数;仅正文提及(score<2)判为未找到;材料名不可能
  早于其命名,故**最早年份的摘要级提及 = 首次报道**。OpenAlex 共享
  IP 配额受限时自动切 Crossref,断点缓存可续跑,未命中条目重跑自动重试

## 依赖

- **基础三步**(extract / lookup / apply):Python 3 标准库即可,
  在线查询用 urllib 请求 PubChem PUG REST / OpenAlex / Crossref
- **金属配合物阶段**(build_complexes / resolve_metal_complexes):RDKit
- **结构图**(map_and_render):RDKit + Pillow

## 文献下载(V2 起,搭配 sage-journal-downloader)

```bash
python extract_dois.py doi_map.json [--platform doi|sage|acs|rsc|wiley|springer]
```

- 默认生成 `doi.org` 链接(任何出版社都能解析);
  `--platform` 可切换出版社 PDF 直链模板
- 输入为 `doi_map.json` 时,开放获取论文另出 `download_links_oa.txt`
  (出版社/仓库直链,无需登录)
- 批量下载按 sage-journal-downloader 的 Chrome 地址栏流程(单窗口、
  机构订阅已登录);拿不到的论文走馆际互借 / 通讯作者 / 预印本,
  不接 Sci-Hub 之类盗版镜像

## 分发

把整个目录(含 scripts/)拷给对方,或 `git archive`/zip 后发送。对方需要:
- 目标 JSON 数据库文件
- Python 3;金属配合物阶段另需 `pip install rdkit pillow`
- 在线查询阶段可访问 PubChem/OpenAlex/Crossref(离线时词典命中仍可用)

## 版本记录

| 版本 | 内容 |
|---|---|
| V1 | cof-smiles-cleaner 技能包:SMILES 清洗主流水线(5 个脚本) |
| V2 | 整合文献下载:extract_dois.py + sage-journal-downloader,形成闭环 |
| V3 | cof_name -> 论文 DOI 反查:resolve_dois.py(OpenAlex/Crossref 双源,最早提及=首次报道);extract_dois.py 多出版社链接模板 + OA 直链;实跑数据示例 |
