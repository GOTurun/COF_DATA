# V3.7 变更日志 (2026-10-27)

## 核心成果

### 1. 正文级合成证据审计管线（body audit）

新增确定性匹配器 `scripts/audit/audit_body_candidates.py`：只把「同一句里同时出现
COF 名 + 合成动词 + 该条数据自己的温度/时间」的段落判为可用证据，输出
`data/audit_20261027/_audit_body_candidates.json`。

三路检索：

1. 名称锚点句窗（名称后 3 句，≤900 字符）
2. "Synthesis of X" 章节块（≤1800 字符）
3. 数值锚点配对窗（±350 字符，COF 名须在数值之前）

写入端 `scripts/audit/apply_body_audit.py` 六道闸门：正文存在、引文 ≥80 字符、
`clean()` 后逐字命中、含该行 COF 名、覆盖率 ≥0.8、默认 dry-run。

本批结果（`_si_queue_20261027.json`，462 DOI / 806 行）：

| 状态 | 行数 | 含义 |
|---|---|---|
| skip | 160 | 已是 synthesis-verified，重跑直接跳过 |
| auto | 1 | 可自动写入（TMT-COF 因名称不符被写库闸拒绝） |
| review | 87 | 值命中但证据弱，需人工看 |
| fix | 25 | 值对不上，需人工判断是新配方还是错值 |
| defer | 26 | 原文写"按文献方法"，本刊无配方 |
| conflict | 188 | 同名不配方/引文冲突 |
| none | 309 | 正文里找不到任何合成段 |

**数据库变化**：`synthesis-verified` 581 → **636**（+55），
`paper_source = pdf-body` 160 条；全库 2954 行，1282 行有 DOI。

`fix` 复核后真差异 14 条：10 条为数值差异（温度/时间），4 条为方法与 DOI 矛盾
（626 TpTta COF、1267 COF-TpPa-1、2158 TAPA-PDA COF、2602 AMCOF-2），后者待
重新反查 DOI 后再改。

### 2. 新增两个 skill（可复用）

- `skills/cof-body-audit/`：正文证据检索 + 写库；含 `references/evidence-trap-list.md`，
  记录 8 类陷阱（归属错位、时间单位、父体 COF 配方、催化反应窗口、图注、干躁时间等）
- `skills/cof-si-fetcher/`：开放通道 SI 抓取（Elsevier CDN / Europe PMC /
  Nature-Springer ESM / MDPI）+ 浏览器队列；含 `references/publisher-channels.md`

> 注意：`scripts/audit/*.py` 沿用工作目录相对路径，需在 COF 工作根目录下运行；
> skill 里的 `scripts/audit_body.py`、`scripts/apply_audit.py` 是带 ROOT 解析的包装器。

### 3. SI 批量补抓

- 队列 `data/audit_20261027/_si_queue_20261027.json`：462 DOI / 806 行，其中 115 个 DOI 已有 SI
- 开放通道本轮抓取结果：`fetched=0 failed=347 blocked=318`
- Cloudflare/Akamai 拦截的 318 个 DOI（Wiley 124 / ACS 138 / RSC 49 / Science 3 /
  ChemRxiv 4）已生成 `_si_browser_queue.json`，首条 URL 为 PolyU EZproxy 包装地址
- 本批新增 SI 文件：`si/20261027/`（169 件）+ `si/20261022/`（108 件）+ `si/20261027b/`（173 件），LFS 托管
- `si/20261027b/` 为浏览器补抓批次（714 MB，含 `_manifest.jsonl` 清单），其中 6 篇 Wiley
  文章页面无 SI 附件，清单见该目录 `待手动下载_6篇Wiley.md`

## 仓库结构新增

```
cof-smiles-cleaner/
  data/cof_data_smiles_dois.json          最新主库（2954 行）
  data/audit_20261027/                    审计输出与 SI 队列
  data/si_main/                           SI-main 索引/交叉匹配
  scripts/audit/                          正文审计 + SI 抓取脚本（20 个）
  skills/cof-body-audit/                  正文证据审计 skill
  skills/cof-si-fetcher/                  SI 抓取 skill
  si/20261022/ si/20261027/ si/20261027b/  新增 SI 原文（LFS）
```

## V3.7c (2026-10-28) 浏览器补抓 SI 的审计结果

把 `si/20261027b/` 接入正文审计管线：`scripts/audit/si_probe.py` 对每个 SI
跑同一套匹配器，只处理正文阶段没落定的行（none / review / fix / defer / conflict）。

- 覆盖：167 个队列内 DOI，涉及 282 行；其中 199 行进入 SI 探测
  （106 个 PDF + 18 个 Word/Wiley-zip SI；Wiley 的 `_SI.zip` 其实是改了扩展名的 docx）
- SI 判定：auto 35、review 21、fix 15、conflict 41、defer 13、none 74
- 写库：dry-run 35 → 接受 34、拒绝 1（idx 1713 `T-COF 1`：库里名 `T-COF 1`、文中写 `T-COF-1`，
  引文里没有库名，按规则不写）
  - `synthesis-verified` 636 → **670**，`paper_source = pdf-si` 10 → **44**
  - 两轮备份：`…bak_20261028_103920`（27 行）、`…bak_20261028_104455`（7 行）
  - 变化字段只有 `paper_doi`/`paper_match`/`paper_source`/`paper_evidence`，与备份逐行核对
- 新守卫：SI 里的催化程序段（`typical procedures for` / `under CO2 atmosphere` /
  `(balloon)` / `the catalyst were added`）。idx 1442 `3D-HNU5` 曾把 CO2 环加成
  的 25 °C / 12 h 当成自身合成条件，现降为 `fix`
- `reconcile_si.py` 磁盘核对：已下载到 SI 的行 **496 / 806**；仍缺 SI 的 DOI 180 个
- 浏览器队列 318 → **151**（ACS 135 / Wiley 6 / ChemRxiv 4 / RSC 3 / Science 3），
  旧队列留档 `_si_browser_queue_20261027.json`

新增目录：`si_text/20261027b/`（124 个 SI 解析文本，普通 git 对象，非 LFS）。

待办：12 个 DOI 的 SI 是 CONTCAR/结构压缩包（无文字配方）；仍缺 SI 的 180 个 DOI 以 ACS 为主（135 个），
浏览器队列已缩到 151 条；SI 判为 review 21 / fix 15 的行需人工逐条看。

## V3.7d (2026-10-28) 工作记录归档 + 备份清理

删除本地备份前，先把只存在于 `工作_1022_1/`、`工作_si_main/` 里的工作记录搬进仓库，
免得清空间时把"这批数据是怎么 join、怎么核出来的"唯一副本一起删掉：

- `work_1022/`：1022 批次的脚本、agent prompts、traces、briefs、outputs（9.5 MB）
- `work_1027/`：1027 批次的脚本与 `traces_20261027/`（336 KB）
- 全部纯文本，423 个文件，无二进制、无 `__pycache__`

- `work_1022/briefs_pre_edit_backup/`（142 个）与 `traces_SIM_pre_edit_backup/`（26 个）：
  写库前的 brief / trace 版本，其中 27 个 brief 与现行版本不同，是唯一记录 join 改了什么的东西

清理（共释放 109 MB，`数据文件` + `工作_1022_1` 从 609 MB 降到 500 MB）：

- `数据文件/cof_data_smiles_dois.json.bak_*` 22 份，106 MB
- `数据文件/doi_cache_corrupted_20260906.bak.json`、`doi_cache_flawed_scoring{,2}_20260904.bak.json`、
  `opsin_cache.json.bak_20260908`、`pubchem_cache.json.bak_20260908`（后两个与现行缓存内容重复）
- `工作_1022_1/briefs_backup_20261027_095504`、`工作_1022_1/traces_SIM_backup_20261027_095558`

删除前核对：仓库 `data/cof_data_smiles_dois.json` 与主库 2954 行逐行相同（0 行差异）；
最后一份备份 `…bak_20261028_104455` 是 663 行 verified / 37 行 pdf-si，主库 670 / 44，
差额正好等于该批写入的 7 行，链条 `636 → 663 → 670` 自洽。保留 `cof_data_smiles_dois.v32.bak.json`
（9 月 8 日主库快照，4 MB）作为版本血缘。

未删：`临时与备份/`（144 MB）主要是浏览器 profile 副本（`_chrome_profile` 84 MB /
`_chrome_user_copy` 48 MB / `_chrome_real` 2 MB）加调试截图与临时 PDF，涉及登录态，等本人确认再处理。

## V3.7e (2026-10-28) 审计可复现化

把"引文在哪个文本里"这件事也交进仓库，并新增复核脚本 `scripts/audit/verify_evidence.py`：
对每条 `synthesis-verified` 行，用它写库时同一套 `clean()` + 空白折叠，在缓存文本里重新找那句话。

新增进仓库的文本缓存（全部普通 git 对象，可 diff 可 grep）：

- `papers/*.txt`：598 个 layout 解析文本（100 MB），与 PDF 一一对应
- `paper_text/*_mu.txt`：676 个 PyMuPDF 正文（由 `extract_all_pdfs.py --write` 从 216 个此前没抽过的 PDF 补齐）
- `paper_text/1022_batch/*.txt`：1022 批次读过的 173 个文本——其中一部分 PDF 已不在本机
- `si_text/wiley_20261027/`、`si_text/legacy_20261022/`：早期 SI 轮的 21 + 22 个缓存

复核结果（`data/audit_20261028/_evidence_verify_20261028.json`）：

| 来源 | 行数 | 逐字找回 | 仅部分匹配 | 无引文 | 文本缺失 |
|---|---|---|---|---|---|
| pdf-body | 160 | 160 | 0 | 0 | 0 |
| pdf-si | 44 | 43 | 1 | 0 | 0 |
| pdf（1022 批次） | 461 | 29 | 5 | 409 | 18 |
| epmc | 5 | 1 | 1 | 0 | 3 |
| 合计 | 670 | **233** | 7 | 409 | 21 |

把本机 `text_body/ text_si/ text/ 1022/text` 四个工作缓存临时改名后重跑，结果与上表完全一致
（`_evidence_verify_clone_test.json`）——即"只靠仓库就能复核"。

配套改动：`load_body()` 支持多缓存目录与 `must_contain`（同名不同解析器时挑真正含该引文的那份）；
新增 `build_body_jobs.py`（正文侧的 job 打包，此前只有 SI 侧有）；`REPRODUCING.md` 写清目录约定、
命令与预期输出，并列出仍不可复现的部分（409 行没存引文、1672 行没 DOI、180 个 DOI 仍缺 SI）。

## V3.7f (2026-10-28) 文件命名统一：正文与 SI 在文件名里就分得开

问题：同一 DOI 的正文和 SI 曾经只靠目录和大小写区分——`10.1039_c3ce41091a_mu.txt`
可能是正文也可能是 SI，`<doi>.pdf` 在 `si/` 里其实是正文，layout 文本
`<doi>_SI.txt` 排在 `<doi>_SI_mu.txt` 前面。审计要报"这句话在正文还是 SI 里"，
不能靠猜。

新方案（`scripts/audit/cofnames.py` 写、`scripts/audit/textindex.py` 读）：

```
<doi 斜杠变下划线>__main.pdf        正文
<doi>__SI.pdf                       SI
<doi>__SI-2.pdf                     SI 第二部分（保留出版社编号）
<doi>__main__mu.txt                 PyMuPDF 块序文本——匹配器读的就是它
<doi>__SI__docx.txt                 Word / Wiley 的 zip-改名-docx
<doi>__main__layout.txt             layout 模式（旧解析，优先级最低）
```

判定 kind 的三条规则按顺序生效：文件名 token → 内容证据 → 目录。内容证据是
6-word-shingle 重合度（正文缓存 0.38–0.97，另一篇文档 0.01–0.06，切 0.30），
PDF 先比字节再比前 4 页对正文缓存的重合度（切 0.60）。规则 2 必须存在，因为语料
两个方向都错过：SI 被下成 `<doi>.pdf` 挨着真正文，也有 12 份正文躺在 `si/` 里。

改了 4012 个文件、一个没删（唯一一次重名让第二份取 `__SI-2`），清单在
`data/audit_20261028/_renames_20261028.json`；旧写法仍能解析，改名前的 checkout
读法不变。读取端全部改成走 `textindex`：`apply_body_audit.load_body`、
`audit_body_candidates`、`verify_evidence`、`si_probe`、`reconcile_si`、
`extract_body_text`、`extract_all_pdfs`、`retext`、三个 join 脚本；三个抓取器
（`fetch_elsevier` / `fetch_epmc_si` / `fetch_springer_nature`）和 si-fetcher skill
的 `sources._save()` 今后只经 `cofnames.si_filename(doi, n, ext)` 产出文件名，
"本机有没有" 改用 `textindex.pdfs(doi, SI)` 判断，避免同一篇重复下载。

回归（`scripts/audit/naming_regression.py`，`verdict_rename_neutral: true`，
结果存 `data/audit_20261028/_naming_regression_20261028.json`，基线为同目录
`*_prename_baseline.json`）：

| 检查 | 改名后 |
|---|---|
| `verify_evidence.py` | 670 行 / 逐字 233 / 部分 7 / 无引文 DOI 112（有缓存 111）——与改名前一致 |
| 引文位置 | body 190 / si 43（改名前 189 / 44）：`10.1039/c3ce41091a` 那条正文文本过去以裸名混在 `工作_si_main/text/`，现按 `__main` 正确归为正文，总数没变 |
| `apply_body_audit.py` | accepted=34 rejected=1 rows=2954 |
| `audit_body_candidates.py` | 796 条中 762 完全一致，另 34 条是本回合 `si_audit_20261028` 已定论的行，现报 `skip` |
| `si_probe.py` | 199 行逐行一致（只比状态与引文，不比存的 SI 文件名）；状态分布 none 74 / conflict 41 / auto 35 / review 21 / fix 15 / defer 13 |
| `reconcile_si.py` | 队列 462：正文+SI 281、只有 SI 1、只有正文 173、都没有 7 |
| `normalize_names.py` 再跑 | 计划 0 个改名（幂等）：0 重名目标、0 无法解析、0 个目录出现两份 `__main` |
| parse→build→parse | 语料 4265 个文件名 0 处不一致；11 种旧写法仍解析成原本的 kind |

一处配套修正：`textindex.entries()` 过去要求调用方先 `build()`，否则静默返回空——
第一次 `reconcile_si` 报 0/0/0/462 就是这么来的；现在索引惰性构建。
`cofnames.parse_name()` 对不以 DOI 开头的 stem 原先落回旧写法分支，会把
`…_MOESM1__SI.pdf` 解析成带尾下划线的 doi；现在 `__` 一律按 token 处理，正文/SI
判断不再依赖 stem 长得像不像 DOI。

补：用真·clone 复核复现口径时抓到两处问题，已修

1. `git clone` 到临时目录跑 `verify_evidence.py`，得到 670 / 214 / body 171，和本机
   233 / 190 不一样。原因是 19 行的引文来自批次 trace，而 `工作_1022_1/traces` 里那
   7 个 DOI 的 trace 从来没进仓库（仓库只有 `traces_join*`）。现在提交为
   `work_1022/traces/judge_1022/`，`TRACES` 同时读工作目录与仓库镜像；重跑 clone 得到
   670 / 233 / 7、body 190 / si 43、no-quote DOI 112（有缓存 111）、pdf 逐字 29——
   与本机逐字相同。`_evidence_verify_clone_test.json` 已换成这次真 clone 的结果。
2. 把池子扩到 `traces_join*`（168 篇）会让数字变成 302 逐字 / 275 "引文不在缓存里"。
   不是证据崩了，是那些 trace 的 materials 不带 `cof_name`，"该 DOI 最长引文" 会把邻居
   配方的句子安到别的行上。已回退，并把原因写进 `verify_evidence.py` 与
   `REPRODUCING.md`：要收它们，得先把逐 material 的归属修好。

`naming_regression.py` 在 clone 里也是 `verdict_rename_neutral: true`——清单 4012 条里
2610 条属于仓库、1402 条属于本机工作目录，脚本分开计数，否则 clone 会因为"没有本机
目录"而误判。

## V3.7g (2026-10-28) 把命名规范变成工作流：只允许按规范写文件

V3.7f 把已有语料改成统一格式，但没管住"下一批新文件怎么进来"。这一版补的是执行侧：
读有 `textindex` 一个入口，写有 `cofnames` 一个入口，新批次落地有 intake 一步，
写的证据带出处，整套规则由 `naming_regression.py` 机器检查。

**1. 写侧守卫**（`scripts/audit/cofnames.py`）。新增 `BadName`、`assert_canonical()`、
`cache_name()` / `cache_path()` / `write_cache()`、`looks_like_doi()`。要点：文本缓存名
从**它来自哪个文档**推导——DOI、kind、SI 分号全部继承，`.txt` 必须带 tool token；
任何本方案之外的新拼法 `assert_canonical()` 直接抛错。七个产出/消费脚本全部改走
守卫：`extract_body_text`（`C.name_for`）、`extract_all_pdfs`、`retext`、`si_probe`
（`C.build`）、`extract_new`（`C.cache_path`）、`apply_body_audit`（`load_body_file`）、
`verify_evidence`（`T.cache_file`）。`extract_new.py` 里的 Ghostscript `sDEVICE=txtwrite`
删掉——它产出的 `.txt` 名字里既没 kind 也没 tool，正是规范禁止的东西。

**2. intake 成为流水线的第 0 步**（`scripts/audit/normalize_names.py --dirs`）。顺序固定
为**落地 → 改名 → 解析 → 打分 → 打包 → 写库 → 复核**。`--dirs <目录> --as SI` 只处理新
批次，`--as` 是给"裸 `<doi>.docx`、页眉是 Word 元数据"这类四条规则都判不了的文件的人工
override；`extract_new.py` 不猜，遇到名字里没 kind 的文件列出来让你先跑 intake 改名。
清单纪律：V3.7f 那份 4012 条的批量记录永不覆盖，intake/后续批量写带时间戳的
`_renames_<YYYYmmdd_HHMMSS>_intake|_bulk.json`；`--undo` 必须配 `--manifest`（测试期间
一次裸 `--undo` 把 4012 个文件全退回去了，重跑 `--apply` 恢复、`git status` 干净、
仓库那一份从头到尾没动过——所以这条现在是硬要求）。

**3. kind 判定加第 2 条规则：看文档自己的页眉**。首屏位置 0 就是
"SUPPORTING/SUPPLEMENTARY INFORMATION" 才算 SI（不是正文里出现这句就算，Wiley 正文
常在前 400 字符写 "Supporting information is available"）。这条专门治内容比对的循环
引用：混目录里的裸 `<doi>.txt` 要跟"该 DOI 的正文副本"比，而那份副本本身可能就是第二
次下载的 SI。规则序变成 名字 token → 页眉 → 内容 → 目录。

**4. 证据记住它来自哪个缓存**。`apply_body_audit.py` 写库时多存
`paper_evidence.text_file`；`verify_evidence.py` 优先用 `textindex.cache_file()` 打开行里
声称的那个文件，打不开再回退搜索，并在报告里新增 `evidence_provenance`。当前
`matched_file_canonical` 233/233（每个复核命中的缓存名字都自带 kind+tool），
`rows_storing_text_file` 仍是 0——因为守卫上线后还没有新行写进库；总数 670 / 233 / 7、
body 190 / si 43 一个没变。

**5. 回归新增 H、I 两段**（`verdict_writer_contract: true`）。H：7/7 脚本走守卫、0 处手拼
`+'_mu.txt'`、0 个禁用 token、对语料 1451 份文档 `cache_name()` 推出的名字与实际在盘
的名字 0 处不一致、4 个已知坏拼法全部被拒。I：273 个 `__main` 缓存以 SI 页眉开头，其中
99 个 ≥0.90 被同 DOI 的 `__SI` 缓存包含——**94 个 DOI 名字说正文、内容其实是 SI**
（186 份 `papers/*__main.pdf` 里 182 份首页就是这么写的；85 个 DOI 每一份 `__main` 副本
都是 SI 页眉=正文文本根本不在语料里，6 个另存有真正文，3 个没有 `__main` 缓存）。涉及
DB 行 pdf-body 74 / epmc 74 / pdf 9 / pdf-si 4 / manual 1 / crossref 1。

这 94 个 DOI 只报不改，因为是判定结果的标注错、不是证据错：那 74 行的引文在该文件里
逐字找得到，SI 本来就是合规证据源，坏的只是"正文还是 SI"这个标签。要修得改仓库里已提交
的文件名并把这些行改标 `pdf-si`，属于需要点头的写操作。另有一份本机待办：
`工作_si_main/pdf/` 157 份文档（104 PDF + 53 Word），22 份已有缓存、135 份没有
（82 → `__mu`、53 → `__docx`），`extract_new.py --write` 随时能跑，先留着不改是为了让
命名决定可复核。

文档同步：`REPRODUCING.md` 新增"写名字：规范的另一半"、"两项检查查出来的事"，规则表
补第 2 条，命令表补 intake 第 0 步；两个 skill（`cof-body-audit`、`cof-si-fetcher`）
与 `agents/verify_pipeline.md` 按同一口径改写——读只走 `textindex`，写只走 `cofnames`，
不许手拼 `<doi>_mu.txt`。

## V3.7h (2026-10-28) 把"名字写错"变成可修的一步：relabel_si.py

V3.7g 只是把 94 个 DOI 的错标报出来，因为修它要同时动仓库里已提交的文件名和数据库里的
行。这一版把这件活变成一个有清单、有备份、能撤销的工具，并跑完了。

**1. 冲突重新推导，不读旧报告**（`scripts/audit/relabel_si.py`）。规则从两条加到三条：
缓存首屏 SI 页眉、`__main` 缓存 ≥0.90 被同 DOI 的 `__SI` **缓存**包含，新增"同 DOI 的
`__SI.pdf` **首页**有 ≥0.60 落在这份 `__main` 缓存里"。第三条多抓到 4 个 DOI
（`advs.202101884`、`smll.202006882`、`smll.202102944`、`sciadv.aeb5242`）：它们有 SI 的
PDF 却没有 SI 的缓存，页眉又是 Wiley 版权行，section I 的两条规则都看不见。94 → **98**。
第三条规则必须配"正文否决"：同一份 SI 首页有 0.74 落在一篇 RSC 正文里（实验段写在正文的
`10.1039/c9nr08007d`），只有当"落在 SI 里的比例 > 落在仍像正文的副本里的比例"才判 SI，
否则正文会被判成自己的 SI。冲突集还会随判定迭代（最多 4 轮）：一份 `__main` 被摘掉后，
剩余副本才成为可比的正文池。

**2. 分号按内容定，不按空位定**。`__main` → `__SI-<n>` 的 n 由"这段文本就是哪个已有 SI
分卷"决定（同工具用 0.90、跨工具用 `MATCH_CUT` 0.30），只有没有可比对象才退到唯一空位，
PDF 先占位、缓存随后对齐同一分号——修过一个跨工具 bug：`__main__layout.txt` 变成
`__SI-2`，它的 `__mu` 兄弟却变成 `__SI`。

**3. 执行结果**：390 个文件改名（293 份缓存 + 97 份 PDF，195 个新的 (DOI, 扩展名, 分号)
槽位），0 冲突、0 失败、0 删除；其中 292 个是仓库里的已提交文件，git 认成 292 组 rename。
清单 `data/audit_20261028/_relabels_20261028.json`（`--undo` 必须配它）。计划文件
`_relabel_si_plan_20261028.json` 带每份文件的判据原文。

**4. 写库**：77 行 `pdf-body` → `pdf-si`，比预估的 74 多 3 行（`smll.202006882` 两行、
`smll.202102944` 一行，就是第 1 条里新抓到的那 4 个 DOI 上的行）。门槛是"这一行自己的引文
必须在被改名的那份文件里逐字命中"，93 行 `pdf-body` 因此留在原样（引文在仍是 `__main` 的
缓存里）。先备份 `临时与备份/cof_data_smiles_dois.bak_20261028_174745.json`，再按**行号**
对齐比对：2954 → 2954 行、77 行变化、只动 `paper_source`/`paper_evidence`/`audit_notes`，
无意外字段。`paper_evidence` 里同步改 `source='SI'`、`section` 里的 body→SI，并写
`relabel={from,to,reason,evidence,quote_found_in}` 与 `text_file`。

**5. 数字对得上**：`verify_evidence` 总数 670/233/7 一个没动，`matched_file_canonical`
仍 233/233；变化只在归属——found_in 从 body 190/si 43 变成 **body 104/si 129**，
`pdf-body` 160→**83**、`pdf-si` 44→**121**，存 `text_file` 的行 0→**77** 且 77/77 就在
那个文件里被找到。86 条引文从 body 桶挪进 si 桶：77 条是这次改标的行，另 8 条 `pdf` +
1 条 `epmc` 从没声称"正文"，只报告、不跟着改。回归 section I 现在 **0 冲突**，
`verdict_rename_neutral` / `verdict_writer_contract` 都为 true。

**6. 回归 B 段不再把"后续改名"当删除**（`scripts/audit/naming_regression.py`）。批量清单
里 390 条的 `new` 名被 relabel 换掉了，B 原来会报成丢失。现在读批量清单之后写的每一份
`_relabels_*.json`（`.undone.json` 不算），只要旧名有已记录的继任者且在盘，就不算删除——
补的是账，不是阈值。G 段样本 DOI 现在双向断言：`anie.202409250` 的 `__SI`=有文本、
`__main`=没有，因为它的"正文"副本本来就是 SI，这正是整套命名方案要让读者看见的事。

**7. 新批次先查重再落地**（`scripts/audit/check_zip_dupes.py`）。168 条 / 167 个 DOI 的
`SI_downloads.zip` 与盘上文件逐字节比对，**168 条全部重复**，所以一个文件都没落、没有新增
改名；86 个 DOI 的同一份 SI 字节同时躺在 `__main` 名下，这是错标规模的独立佐证。报告
`data/audit_20261028/_zip_dupes_20261028.json`。

**8. intake 积压清掉并重新打分**：`工作_si_main/pdf/` 135 份缺缓存的文档
`extract_new.py --write` 跑完，134 份成功（82 → `__mu`、53 → `__docx`）、1 份
`too_small` 拒收、0 报错，名字全部经 `cofnames` 守卫。再用这批缓存打分
（`SI_DIR=工作_si_main/pdf SI_OUT=数据文件/_si_probe_pdfintake_20261028.json
python scripts/audit/si_probe.py`）：170 份文件 / 138 个 DOI 覆盖到 197 条待决行，
**24 行拿到 SI 实证**（16 个 DOI）= auto 15 / fix 4 / review 5，另有 conflict 26、
defer 7、none 140。auto 的 15 行打包成 `数据文件/_audit_si_jobs_pdfintake_20261028.json`
**只是 dry-run 产物，没写库**——写库要按门槛走 `apply_body_audit.py --apply`。
这批的 `--as SI` 是人给的判定，写之前必须再量一遍：SI 缓存 × 同 DOI 正文缓存比对
（正文同一文档实测 0.38–0.97）全部在阈值之下，所以 `pdf-si` 这个标签站得住。
**更正（V3.7i）**：这一句原先写的"146 次比对最高 0.14"来自一段临时脚本——它把
`textindex.entries()` 返回的元组当路径去比，比的是根本不存在的文件，所以只会得到 0。
固化成 `check_kind_guard.py` 之后重测同一个文件夹：159 份文档、145 份可比对（14 份还没
缓存、9 个 DOI 没有正文可比），最高 **0.344**，仍无 ~1.0 嫌疑；越带的 `10.1038_s41467-
024-45457-y__SI-1.pdf` 是 Nature 的 Open Access 授权页，会把作者与刊名再列一遍。**结论
不变**（0.344 明显低于"同一文档"的 0.38–0.97 带，标签站得住），但数字要按可复现的那版记。
比 12:09 那份报告少 34 行 auto——不是回归，是那 34 行已经在 `si_audit_20261028`
落库、body 打分器现在给它们 `skip` 所以不再进 SI 探针（回归 E 段正是按
`settled_in_round_si_audit_20261028` 记这件事）。

文档同步：`REPRODUCING.md` 的期望输出块改成改标后的数字、"两项检查"改写为"查出来什么、
怎么修的"并给出 relabel 的四条命令；两个 skill 的表里补 `relabel_si.py` 与
`check_zip_dupes.py`，把"94 个 DOI 待用户定夺"更新为已修复的 98/390/77。

## V3.7i (2026-10-28) 第二包 SI：141 份新文件、解锁 33 行，以及"批次必须登记进索引"这条新守卫

**1. 先查重再落地**：`SI_downloads (2).zip` 148 个文档，`check_zip_dupes.py` 拿它和盘上
1453 份文档逐字节比：**3 条 `dupe_identical`**（同 DOI 同字节，跳过）、**141 条
`same_doi_other_bytes`**（同 DOI 但字节不同——我们已经存的是正文或另一份 SI，这次是新的
SI 内容，留）、**4 条 `new_doi`。`--extract` 只落非重复的 145 条。

**2. 四份不是论文的 PDF 先分流**：那 4 个 `new_doi` 是 `10.1126/science.aat7679` 的
CheckCIF 报告，stem 里带 DOI 但不是文档名（`…_aat7679_checkcif_report_…`），移到
`工作_si_main/non_paper_extras/`（**没删**）。留下的 **141 份 = 135 个 DOI**（多出的 6 份
全是 `10.1021/jp807692w`，它的 SI 被出版商拆成 SI … SI-7 七个单页文件），全部经
`cofnames.si_filename()` + `assert_canonical()` 命名，intake 复扫 `0 files to rename`。

**3. 抽取**：`extract_new.py --write` → `extracted=135 too_small=0 errors=0`，141 个
`__SI__mu.txt` 进 `text_si/`。踩坑记录：后台跑长任务时接 `| head -6` 会被 SIGPIPE 杀掉
（只落了 6 份就"完成"），改成 `> 数据文件/_extract_new_acs2.log 2>&1` 重跑才对。

**4. `--as SI` 这个人工判定，写之前又量了一遍**：135 个 DOI 全部有正文缓存可比，SI 缓存
× 正文缓存的 6-gram 重叠 140 份 <0.30、只有 `10.1021/jp807692w` 0.385 越了带；14 份缓存
严格以 SUPPORTING INFORMATION 开头，**允许页码前缀**（`1 Supporting Information`、
`S1 Supporting Information for …`）之后是 90 份。0.385 那份是 **ACS 的 SI 封面页**
（1 页，正文 "1 Supporting Information J. Phys. Chem., B Title: …" 把论文标题和作者重抄
一遍，所以和正文共享词汇），SI-2…SI-7 是 Figure S1–S6、重叠只有 0.046–0.097。
**结论：`__SI` 标签站得住**，越带是封面 boilerplate 不是错标。这次量的是临时脚本，已经
固化成工具 **`工作_si_main/check_kind_guard.py`**（只读，`--dir <批次> [--out …]`，报
band、两种 header、suspects 清单，suspect 才 exit 1），报告
`数据文件/_acs2_kind_guard_20261028.json`，人工判定记在
`数据文件/_acs2_kind_guard_verdict_20261028.json`，免得下一轮重新审一遍。同一工具顺手
复测了上一批（`工作_si_main/pdf`，159 份文档 / 145 份可比对 / 最高 0.344，越带那份是
Nature 的 Open Access 授权页）——那批当时记的"最高 0.14"是坏的临时脚本给的，更正见上面
第 8 条。

**5. 打分**：`si_probe`（`SI_DIR=工作_si_main/si_acs_20261028`）141 份文件 / 135 个 DOI
覆盖 **178 条待决行**，其中 **57 行拿到 SI 实证** = auto 33 / review 20 / fix 4，另有
conflict 35、defer 5、none 81。33 条 auto（24 个 DOI）打包成
`数据文件/_audit_si_jobs_acs2_20261028.json`——**只是 dry-run 产物，一行的库都没写**；
写库要按 `cof-body-audit` 的门槛走 `apply_body_audit.py --apply`。

**6. 这批暴露的真问题：落了地的批次没登记进索引，看起来就像"SI 还没下载"**。
`check_zip_dupes.py --extract` 造的是 `工作_si_main/si_<tag>/`，而"我们手上有什么"是
`textindex.FOLDERS` 那份清单定义的；清单里没有这个目录，`reconcile_si.py` 就报 135 个 ACS
DOI "still no SI"，并把它们留在下载队列里等第二次下载——正是 skill 里 "do we already have
this?" 要防的失败模式，只是这次防的是脚本自己。补上那行 `FOLDERS` 之后：**队列 462 个 DOI
里 still-no-SI 从 180 降到 45**（10.1021 只剩 1 个），**行覆盖 496/806 → 736/806**，
body+SI 187 → 322；`_si_browser_queue.json` 的 151 个 DOI **关掉 135 个，剩 16**
（6 Wiley 找不到 SI 链接、4 ChemRxiv、3 RSC、2 Science、1 ACS）。
守卫补在回归里：**新增 J 段** `check_intake_registered()` 走一遍每个
`工作_si_main/si_*/`，把里面每个带 DOI 名字的文档拿去问索引能不能取到，取不到就记一条；
`verdict_intake_registered` 单独成项，**退出码现在同时要求三项**（改名中立 / 写入契约 /
批次登记），下次漏登记会直接红而不是悄悄少算。

**7. 复现**：141 份 PDF 进 `si/acs_20261028/`（LFS 挂载）、141 份文本缓存进
`si_text/acs_20261028/`，所以评审的 clone 不需要我们的下载文件夹也能重跑。全套回归
（本机）：A 4933 files / duplicate slots 0 / duplicate cache names 0、B 4012 条
`nothing_deleted` true 且 `later_manifests` 只剩 1 条（同一份 manifest 从 `数据文件/` 和
仓库副本各读一次，按 basename 去重后不再重复计数）、C 4965/0、D 11/11、E 0 unexplained、
I 冲突 0、J 2 folders / 310 documents 全可达，三项 verdict 全 true；H 现在盯 **8** 个
脚本（新增的 `check_kind_guard.py` 也算 reader：它拿 `C.cache_name()` 问索引，不自己拼
路径），derive 1733 个缓存名 0 mismatch。`verify_evidence.py` 总数**不变**
（670 / 233 / 7，matched `si 129 / body 104`，`text_file` 77/77）——新缓存不会改写已写
引文的归属，只可能解锁新行，这正是期望的行为。

复现这一半现在有一条命令：`bash 工作_si_main/clone_parity.sh`。它 `GIT_LFS_SKIP_SMUDGE=1`
真 clone `_repo`，**DB 与脚本都取自这份 clone**（`data/cof_data_smiles_dois.json` 已入库，
且与本机的 `数据文件/cof_data_smiles_dois.json` sha256 相同：`3be8caa05b03`），把
`scripts/audit/*.py` 铺成 `工作_si_main/`，然后在里面跑 `naming_regression.py` 与
`verify_evidence.py`，两份报告复制回 `data/audit_20261028/*_clone_test.json`。
这一版数字：三项 verdict 全 true，A 3015 files / 2910 canonical / 105 legacy / duplicate
slots 0，C 3112/0，D 11/11，E body 762 identical + 34 settled（与本机同一份口径，因为
re-scored 的 `_audit_body_candidates.json` 已提交）、probe 199/199，G 5/5 24 paths，
H 8/8 producers、1199 derive、0 mismatch，I strict 0 / paged 1 / 冲突 0，J 0 folders
`all_registered` true；`verify_evidence.py` 与本机**逐字相同**（670 / 233 / 7，matched
`si 129 / body 104`，`text_file` 77/77，per-source 全对）。两处只在本机出现的差异写进了
`REPRODUCING.md`：B 的 `collisions` 本机 1、clone 0——那条冲突记录指向
`工作_si_main/text/`，仓库里没有这个目录，脚本只统计"目录存在"的冲突；I 的 paged header
本机 2、clone 1——`10.1038/s41467-020-15918-1` 在本机有两份 `__main__layout.txt`
（仓库 `paper_text/1022_batch/` 一份 + 批次自己的 `工作_1022_1/text/` 一份），
两边都是 0 gated conflict。

**8. 顺带查出一个新的错标候选（未动，等你定夺）**：把"允许页码前缀"的 header 规则加进
section I 之后，I 报 `paged_header_dois: ['10.1038_s41467-020-15918-1']`。它的
`10.1038_s41467-020-15918-1__main__layout.txt`（20261022 批次，本机 + 仓库各一份）开头是
"S1 Supporting Information for Crystalline and Stable Benzofuran…"，25389 字符、页码
S1–S20、22 处 "Figure S"、没有 Abstract——**它整份就是 SI**，而且这个 DOI 在盘上**只有
这一个缓存**（没有正文、没有 SI、PDF 也不在库里）。6 行（行号
878/879/2782/2783/2784/2785）挂在它名下、标的是旧的 `pdf`、没有 `text_file`。
之前的 98-DOI 修复看不到它，原因有两条：I 的 header 规则锚在第一个字符，而这份文件第一个
token 是页码 `S1`；containment 规则要求同 DOI 有一份 `__SI` 可比，而这个 DOI 一份都没有。
建议的修法（**还没执行**）：`relabel_si.py --dirs` 把两份缓存改名成 `__SI__layout.txt`
（走 manifest，可 `--undo`），再重打分这 6 行——改的是仓库里已提交的文件名并会动行标签，
和 2026-10-28 那次修复同类，所以要你点头。


## V3.7j (2026-10-29) 写库 33 行 + 那道"缓存其实属于另一篇论文"的坎

**1. 写库**：acs_20261028 那批的 33 条 SI auto 作业（24 个 DOI）按门槛落库——先备份
（`cof_data_smiles_dois.json.bak_20261029_092102`），dry-run accepted=33 / rejected=0，
再按**行号**对齐比对备份：2954→2954 行、改 33 行、新增 0 行，动的字段只有
`paper_match`/`paper_source`/`paper_evidence`，新填 DOI 0 个。verified 行 670→**703**，
逐字引文 233→**266**，`text_file` 记录 110/110 全部能在所指缓存里找到（si 162 / body 104）。

**2. 那道门自己出了问题**（`scripts/audit/verify_job_doi_identity.py`）。给
`10.1038/s41467-020-15918-1` 重打分得到的 4 条作业，第一道门（逐字 + coverage 1.000 +
名字在引文里）全过，第二道门当时也**放行**——因为那份缓存里确实有那个 DOI 字符串。但它只
出现一次，位置是编号参考文献的末尾：`…proton super flow. Nat. Commun. 2020, 11,
DOI:10.1038/s41467-020-15918-1. S9. Yang, Y.; …`。任何一篇文章都会引用别的文章，所以
"DOI 在文件里"从来不等于"这个文件是这篇文章"。现在规则是：DOI 出现在文档自己的
References/Bibliography 标题之后，或前面 60 字符读起来像 `<刊名> <年份>, <卷>, doi:` 的
引文尾巴，就标 `cited-in-reference` 并**丢掉这个信号**（丢掉的内容照旧写进报告，因为"文件
里有这个 DOI"正是人眼会误读成通过的那句话）。ACS 下载水印仍算标记，它不是参考文献。改完
回归：acs2 那 24 个 DOI 仍是 strong 1 / verified 23，一个新 block 都没多——门槛收紧没有
误伤；那 4 行则从 `verified` 变成 `no_identity_mark`。

**3. 第三个信号：Crossref**（新模块 `scripts/audit/crossref.py`）。库里 `paper_title`
常是中文，token 化后一个拉丁词都不剩，标题信号只能报 `title-unusable`；SI 首页又常常不印
自己的 DOI。这种文档以前只能挂人工。现在两路内部信号都失败时才查 Crossref，把该 DOI 的
标题拿去做**同一条**规则（首 1200 字符里 frac ≥ 0.75 且连续 ≥ 5 词）；查到的标题写进
`数据文件/_crossref_titles.json`，离线也能复验；报告里 `verified_by_crossref` 列出所有
只靠这一步过关的 DOI——外部佐证比出版社水印弱， reviewers 得看见有几个。查失败不写缓存，
`CROSSREF=off` 可整段关掉。

**4. 那份缓存真的属于另一篇论文**：它的封面横幅是 "Crystalline and Stable
Benzofuran-Linked Covalent Organic Frameworks from Irreversible Cascade Reactions"，作者
Yan Su, Yuejuan Wan, Hong Xu, Ken-ichi Otake, Xiaohui Tang, Liangbin Huang, Susumu
Kitagawa, Cheng Gu——Crossref 把这 8 人和这个标题给 `10.1021/jacs.0c05970`；而
`10.1038/s41467-020-15918-1` 是 Tao/Zhai/Wonanke/Addicoat/Jiang 的
"Confining H3PO4 network…"。库里那 6 行（878/879/2782–2785）挂的是 Nat. Commun. 的 DOI，
`paper_title` 却是 JACS 那篇的中文标题。语料侧也对得上：JACS 正文（PDF + 2 份缓存）在库，
它的 SI 一份没有；Nat. Commun. 连正文缓存都没有。六个材料名在 JACS 正文出现 4–29 次、SI
出现 4–15 次。

**5. 改名工具**（新脚本 `scripts/audit/fix_cache_doi.py`）。它先把两个 DOI 都问一遍
Crossref：`--to` 必须匹配文档自己的开头（frac ≥ 0.75、连续 ≥ 5），`--from` 必须**不**匹配，
否则拒绝——这次 1.00/10 对 0.30/3。然后把该 DOI 名下的所有缓存（正文/SI、mu/docx/layout、
PDF）用 `cofnames.build()` 重建成规范名、过 `assert_canonical()`、写进带
`direction: reattribute` 的清单，`--undo --manifest` 可回。目标名已存在时绝不覆盖，只报
"同一份文档两个名字"。执行：2 份文件
`10.1038_s41467-020-15918-1__SI__layout.txt` → `10.1021_jacs.0c05970__SI__layout.txt`，
0 失败；undo 2/2 再 apply 2/2，往返验过。库里 0 行的 `text_file` 指向旧名，所以改名没有
打断任何一条证据链。

**6. 顺手抓到命名模块一个真 bug**：`cofnames.build()` 先前只在该串"看着像 DOI"时把它原样
当 stem 用——传进去 `10.1021/jacs.0c05970`（数据库和 Crossref 的写法）就会把斜杠留在文件名
里，而带斜杠的"文件名"是一个目录；`os.path.join` 把它藏成 `10.1021/` 子目录，
`assert_canonical()` 只看 basename 所以放行了。现在 `build()` 无条件走 `doi_stem()`，并在
结果里出现分隔符时抛 `BadName`。回归三段 verdict 全 true（A 4933 files / 4754 canonical，
C 4965/0，D 11/11，H 8/8 producers、1733 derive、0 mismatch）。

**7. 回归 B 段现在跟着改名的链走，不再一跳**：批量清单的 `new` 名如果被后续清单再搬一次
（20261029 先 `__main`→`__SI`，随后 `__SI`→另一个 DOI），一跳查找到第二跳就断，会把一次
有据可查的搬家报成删除。现在顺链多跳（带环检测），并按 `direction` 收
`_relabels_*.json` 与 `_reattribute_*.json`；未 `--apply` 的计划不算数，免得给一次没发生的
搬家开脱。数字回到 `moved_on_by_a_later_manifest: 392`、`working_entries_absent_here: 0`、
`nothing_deleted: true`。

**8. kind 判定的第 5 条规则**（`relabel_si.py`）：页码前缀的 SI 横幅（`S1 Supporting
Information`）以前会被锚在字符 1 的正则漏掉；现在允许页码前缀，但要求同一文档里 ≥ 5 处
`Figure S`/`Table S`/`Scheme S` 交叉引用才认，正文池也相应排除它。`si_probe.py` 加了语料
模式（`SI_DOIS=<doi>[,...]` 直接读 `textindex` 里该 DOI 的 SI 缓存，并把"已
synthesis-verified 但没存引文"的行也纳入候选——不然重打分永远是 0 行）。

**9. 没写的那 4 行**：按门槛"只写逐字实证、判不准挂起"，且库里已写的 DOI 只能由人撤销，
所以这次只 rehearsal：`_audit_si_jobs_whatif_jacs_20261029.json`（4 条作业，DOI 改写成
JACS）→ 第一道门 dry-run accepted=4 / rejected=0 / cov=1.0，delta
`doi 10.1038/s41467-020-15918-1 -> 10.1021/jacs.0c05970`；第二道门 `verified`（靠 Crossref
信号）。另外 2 行（2782/2783）打分是 `fix`：那份 SI 的段落一次描述两个产物
（GS-COF-1-COOH 与 GS-COF-2-COOH 同一锅 H3PO4 浸渍），归属本身要人看。**等的是这 6 行
DOI 改判的点头。**

**10. clone 复现重跑了一遍**（`scripts/audit/clone_parity.sh`，本轮把两份报告写到
`data/audit_20261029/`；20261028 那两个旧文件留着，因为之前的表格引过它们）。全新
`git clone`（跳过 LFS smudge，验证器只读文本缓存）里的 `verify_evidence.py` 与本机的
输出**逐字相同**：703 / 266 / 7，`matched in {'si': 162, 'body': 104}`，112 个无引文 DOI
里 110 个有缓存文本，`rows_storing_text_file 110 / of_those_found_in_that_file 110`，
每个来源的分解也一致。唯一变少的是 `caches.paths`（clone 3131 / 本机 4993）——本机多
留着不进仓库的那几个目录：`工作_si_main/text_body` 的 676 份正文缓存、`text_si` 的 407 份
SI 缓存、`text` 的 70 份、`工作_1022_1/text` 的 173 份，加上两次 SI intake 目录和
`工作_si_main/pdf` 里的文档。而验证器真正解析到的规模两边完全相同：807 个 DOI、703 份
main、488 份 SI——少的是副本，不是证据。回归三段 verdict
在 clone 里同样全 true，
I 段两栏都是 0/0/0：上一版表格里"本机 2 个、clone 1 个 paged 页眉"的那两份
`10.1038_s41467-020-15918-1__main__layout.txt`，正是第 5 点搬走的那两个文件，所以这一条
不再是本机独有的 multiplicty，而是两边都为 0。REPRODUCING.md 的对照表按本轮实测数字重写。

**11. 第 9 点等的那声"点头"到了，6 行已写库**（用户选择"6 行全改成 JACS"）。写分两遍：
第一遍 `--apply` 落 DOI / 来源 / 逐字引文（备份 `…bak_20261029_111047`），第二遍同一批作业
带 `note` 字段再 `--apply`，把"旧 DOI 由用户 2026-10-29 批准撤销"写进 `audit_notes`
（备份 `…bak_20261029_111403`）。门 1 dry-run 与实写都是 **accepted=6 rejected=0 rows=2954、
cov=1.0**；门 2 `verified`（靠 Crossref 标题，`verified_by_crossref` 1 个 DOI）；门 3 按行序
比对两次备份，改动行恰好 `[878, 879, 2782, 2783, 2784, 2785]`，第一遍动
`paper_doi / paper_source / paper_evidence / audit_notes`，第二遍只动 `audit_notes`，
`synthesis_conditions` 改动 **0**、仍引用被撤销 DOI 的行 **0**
（记录 `数据文件/_rowdiff_jacs6_20261029.txt`）。写库后 `verify_evidence.py`：
verified **703**（未变，这 6 行本来就是 synthesis-verified、只是没引文）、逐字 **266 → 272**、
`text_file` **110 → 116**（116/116 在那份缓存里重新命中）、`matched in`
**si 162 → 168** / body 104、无引文行 **409 → 403**、涉及 DOI **112 → 111**、
`pdf 461 → 455` / `pdf-si 154 → 160`。

**12. 新工具 `cut_si_jobs.py`：引文必须"造出"这一行的材料**。`si_probe.py` 的判据是
"同一段落里出现本行名字 + 条件"，两步法论文会把它骗过去——对 `GS-COF-1-COOH` 来说，
下一步那一段（`Synthesis of H3PO4@GS-COF-1-COOH … was added 100 mg of GS-COF-1-COOH`）
名字、用量、温度、时间全齐，但那一步里它是**原料**。把那种段落写进本行就是"把后修饰步
的配方抄到前驱体上"。规则改为：名字必须在程序标题里（`Synthesis of X`、
`Under optimal conditions for X synthesis`）或在造出动词之后（`to give` / `yielded` /
`afforded` / `was dried to produce`）才算产品；名字整体成词匹配，`GS-COF-1` 不算出现在
`GS-COF-1-COOH` 里。一个标题合法地服务多行——一锅两个产物就两行同引文同条件、各留一条
（2782/2783 浓 H2SO4/H2O/冰醋酸 105 °C 48 h 引入 -COOH、2784/2785 H3PO4 浸渍，都是这种情况，用户确认"那俩都用同
一个条件"）。它只读 `textindex.texts()`，不自己拼路径，所以第 9 个"声明过的生产者"
就是它，H 段 **9/9 routed**。


## V3.7k (2026-10-29) 无出处行的反查：把 cut_si_jobs 的角色语法反过来用

（第 13 点属于本版；它和 V3.7j 的 33 行写库在同一天完成，提交信息里用的就是 V3.7k。）
**13. 1672 条"完全没出处"的行：先用本地语料反查，再谈下载**。这些行只有名字、单体、
条件、PXRD，连 `paper_title` 都是空的，所以出处得"找"而不是"复核"。新工具
`工作_si_main/scan_nodoi_corpus.py`（仓库 twin `scripts/audit/`）把 `cut_si_jobs.py` 的
角色语法反过来用：从行到 1128 份已缓存文档，问"这个材料有没有在哪篇我们手里已有的论文里
**被造出来**"。实测（`数据文件/_nodoi_corpus_scan_20261029_vetoed.json`）：产物身份命中
**231 行**，其中 **101 行**被本行自己存的条件值印证，**475 行**只是提及，**945 行**在语料里
根本不出现。扫描比切引文更严，因为这里的线索是直接给人看的、不再过两道门，所以加了四条
句子级否决：①`cited-in-reference`（从门2借来的同一套规则，参考文献标题之后不算）、
②`citation-tail`（句子里出现 `<刊名> <年>, <卷>, <页>` 就是在引别人的工作——`sp2c-COF`
那条命中正是 `2020, 132, 12260 - 12267 … yielded sp2c-COF quantitatively`）、
③`publisher-boilerplate`（出版商下载水印，`Downloaded from pubs.acs.org … was obtained`
不是作者写的句子）、④`DEFER`（`according to the previously reported procedure`，`TpPz`
那条就是）。这一轮四道否决丢掉 **854 句**；同时把"造出"的语法补全（分词 `giving/producing`、
被动 `X was obtained by the condensation of A and B`、`afforded two COFs named A and B`
这种列表里的第二个产物），被动式还要求名字仍在主语位置（`the turnover frequencies … of
TAPP(Co)-B18C6-COF were obtained` 说的是 TOF 不是 COF）。净效果：83 → **101** 条印证。
`build_nodoi_jobs.py` 把线索打包成门1的作业格式，并在排队前就跑门1自己的逐字/长度/覆盖/
名字检查、读门2的身份判定：**排队 78 行 / 62 个 DOI**（58 行靠文档里印着的 DOI、20 行只靠
Crossref 标题——这些行没有 `paper_title`，标题信号用不上），拦下 23 行（8 行名字不是逐字
拼写、8 行引文太短、7 行落在 5 个"缓存里连身份标记都没有"的 DOI：
`10.1002/anie.202218868`、`10.1002/anie.202303606`、`10.1002/anie.202410300`、
`10.1021/jacs.4c14971`、`10.21203/rs.3.rs-3402628_v1`）。门1空跑 `accepted=78 rejected=0`，
**库里一行都没改**。摘要匹配那条老路也跑了，但**当天只推进了一小截**：`代码_数据获取/resolve_dois.py` 在隔离
目录 `工作_nodoi_resolve/`（自带 `doi_cache.json`，不覆盖仓库里的 `数据文件/doi_map.json`）
对 1588 个从没查过 OpenAlex 的名字发起尝试，跑到约 190 个名字就撞上 OpenAlex 日配额
（日志 `openalex daily quota hit -> skipping it this run`），已查的 190 个里 7 个拿到候选
（标题 3 / 摘要 4）写进 `工作_nodoi_resolve/doi_map.json`，剩下 1398 个因为配额被跳过、**没有**
记进 `tried`，明天配额复位可以直接续跑；同一天改跑 Semantic Scholar（慢池 3 s/次）。
这条路的产物只是线索：摘要提一句不等于这篇论文合成了它，必须落地正文/SI 再走三道门。H 段生产者登记 **9 → 11**（两个新脚本都只走
`textindex.texts()`），三段 verdict 仍全 true。

## V3.7l (2026-10-29) 写库 78 行 + 把"仅被提及"变成引用轨迹 + 整条线自动化成一个 skill

**14. 第 13 点那批线索，用户点头后落库；顺带把溯源这条线做成一条命令。**

**① 78 行写库。** 备份 `数据文件/cof_data_smiles_dois.json.bak_20261029_133325`，
`apply_body_audit.py --apply` 报 `accepted=78 rejected=0 rows=2954`。第三道门这一轮
**变成了工具**：`工作_si_main/rowdiff_backup.py`（仓库 twin `scripts/audit/`）按
**行序 index** 对齐当前库与指定备份，逐行取字段差集，只允许 `paper_doi /
paper_match / paper_source / paper_evidence / audit_notes` 五个字段动，行数变了、
名字顺序变了、动到别的字段、或**已有 DOI 被替换**，任一成立就 `verdict_fail: yes`
退出码 1。实测：`rows before=after=2954`、**改动 78 行**、`fields changed
{audit_notes:78, paper_doi:78, paper_evidence:78, paper_match:78, paper_source:78}`、
**已有 DOI 被替换 0 行**、新获得 DOI 78 行、存引文的行 272 → **369**、
synthesis-verified **703 → 781**。它存在的原因很具体：此前"改了哪些行"是靠临时脚本
用 `(cof_name, paper_doi)` 比集合，库里上千行 DOI 为空互相碰撞，一次虚报出几百行
"被修改"；业务键不能用来做写后复核，这条现在写在门3自己嘴里。
复核（`_evidence_verify_20261029_afternodoi.json`）：verified 781 / 逐字 **350** /
部分 7，body 158 & si 192，存 `text_file` 的 **194 行 194/194** 就在它自己声称的那份
缓存里被找到，`matched_file_canonical` 350/350；无引文行 **403**、涉及 111 个 DOI，
其中 **110 个的文本已在盘上**（唯一没有的是 `10.1007/s40843-026-4165-1`，就是那篇文件
名 DOI 写错的）——第 21 号待办因此从"要先把文章重新下下来"变成"拿已有缓存再跑一遍"。

**② 475 行"仅被提及"的正确用法。** 提及不能写库，所以新工具
`build_nodoi_mention_queue.py` 只回答一件事：**它指向哪篇该下的论文**。实测结论要先
泼一盆冷水：472 行有归属的提及，其**提及方 243 个 DOI 全部已在盘上**——下它们一无
所获。有价值的信号在**句子旁边的编号引用**：472 行里只有 37 句带 `[n]`/`(n)` 标记且
能落回该文档自己的参考文献表；参考文献条目几乎从不印 DOI，所以用
`crossref.search_bib()`（新函数，`query.bibliographic`，答案缓存
`data/_crossref_bibsearch.json`，可离线复验）解析条目串，**年、卷、第一作者姓三者都
吻合才接受**。为什么非要第一作者：只要求"任意作者姓吻合"时，一条 Nat. Commun. 2024,
15, 的 COF 引用被匹配成《Online legal driving behavior monitoring for self-driving
vehicles》——因为它作者行第三个也姓 Wang。最终 **34 行有轨迹、38 个轨迹 DOI、28 个要
下**，其中 7 个可走开放渠道，21 个（Wiley/ACS/RSC）进人工队列
`_browser_queue_nodoi_20261029b.json`，**全程不碰影子库**。两个纯机械坑：① 提及句子
的偏移是在 `squash(clean(text))` 里数的，直接读原始缓存会让每个窗口错位、轨迹一个都
找不到；② 正则截出来的 `10.1002/anie.202`、`10.1021/acs.nanolett.5` 不是 DOI，后缀
必须有一段 ≥4 位数字才允许进下载清单（`plausible_doi()`）。

**③ 落地即量：开放渠道那一发没换来线索。** 7 个开放 DOI 里 Springer/Nature 下成
`10.1038/s41467-024-48862-5`（3 份 SI → `si/nature_20261029`，2 份有文本、第 3 卷是
纯图，**0 字节缓存删掉而不是留着冒充证据**），Elsevier 对另外 6 个返回
`no mmc found`——那是论文没有补充材料，不是抓取器失败。落地后重扫：
`documents_scanned` 1128 → **1134**，而 649 条 detail **逐条字节相同**
（`_nodoi_scan_20261029c.json`）。那 20 行引用指向的论文**并没有合成我们的任何材料**。
这一条必须写下来：轨迹给出的是"值得一读的论文"，不是"必然有收获的下载"。

**④ 摘要匹配那条老路收尾。** Semantic Scholar 跑完 1587 个名字、OpenAlex 约 190 个
撞日配额即停（未查的 1398 个没记进 `tried`，配额复位可续跑），两路合计只产出
**7 个候选 DOI**。重新打包排队时门1的自检 + 门2把 4 条拦下（`COF name absent from
quote` 两条、`quote too short (69)` 一条、`no_identity_mark` 一条），最终
**3 行候选**（`10.1002/anie.202410300` 两行、`10.1021/jacs.4c14971` 一行）——
**只是彩排，没写库**。结论：标题/摘要检索解决不了"只有名字"的行，能推进它们的还是
本地语料反查 + 逐字合成段。

**⑤ 一整条线变成一条命令 + 一个 skill。** `工作_si_main/nodoi_hunt.py`（仓库 twin）
按顺序跑 9 步：反查扫描 → 打包 → 门1空跑 → 门2 → 按门2重打包 → 门1空跑 →
（`--write`）落库 + 门3按行序复核 → 提及轨迹队列（`--crossref`）→（`--fetch`）开放
渠道下载 + 人工队列。**没有 `--write` 就一行都不写**，默认 dry；两个抓取器现在认
`SI_QUEUE` 环境变量，不再往仓库里那份固定队列文件上动手脚（此前驱动脚本靠临时搬文件
来换队列，那种 hack 本身就是可复现性的漏洞）。skill
`skills/cof-provenance-hunt/` 记的是判定规则而不是命令：产物角色语法、四条句子级否
决、队列要活下来的检查、引用轨迹的第一作者规则、老摘要匹配器的两个坑（相对 cwd 的
IO、配额跳过的源**不**记 `tried`）。H 段生产者登记 **11 → 12**（提及队列只走
`textindex.texts()`），三段 verdict 全 true。

## V3.7m (2026-10-29) "所有的改动、代码都要变成工具"：四个测量脚本从临时片段升级为仓库工具

用户在这轮结束时定下的纪律是：**一次性的测量片段不算交付**——凡是用来得出一个数字的
代码，必须以工具的形式进仓库，并且被下一次运行自动调用。这一轮的四个片段因此全部
固化，另外两处"只打印不判定"的地方改成了会失败。

**① 四个新工具（`scripts/audit/`，本机同名 twin）。**

| 工具 | 它替掉了什么 | 它断言什么 |
|---|---|---|
| `scan_diff.py` | 上一轮那句"1128→1134 但 detail 没变"是手比的 | 两份扫描报告逐行比记录（只忽略 `at`），打印动了的计数器、进/出/变的行、只有新报告引用的文档，最后一行 `verdict_gain: no - the batch changed no row record`。下载没收获是可以的，但必须被量出来 |
| `parity_compare.py` | 此前 clone 与本机两张表并排贴在文档里，靠人眼看差异 | 自动识别是哪道守卫的报告，只比**承载判定**的字段；clone 少持有工作副本的计数器单独列为"有理由的差额"并写明原因，而 `verified_rows`/`verbatim_found`/缓存语料 813-703-494/三段 verdict 必须相等。不一致退出 1 |
| `spotcheck_rows.py` | 每次写库后临时 import `verify_evidence` 手搓的读回 | 按行读回：每行自己声明的 `paper_evidence.text_file` 由校验器**自己的**解析器打开，引文必须仍在其中逐字命中。彩排里故意没写的行算 `unwritten`，不算失败 |
| `index_ls.py` | "这个 DOI 到底有几份缓存"以前靠 `ls` 猜 | 只走 `textindex`，列出文本/文档与大小，标出 0 字节缓存（纯图 SI 卷解析出来就是空文件，留着就像证据），并核对 `__SI-n` 分卷有没有对应缓存 |

**② 驱动脚本把自己补完。** `nodoi_hunt.py --fetch` 现在不止下载：下载之后接
10 落地改名 → 11 `extract_new.py --write` → 12 重扫 + `scan_diff.py`。也就是**同一
条命令必须回答"这批下载买到了什么"**，而不是把答案留给下一个临时脚本。

**③ 复现从"打印表格"变成"会失败"。** `clone_parity.sh` 先在 clone 里跑两道守卫、
把报告同时拷回 `data/audit_<date>/*_clone_test.json` 和本机 `数据文件/`（避免一份两
个批次前的旧 clone 报告继续误导表格），再在**本机**跑同样两道，然后把两对报告交给
`parity_compare.py`；任何一步判定不一致，脚本以非零退出。以前它只是把两张表印出来。

**④ 新工具也要登记，否则等于没接进工作流。** `naming_regression.py` 的 PRODUCERS
加了 `index_ls.py`（走 `textindex.texts`）与 `spotcheck_rows.py`（走
`verify_evidence.named_text`）——读回的工具和写的工具一样要在 H 段被证明，
生产者登记 **12 → 14**，`cache_name_derives` **1749**，0 处不匹配、4 个坏拼法全拒，
三段 verdict 全 true（`数据文件/_naming_regression_20261029_tools.json`）。

**⑤ 补跑一整轮的实测值（`--date 20261029d`，全程未写库）。** 12 步、0 失败；提及队
列 472 行 / 243 个提及 DOI / **on disk 246 → 252**（上轮落地的 6 份现在被算作已持有）
/ 要下 22，其中开放渠道只剩 1 个（`10.1016/j.desal.2020.114312`，Elsevier 对它仍是
`no mmc found`）、21 个付费前缀进人工队列。门1空跑 accepted=3/rejected=0，仍只是彩
排。步骤 10–12 量到的是：落地改名 0 个、抽取 0 份（165 份早已缓存）、重扫后
`counters that moved: 0`、`verdict_gain: no`——**这批什么都没买到，而且这个"没买到"
是工具测出来的**。`_nodoi_scan_diff_20261029d.txt` 与两份扫描报告一起进仓库。

## V3.7n (2026-10-29) 证据耐久化：引文逐字命中，不等于别人能打开那个文件

V3.7m 之后所有校验都在问"引文在不在那个文本文件里"，没有一问是"**只拿到仓库的人能不能
打开那个文件**"。把这问题写成 `repo_lint.py`，第一次跑就红了：3 行已写库的数据——
2475 `COF-Bmim`、2476 `COF-MC4trim`、2477 `COF-AC4trim`（都是
`10.1016/j.cej.2024.150913`）——的 `paper_evidence.text_file` 指向
`10.1016_j.cej.2024.150913__SI__docx.txt`，而这份缓存只在本机 `工作_si_main/` 里，
`_repo` 里根本没有。**门1 在本机通过、在别人那里是"文件不存在"**，这正是 clone 复现
该抓的缺陷，却处在复现脚本的盲区里：clone 只报告它找到的东西，没人告诉它某行引用了一
个它从未持有过的路径。

**① 三个新工具，各管一个动词。**

| 工具 | 问的问题 | 实测 |
|---|---|---|
| `repo_lint.py` | 证据是"在"还是"耐久"？ | 三种状态分开数：`_repo` 里未跟踪 / **已写行引用但仓库没有的缓存（唯一硬失败）** / 只有本机副本的产物，另加"未推送提交数"和空缓存普查。`--strict` 让"在而不耐久"退出 1 |
| `repo_land.py` | 怎么修？ | 只补缺、绝不覆盖索引已跟踪的同名文件；文件名一律交给 `cofnames.parse_name`；文本缓存作为普通 git 对象落 `si_text|paper_text/working_backlog_<date>`，文档必须 `--documents`（那会走 LFS，是存储决策不是修复）；每份拷完比 sha256，不一致就删目标并计失败。实测：计划 143 份 / 3,664,192 B，`--apply` → `landed 143 / skipped 0 / failed 0`，其中 134 份进 `si_text/working_backlog_20261029/`、9 份进 `paper_text/…` |
| `retire_caches.py` | 删除怎么留痕？ | 空缓存比没有更糟（索引算它一份、看着像证据）。任何被行引用的名字拒绝退役（本轮 `cited by a row: 0`）；`_cache_retirements_<date>.json` 记路径/字节/sha256；对"只 staged 在索引、HEAD 里没有"的文件改用 `git rm --cached` 再落盘删除，而不是 `-f` 硬来。本轮退役 2 个名字 / 3 个路径（扫描版 `10.1002/smll.202070042`，mu 与 layout 两次抽取都是空） |

**② 删除进了 B 段的账本。** 手写 `rm` 曾把 `verdict_rename_neutral` 弄红——理由对（文
件确实没了）、故事错（没有任何记录）。现在 `naming_regression.py` 的 B 段读退役清单，
把"没了"分成三种：被后续改名清单接走（`moved_on_by_a_later_manifest: 392`）、被退役清
单记录（新增 `retired_by_a_manifest: 3`）、以及真正的失踪（`missing_new: []`）。于是
`repo_new_targets_present: 2610`、`working_entries_absent_here: 0`、
`nothing_deleted: true` 三格同时成立，守卫既不放行静默删除，也不因一次留了痕的退役误报。

**③ 复现脚本多了一道前门。** `clone_parity.sh` 的步骤 0 现在是
`repo_lint.py --strict`；因为整脚本 `set -euo pipefail`，某行引用了仓库没有的文件时，
harness 在 clone 之前就直接失败，而不是等 clone 报告一张"少了几份缓存"的表。

**④ 生产者登记 14 → 17**（`repo_lint.py`/`repo_land.py`/`retire_caches.py` 都走
`textindex.all_paths()`——新增的公开枚举，它们数的就是"索引的读者能读到的东西"）；
`cache_name_derives` 1749、0 不匹配、4 个坏拼法全拒，三段 verdict 全 true
（`data/audit_20261029/_naming_regression_20261029_retire.json`）。

**⑤ 修复没有动摇任何判定**：verified **781** / verbatim **350** / partial **7**，
`rows_storing_text_file / found_in_that_file` **194 / 194**，78 行读回
`verdict_spotcheck: pass`。`repo_lint --strict` 终局：跟踪 4084 个文件、`_repo` 内未
跟踪 0、脏工作树 0、引用缺失 0、本机独有缓存 0、<8 字节缓存 0、
`verdict_durable: yes`。仍本机独有的是 **27 份文档（约 113,683,179 B）**——它们的文本
已进仓库、没有任何行指向空路径，所以记在"诚实地还不能复现"里，要不要走 LFS 由人决定。
另外修了一处自身的谎报：`repo_lint.py` 最初按行数解释 `git rev-list --count`，把"2 个
提交未推送"报成 1；现在解析那个整数并标注 `-1 = 远端引用缺失`。

## V3.7o (2026-10-29) 浏览器这一半：`~/Downloads` 变成可审的记录，切割器学会三种"造出"

开放渠道在这一轮买到了 0/38。剩下的 SI 只能从用户本人已登录的浏览器里拿，而浏览器落下
来的文件名是出版社的（`ja9b00543_si_001.pdf`、`2019_07_vitaku_chemrxiv_si.pdf`、
`17104a58-….tmp`），既没有 DOI 也没有 kind，有时连后缀都不对。**这一轮把"浏览器那一半"
做成了一个工具**，`工作_si_main/browser_intake.py`，并把它的每一个拒绝理由都写成代码。

**① 318 条浏览器队列：307 已到手 / 6 页面上没有 SI / 5 仍需登录。** 本轮装进语料 11 份
SI（ACS 3、RSC 3、ChemRxiv 4、Chem. Eur. J. 1），撤回 3 份（1 份是下载途中的半截文件，
2 份是与既有 `__main` 字节相同的重复件），另记 7 个 DOI "出版方页面上没有可下的 SI"。
`reconcile_si.py` 的队列随之到 **body+SI 322 / SI only 100 / body only 36 / neither 4**，
**有 SI 覆盖的行 741 / 806**（上一批 736）。

**② 每个保证都是从一次错误里长出来的。**

| 错误（2026-10-29） | 现在的规则 |
|---|---|
| ChemRxiv SI 下载到 14.9/15.4 MB 时被当成完整文件装走，116 页、页树损坏 | `still_writing()`（2 秒内大小不变）+ `looks_truncated()`（末尾 4 KB 内无 `%%EOF`）+ 拷完再比一次大小；三者任一触发即拒绝 |
| 第一次 claim 写回时只写 `{'claims': …}`，两条"没有 SI"的判定被抹掉 | 账本始终整份读、整份写；`claims` / `checked` / `retracted` 三段共存于 `_browser_intake_<date>.json` |
| 12 个 ACS DOI 因水印多出约 4 KB 被判成"NEW" | `--reconcile` 分四类：DUP（同字节）/ HELD（已有该 DOI+kind，字节不同）/ NEW / UNNAMED（出版社文件名，仅限时间窗） |
| 一条 `--absent --evidence` 把 A 刊的理由记到了 B 的 DOI 下 | `--evidence` 可重复、按位配对，数量不符直接拒绝；已有条目理由不同则记为 `corrected` |
| Chrome 把 `*.tmp` 在下载完成瞬间改成服务器文件名，账本里留下一个不存在的路径 | `settled_name()` 按 sha256+字节数找回真正落地的名字，优先非 `.tmp` |
| 两次 Science SI 下完发现 `papers/` 里已有**字节相同**的 `__main.pdf` | 撤回新装件 + 用 `relabel_si.py` 改标，而不是留两份 |

**③ Science 的 SI 标题骗过了两条规则。** 那两个 `__main.pdf` 的第一页写着
`Supporting Online Material for <title>` / `Supplementary Materials for <title>`，前面还
隔着两条 `www.sciencemag.org/...` URL。锚定在 0 字符、只读 120 字符的旧规则看不见它，于是
正文/SI 标签一直没被纠正。`normalize_names.header_kind()` 现在读 400 字符并认识 Science
的两种写法（要求 `for <title>` 尾巴，正文里提一句不算），`relabel_si.py` 与
`check_kind_guard.py` 都改成调它、不再各留一份正则。实测：**2 个 DOI、8 个文件改名、
1 行 `pdf-body → pdf-si`**（行 1726，按行序 diff 只有 `paper_source` / `paper_evidence` /
`audit_notes` 三格变动），回归 I 段 `dois_with_a_conflict: 0`。

**④ 切割器学会了三种"造出"，并且不再挑最长的缓存。** `cut_si_jobs.py` 原本只认
`Synthesis of X.` 标题和 `to give / yielded` 一类造出动词，于是一批真合成段被判成"只是
原料"：镜像被动（`TpPa-Gly was synthesized by suspending …`）、裸标题
（`TPB-TP-COF (1): A Pyrex tube …`）、名字单独成句而下一句才是程序
（`T-COF 3.` / `In a 20-cm-long Pyrex glass tube …`）。这三种都补上，且都要求名字处在
主语/标题位置、中间几乎不隔东西。同时把"取最长缓存"改成**按索引优先级取第一份能造出材料的
缓存**（`mu` > `docx` > `layout`）：`10.1021/jacs.9b06219` 最长的 `layout` 双栏串读成
"…backbone of g-C18N3-COF leads to higher efficiency"，而同一篇的 `mu` 里有
"the target COF g-C18N3-COF was prepared by the reaction of TMTA"。列串行不是更多证据。
顺带修掉 `kinds = sorted({k for _m in mentions for k in m[3]})` 里那个未定义的 `m`
（走到拒绝分支必抛 NameError），本轮 7 行"工具崩溃不可判"重测为 **6 条真段落 + 1 条真拒绝**。

**⑤ 无引文的 403 行：可写队列 22 行 / 13 DOI → 26 行 / 17 DOI。** 门1 干跑
`accepted=26 rejected=0`，门2 `verified 17/17`（其中 `10.1021/jacs.9b13824` 只靠 Crossref
标题对上，单列）。剩下 152 行有引文但不够 auto（conflict 67 / review 64 / defer 4 / fix 3
等）、225 行该 DOI 缓存里确实没有合成段（70 DOI）、4 行无文本（1 DOI）。**26 行已备好但
未写库**——写库要单独确认。

**⑥ 复核口径未变。** `naming_regression.py`：生产者登记 **20/20** 走命名模块，
`verdict_rename_neutral / verdict_writer_contract / verdict_intake_registered` 三真；
`verify_evidence.py`：verified **781** 行、verbatim **350**、partial **7**、
`text_file` 读数 **195/195**，其中 `pdf-si` 185 行。

**⑦ 机器上的库和仓库里的库，差一行也要能查出来。** 写库只改 `数据文件/`，
而 clone 复核读的是 `data/cof_data_smiles_dois.json`；两者一旦不等，`clone_parity.sh`
就是在拿克隆去核它没有的行。新增 `repo_land.py --db`：按**行序**比两份库、打印动了哪几格
（本轮 2954 行里 1 行、`paper_source`/`paper_evidence`/`audit_notes` 各 1），
行数不一致直接拒绝复制，`--apply` 后重算 sha 才算落地（本轮 `28ee52ab…` 一致）。
技能表、`REPRODUCING.md` 第 6 步都已写进这条命令。

**⑧ 清单也要落地，不然克隆会把改名读成删除。** B 段靠 `_relabels_*` /
`_reattribute_*` 解释"这个名字去哪了"，Science 改名把 `数据文件/_relabels_20261029.json`
写成了同名新内容，仓库里那份还是早上 09:26 的旧批次——克隆因此自报
`nothing_deleted: False`、`repo_new_targets_present 2604/2610`，`verdict_rename_neutral`
变成 False。`repo_land.py --manifests` 把仓库缺的清单落进 `data/audit_<date>/`，同名不同字节
时加 `__<sha8>` 后缀（两份账都留着）。落地后克隆复现 **pass**：
`verdict_rename_neutral true vs true`、`repo_new_targets_present 2610 vs 2610`、
verify_evidence 781/350/7 与 `text_file` 195/195 两侧逐字相同。
同时修了 `parity_compare.py` 拿 `get(local, (k, k))` 读顶层三个布尔值的缺陷——两边都返回
None，于是最该复现的那条结论一直显示 EQUAL。

**⑨ 晶体学文件按 SI 的一部分落地：`<doi>__SI-<n>.cif`。** 新工具
`工作_si_main/cif_fetch.py`：盘上已持有的 CIF/FCF 是 **2 个 DOI、11 个文件**
（`10.1021/jacs.9b03463` 5 个、`10.1038/nchem.2444` 6 个）；正文/SI 文本里印了
`CCDC <号>` 的 **29 个 DOI、35 个号**，这 29 个一个 CIF 都没有，队列写在
`数据文件/_cif_queue_20261030.json`。三条来路按顺序：SI 压缩包里的成员（`--from-zip`
直接展开、逐个 sha 校验，Rv 侧包内没有 CIF 的会如实报 0）、出版社 SI 文件列表（ACS 把结构
单列成 `*_si_002.cif`，页面有 Cloudflare，属浏览器这一半）、CCDC Access Structures
（按沉积号检索，**要人打验证码**——本管线既不代打也不重试，页面自己显示剩余 5 次）。
part 号按 DOI 整体编号：`__SI-1.zip` 已存在时新 CIF 从 2 开始，避免覆盖。命名走
`cofnames.build` + `assert_canonical`，生产者登记 21/21，三个结论仍为真。

**⑩ SI 不再按下载批次存放，论文文件夹里同一篇文章只留一份。** 新工具
`工作_si_main/si_flatten.py`：`si/` 原本一次下载一个批次文件夹（`20261022/`、
`20261027b/`、`acs_20261028/`），而之后要问的永远是"这个 DOI 我们持有什么"。
`--apply` 用 **git mv 移动 600 个文件**（`si/**` 全是 LFS 过滤，`os.rename` 会被 git
读成删除+新增、重传 blob 并丢掉改名历史），第一遍有 174 个移动因目标 DOI 文件夹尚不存在
而失败，第二遍补完，`merge_day` 把两遍折进同一份清单而不是互相覆盖。现在货架是
**437 个平铺文件 + 74 个 DOI 文件夹 + `_intake_notes/20261027b/`**（4 个名字和文件夹
都不带 DOI 的散件——不给它编一个 DOI）。名字里带 DOI 才认名字：`parse_name` 会把
`harvest.json` 读成 DOI "harvest"，`looks_like_doi` 挡掉后由文件夹承担。拍平前后索引
逐项相同：**824 DOI / 701 正文 / 507 SI / 5199 路径**，冲突 0。

清理走 `工作_si_main/corpus_cleanup.py`，按用户给的三类判：**已存的删、检验失败的删、
不确定和没检验的留着**。扫 6 个文件夹 **5175 个文件**，其中 **4462 个**与仓库里同尺寸的
受版本控制文件逐个重算 sha256 对比，计划删 **4422 个 / 7.86 GB**。最终站得住的是
**1905 个 / 2656.2 MB**，差额就是下面这次事故。留下 **742 个 / 2815.7 MB**：723 个
`not_stored_not_failed`（另一个课题的逆合成语料，以及 `归档_分工B_1022/pdf` 里 138 份
既不在仓库也没登记进 `textindex.FOLDERS` 的 COF PDF——那是待落地，不是待删除），19 个
`below_10000_bytes__sole_copy`（下载失败的占位 zip，但仍是唯一一份，得有人认领）。

**🔴 事故：`论文文件/papers` 和 `代码_数据获取/papers` 是通向 `_repo/cof-smiles-cleaner/papers`
的链接，Windows 的 reparse point `os.path.islink` 不报，递归遍历于是走进仓库、把 1264 份
受版本控制的 PDF 当成本地重复件读了两遍**——4422 个计划删除里有 2528 个是仓库自己的文件。
前 1264 个真被删掉，后 1264 个以 WinError 2 失败（文件已经没了），唯一说出真相的是
`git -C _repo status --short` 的 1264 个 `D`。`git restore -- cof-smiles-cleaner/papers`
全部找回（仓库干净、1265 条目、3158 个对照件复核在场、LFS 指针 0），随后 `--correct`
把每一条记录的删除重新对盘重算 sha256，1264 条移进 `not_deleted`，标
`back_because: present_again`、`sha256_matches_record: true`——删除不可逆，能修的只有账。
工具本身加了三道守卫：`off_limits()` 对每个候选先解 realpath，出项目或进 `_repo` 一律拒绝；
遍历改成显式栈、遇到这类文件夹剪枝并**报出来**（`links_skipped: 2`）；`os.path.samefile`
不让一个文件成为自己的孪生。

**⑪ 本地独有的最后 11 份 SI 落地，落地口径跟着货架改。** `repo_lint.py --strict` 点名
**11 份只存在于本机的文档**（73.1 MB，Elsevier / ACS / RSC / Wiley / chemRxiv 的 SI），
克隆读不到就等于证据不可复核。`repo_land.py --documents` 把它们落到平铺货架上——本轮之前
它会落进 `si/<date>/`，正好把 ⑩ 刚拆掉的批次文件夹重新搭起来，所以槽位改由
`si_flatten.landing_target` 决定（同一篇有两件时仍然进自己的文件夹，即使两件都还没落盘）。
仓库有了逐字节相同的副本后，`corpus_cleanup.py` 第二遍把这 11 份本地原件按 `stored_in_repo`
删掉：本地独有文档 **11 → 0**，受版本控制文件 **4119 → 4130**，索引一格没动
（**824 / 701 / 507 / 3318 路径**，11 份仓库副本换掉 11 份本地副本）。同时
`--manifests` 的家族从 3 个扩到 8 个（`_si_flatten_`、`_corpus_cleanup_`、
`_naming_regression_`、`_evidence_verify_`、`_cif_queue_`），并新增 `REPORT_PATS`
把 `_parity_*.txt` / `_repo_lint*.txt` 一起落进 `data/audit_<date>/`——REPRODUCING 按名字
引用的结论，不能只躺在产生它的那台机器上；`*_local_parity.json` 明确跳过，它是每次跑都会变
的比较输入，落进去只会堆快照。`clone_parity.sh` 的 `OUT_DIR` 改成按当天日期，重测不再覆盖
上一轮表格引用的那对报告。

结论一个没动：`naming_regression.py` 退出码 0、三个结论全真，`deleted_by_cleanup: 1396`、
`repo_new_targets_present: 2610`、`nothing_deleted: true`；B 段为此加了一个证人——被当成
仓库副本的重复件删掉后，那个缓存确实不在盘上了，`collision_where()` 现在把
`working_tree` / `repo_after_cleanup` / `nowhere` 分开，剩下的唯一冲突是
`10.1038_nchem.2444__SI-2__layout.txt`，其 sha256 `fee387c9…` 活在
`si_text/working_backlog_20261029/`。`verify_evidence.py` 仍是 **781 行 / 350 逐字 / 7 部分**、
`text_file` **195/195**、命中 **si 193 / body 157**、无引文 DOI **111（其中 110 有缓存文本）**，
与清理前逐项相同——删掉重复件改的是证据放在哪，不是证据说了什么。`clone_parity.sh`
两次 `verdict_parity: pass`，只有可豁免的两行：克隆 3312 路径对本机 3318、克隆没有
`工作_si_main` 所以 `working_entries_absent_here` 0 对 5。

**⑫ 两个堆垃圾的地方：下载文件夹和项目根目录，都变成可审计的货架。** 用户点名的是
`_tmp_audit120.txt` 这类散落文件不该躺在 COF 主目录，以及 `~/Downloads` 里堆着大量
SI 和正文 PDF。两个新工具，都不自己造名字：

`downloads_triage.py` 扫下载文件夹里**每一个**文件，补上 `browser_intake.py --reconcile`
看不见的两类——CIF（魔数是 `data_`，不在 `%PDF`/`PK`/OLE 表里）和浏览器没给扩展名的
文件（权限失败时存下来的就是文章页）。90 个文件的判词：`dup_identical` 48 /
165.5 MB、`held_other_bytes` 13 / 36.9 MB、`not_a_document` 9 / 2.4 MB、
`container_stored` 1、`broken_transfer` 1，合计**可退役 72 个 / 217.9 MB**；留下
**17 个 / 2197.6 MB**（另一个项目的两个 1.23 GB 压缩包、7 个安装包、用户自己的稿件与
投稿信、发票、`desktop.ini`）。"已存"只对**受版本控制的**副本成立——工作目录里的
同名副本是 `dup_local_only`，得等 `repo_land.py` 提交之后才算数。它自己不安装任何东西，
只把命令打印出来交给 `browser_intake.py` / `cif_fetch.py`，因为造名字的是那两个。

`held_other_bytes` 要三个一致，不是一个：同 DOI、同 kind、同**形态**（CIF 不能被 SI PDF
"解释掉"——这条是补上的，之前两个孤儿晶体结构 `am0c04957_si_001/002.pdf` 被判成
重复件、差值 −2,281,140 B 还被打印成"出版社下载水印"），以及**页数一致**（页数不同
就是另一篇文档，不是水印）。`cif_fetch.py` 因此多了 `--from-file`：按字节判形态，
`.pdf` 的名字不构成证据，两份 ACS 晶体结构落成
`10.1021_acsami.0c04957__SI-1.cif` / `__SI-2.cif`（12,848 B / 12,854 B），
`repo_lint.py` 点名为本地独有后经 `repo_land.py --documents` 落进
`si/10.1021_acsami.0c04957/`。

`scratch_sweep.py` 清根目录：273 个散落文件 + 7 个临时文件夹，六种判词
（`keep_never` / `cited` / `trace` / `deliverable` / `accidental` / `archive`）。
`cited` 是**整词**匹配数据库 `paper_evidence` 里的名字或仓库受控 `.py/.md/.sh`，
三个字符以下的名字一律不判——子串匹配曾经把 `t.txt` 说成被 `layout.txt` 引用、
把 `cd` 说成被散文引用。`verification_traces_full_v2/`（419 文件）和
`verification_traces_match/`（248 文件）是 `agents/verify_pipeline.md` 让人手工翻的
审计痕迹，归到 `报告与日志/` 而不是删掉。结果：**归档 275 项 / 删除 4 个**
（`cd`、`grep`、`idx60_tmp.txt`、`审计ai.pptx.downloading`，全部 0 字节），
根目录只剩项目自己的文件夹。它证明自己没动语料靠的是测量而不是承诺：
`textindex.summary()` 前后必须逐项相同，本轮 **824 / 701 / 507 / 3322 路径**
一格没动，否则说明归档掉了索引读得到的文件。

🔴 本轮暴露的一个工具级事故，已经变成工具的一个模式：`downloads_triage.py --apply`
第一遍跑到 `.crdownload` 那行崩在 `KeyError: 'sha256'`（`broken_transfer` 在 sweep
里先分类、后哈希），**71 个文件已经删掉而清单还没写**。删掉的字节无法回来，但账可以
重建：dry run 总会写 `_plan.json`，拿它对着文件夹现状一比就能分清"删了"和"还在"，
于是 `--recover <plan.json>` 成了工具的一个模式（重建出 71 项 / 209.5 MB + 1 项移动，
并把那一行没跑到的记成 `failed`），第二遍补删最后一个、`merge_day` 折成同一天的账，
最终 `数据文件/_downloads_triage_20261030.json` = **72 项 / 217.9 MB / 2 遍 /
failed 0**，`verdict_downloads: yes`。两个工具的清单现在都是**每改一次就落盘**，
不再攒到最后一起写。

`extras_name()` 原来是 `'%s_checkcif_report__SI.pdf' % stem`——手写语料名，正是
`naming_regression.py` H 段要抓的形状；改成 `C.build` + `assert_canonical`，
推不出 DOI 时返回空串并记 `failed`，不再编一个 `unknown_doi__SI.pdf`。
两个新工具登记进 PRODUCERS（`downloads_triage.py`: `C.build`，
`scratch_sweep.py`: `T.summary`），受版本控制的生产者 **21 → 23**；
`repo_land.py` 的 `MANIFEST_PATS` 加上 `_downloads_triage_*.json` /
`_scratch_sweep_*.json`，两份清单不再只躺在做这件事的那台机器上。

结论：`naming_regression.py` 三个结论全真（23 个脚本全部走 cofnames/textindex，
手写缓存名 0，`cache_name` 反推 1222 例 0 失配，J 段 `all_registered: True`）；
`verify_evidence.py` 仍是 **781 行 / 350 逐字 / 7 部分**、`text_file` **195/195**、
命中 **si 193 / body 157**、无引文 DOI **111（110 有缓存文本）**——清垃圾改的是
文件放在哪，不是证据说了什么。

🔴 仍未处理、需要用户裁决的一项：`wechat-wiley-chem.pdf`（189,436 B，WileyChem 微信
二维码宣传页）被当成两篇论文的正文提交进了仓库——
`papers/10.1002_asia.202400753__main.pdf` 和 `papers/10.1002_cctc.201500926__main.pdf`，
并各带一份只含宣传页文字的缓存（`__main__mu.txt` 979 B、`__main__layout.txt` 1247 B）。
库里有 **10 行**挂在这两个 DOI 上（TAPB-DMTP-COF 5 行 `match=abstract source=epmc`、
COF-300 5 行 `match=title source=crossref`），全部 `paper_status: None`、
`quote=False`、`text_file=None`——**没有任何已写入的证据依赖这份宣传页**，但
"这个 DOI 的正文我们有没有"现在被一张二维码回答成了"有"。两个 DOI 各自另有真 SI
（`si/…__SI-1.pdf` 865,577 B 与 1,211,441 B，带 `si_text/20261027b/…__SI-1__mu.txt`）。
撤掉仓库里的文档是用户的决定，本轮没有动它。

## V3.7p (2026-10-30) 撤掉冒充正文的宣传页、补上两行 SI 证据，以及"改一次匹配器就得量一次"

上一轮末尾挂着的那颗 🔴 已经处理：`wechat-wiley-chem.pdf`（189,436 B，sha256
`3479a623…`，WileyChem 微信二维码宣传页）不只在两个 DOI 名下，而是被当成
**13 个 DOI** 的 `__main.pdf` 提交进了仓库，共 36 行挂在上面。用户批准后走
`retire_caches.py --name` 带清单撤除，而不是 `rm`——`naming_regression.py` B 段
把"名字没了"分成搬家／退役／失踪三种，直接删会让守卫判成失踪。三份清单
（`091110` 6 项、`091425` 34 项、`091930` 34 项，后一份是加阳性对照后重跑）合起来
**39 个不同条目**，仓库里 **40 个删除**——差的那一个是同一 basename 被两个路径各
跟踪一次（`papers/` 与 `paper_text/1022_batch/`）。13 个 DOI 全部以
`need_body=True` 重新进抓取队列，`gap_survey.py` 现在把它们报成 `no_main`，
"这个 DOI 的正文我们有没有"不再由一张二维码回答。

第二件事：`10.1021_acsami.0c04957` 的 SI 规范化（`…__10_1021_acsami_0c04957_SI.pdf`
→ `…__SI.pdf`，`git mv` 保留 LFS 指针），`extract_new.py --write` 出
`__SI__mu.txt`（31,140 B），库里 **2875（COF-TpU）/ 2876（COF-TpTU）** 两行的
`paper_evidence: None` 补上，三道门全过：门 2 `verified=1`（判据
`acs-download-watermark`，不需要 Crossref），门 1 `accepted=2 rejected=0
coverage=1.0`，门 3 `2954 → 2954 行、改动行号恰好 [2875, 2876]、字段
{paper_evidence 2, paper_source 2, audit_notes 1}、替换已有 DOI 0`。2876 的配方是
"similar procedure to COF-TpU … except that"，所以它带的是一条**自动**写进
`audit_notes` 的说明：逐字记录的只有差异项与产率，温度时间继承自被引用的材料。
这是规则不是手改，因为每一行这种情况都需要同一条。

🔴 为了把这两行做对，`audit_body_candidates.py` 里挖出三个真缺陷，全都不是这两行
独有的：

1. **第二路锚点与切片不一致**：`block = section_block(text, m.start())` 而锚点是
   `m.start() - h`、引文从 `h` 起。名称守卫读的**不是**将要被引用的那段文字，
   2876 因此拿到了 COF-TpU 的配方。改成从 `h` 切。
2. **`focused_start` 对 ACS SI 返回 0**：guest 下载水印里没有 `. `，`rfind('. ')`
   找不到句界，水印成了证据的头几个字。加 `HEAD_AFTER` 标题边界兜底。
3. **第三路数值配对窗不回拉到名称**：水印夹在名称与数值之间时同样会当上引文开头。

水印这件事有三个工具各写了一遍正则，于是合成一处：`BANNER` 定义在
`audit_body_candidates.py`，`cut_si_jobs.py` 与 `noquote_jobs.py` 都 import 它。
`cut_si_jobs.py` 原来 `PRODUCT_HEAD.match(sent)` 锚在 `^\s*`，ACS 把水印和标题
粘成同一"句"，结果 **2875 被判成"只是提及、没有造出"而 2876 通过**——与真相相反。
新增 `head_span()`：从水印之后找标题，再从**标题**往后找句号（水印自己带句号）。
另加 `DEFER_INTERNAL`（同文档内部互引，可核，不同于 `DEFER` 指向别的论文）：
命中而没有任何数值时判 `review` 而不是 `conflict`，并带上面那条自动说明。

改匹配器是对整个行集合的一次断言，所以本轮把"量一下"变成工具：
**`matcher_diff.py`**。同一批 403 行前后对比 —— **17 行升 / 5 行降 / 381 行不变，
9 行新拿到引文 / 1 行丢掉，`auto` 36 → 39**，`verdict_matcher_delta_explained: yes`
（任何降级或丢引文都判 fail，只能报告不能吸收）。5 个降级逐条看过，全是诚实性
收益，最有教益的是 2868/2869（NUS-14/15）：旧的 `time` 命中来自 "41 mg h-1"，
那是**同一句里另一个材料 COF-LZU1** 的产率，新的 `binds_ok` after-side 分支正确
拒掉了它。丢的那一条（2795 COF-JLU23）是三个 COF 共用的一句 Results 讨论、前面
还压着期刊页眉。

第一次跑 `matcher_diff` 的结果是废的（`cache set changed: 399`、`matcher-only
moves: 0`），根因是 `n_caches_tried` 数的是**路径**不是**文档**，而这暴露了一个
真的语料级 bug：`textindex.FOLDERS` 同时列了 `paper_text` 和它的子目录
`paper_text/1022_batch`，`_walk` 会递归，于是 1022_batch 的每个文件被索引进两次、
两条路径**字节相同**，`T.texts()` 把它同时当 rank 0 和 rank 1 返回，无端触发
`not_best_cache`。`build()` 改成按 realpath 去重（`papers/`、`论文文件/papers`、
`代码_数据获取/papers` 是同一目录的三个 reparse point，`os.path.islink` 在 Windows
上不报），索引 **3281 → 3110 条**（main 1981 → 1811，SI 1300 → 1299）；
`cache_set()` 改成按 basename 比。

同一轮还挖出 **`verify_job_doi_identity.py` 从来就跑不起来**：`OUT` 是模块级全局，
但 `main()` 里对它赋值使它成为整个函数的局部变量，不带 `--out` 就在最后写文件那行
`UnboundLocalError`。门 2 一直只在给了 `--out` 时可用。改成局部 `out`。
（我自己第一遍还用了不存在的 `--jobs` 旗标——它读环境变量 `AUDIT_JOBS`，
于是那次静默地给另一个文件打了分。）

新增 **`mirror_scripts.py`**：`clone_parity.sh` 把仓库拷**进**工作目录，所以奇偶
报告是用已提交的代码算的；反方向一直靠人搬，正是 `repo_lint.py` 要抓的那类错误。
默认只报告，`--apply` 才写，拷完比字节，仓库独有的脚本只报告不删。本轮
**12 个脚本落地，`verdict_mirror_in_sync: yes`**。
`repo_land.py` 加 `--artefacts`：`MANIFEST_PATS` 是按"哪个守卫会读它"逐族登记的，
每加一个新工具就得加一条——又是人搬。`--artefacts` 改成按日期收
`数据文件/_*<date>*`，一天的报告就是一个 `data/audit_<date>/` 文件夹，沿用同一套
不覆盖规则和 `__<sha8>` 后缀（本轮 `_evidence_verify_20261030__4e0dec6a.json` 就是
这么落在早上那份旁边的）。

新增 **`gap_survey.py`** 回答"还有没有数据没有对应论文，或者论文没下载的"：
2954 行 / 1360 行有 DOI（623 个不同 DOI）/ 1594 行完全没有；缺口
**`no_document` 57 个 DOI（173 行）、`no_main` 151（390）、`no_si` 89（179）、
`no_text` 0、`covered` 326（618）**；要抓的 **297 个 DOI / 742 行**，其中
**开放通道 50**（Elsevier 29、Nature/Springer 12、MDPI 7、Springer 2，工具可以
无人值守跑）、**浏览器 247**（Wiley 147、RSC 40、ACS 39、ChemRxiv 5、AAAS 3、
bioRxiv 2 等，走用户自己登录的会话），另有 **6 个 DOI 已被浏览器记为"没有 SI"**、
不再问第四次。搁住行数最多的三个：`10.1021/prechem.3c00118` 16 行、
`10.1016/j.chempr.2023.03.026` 12 行、`10.1002/adma.202406256` 12 行。

结论：`naming_regression.py` 三个结论全真（24 个生产者脚本全部走
cofnames/textindex，手写缓存名 0，`cache_name` 反推 1209 例 0 失配，J 段
`all_registered: True`）；`verify_evidence.py` **781 行已验证 / 352 逐字 / 7 部分**、
`text_file` **197/197 打得开**、无引文行 **403 → 401**；`repo_lint.py --strict`
**4172 个受控文件、被引缓存不在仓库 0、`verdict_durable: yes`、EXIT 0**。

## V3.7q (2026-10-30) 归档文件夹不是垃圾堆：先落地后删除，以及"文件名里的 DOI 是不是这篇文档的 DOI"

用户要求清理 `归档_分工B_1022`、`归档_分工B_1022_1`、`工作_1022_1`、`工作_si_main`，
并把工具性文件整合进 git 不要分别放置。第一个发现是：**这批"归档"不能删**——
`归档_分工B_1022/pdf` 里 126 份正文中有一批是本机独有的，语料库里根本没有对应文档，
直接 `rm` 等于删掉 111 个 DOI 的唯一副本。所以唯一的"清理"顺序是**先落地、再删除**，
而这需要先回答一个之前所有门都没问过的问题。

**新工具 `intake_identity.py`（201 行）**：`normalize_names.py --dirs <文件夹> --as main`
断言文档的*种类*，`check_kind_guard.py` 拿同一 DOI 的另一边去争论种类，两者都不问更简单
也更致命的那句——**名字里的 DOI 是不是这份文档的 DOI**。它读文档自己印出来的前几页
（页眉、引用行、出版社封面页都算，一个不落），判据是**名字里的 DOI 要出现在文档自己
印出的那一组里**，五种判语 `self-agrees / name-wrong / unproven / not-a-doi / unreadable`。
150 份文档：**138 自我印证 / 1 名字错 / 11 不是 DOI**。名字错的那份就是
`10.1016_s1872.pdf`——页面上印的是另一篇的完整 DOI，名字是被截断的，这类文件以前会被
改名工具高高兴兴规范成 `10.1016_s1872__main.pdf`，从此语料库里多一个哪也解析不到的 DOI。
`looks_like_doi` 只看前缀，所以 `10.1002_adma._please.pdf`（出版社还没编号的接受稿，
第 1 页原文写着 `DOI: 10.1002/adma.((please add manuscript number))`）在它眼里完全
合法；`cofnames.py` 因此多了第二个谓词 **`plausible_doi()`**（带 `_DOI_JUNK` 拒绝
please／will／assign／to be filled 之类占位词），`looks_like_doi` 回答"像不像 DOI"，
`plausible_doi` 回答"是不是 DOI"，两件事不能再混。

🔴 **改名工具自己放的这道门**：`normalize_names.decide()` 现在同时要求
`DOI_STEM`（名字以 DOI 段开头）和 `plausible_doi`；更关键的是新增 **`gate_identity()`**，
在 intake 模式里对每一条计划改名调用 `intake_identity`，只有 `name-wrong` 才拦
（`unproven` 不拦——一个"因缺少证据而阻塞"的检查会把诚实的文件全冻住）。规则是
**import 不是复制**：两个拼写不同的同一问题一定会漂移，而漂移的表现形式是
"改名工具规范了它、检查工具刚拒绝落地它"。实测 **126 改名 / 11 保留 / 1 拦下**，
拦下那条带 `held_back_identity` 进清单。

**注册→落地→删除→反注册**四步，每一步都有清单：
`--quarantine` 把 12 份未确认文档（9 `nodoi_*` + 2 出版社空模板 + 1 名字错）搬进**同级**
`unresolved/`（索引的任何一次 walk 都不从那儿开始），因为把没核实的文档留在注册目录里
注册，等于让 `textindex` 拿文件夹的种类声明给它们挂假 DOI；然后
`normalize_names --apply`（清单 `_renames_20261030_B1022pdf.json`，`--undo` 可用）→
`extract_new.py` 出 **105 份缓存** → `repo_land.py --documents --date 20261030 --apply`
**210 件 / 418 MB**（PDF 走 LFS 路由）→ `corpus_cleanup.py --apply` 删 **105 份 / 释放
413.5 MB**、留 **21 份**（仓库 `papers/` 里有同名但**字节不同**的第二版，按"不确定先留着"
不硬删）。这 21 份只有在 `git add` 之后才看得见，因为 `corpus_cleanup` 读 `git ls-files`。

**注册本身也会造出鬼**：把 `归档_分工B_1022/pdf` 加进 `textindex.FOLDERS`、又把同样 126
份 PDF 落进仓库，索引从 3342 涨到 **3552**——realpath 去重只折叠 reparse point，折叠不了
"同一文档的两个真本"，于是每份文档同时是 rank 0 和 rank 1，正是上一轮 `noquote_evidence`
把正确证据判成 `not_best_cache` 的那个形状。清理完成后**反注册**归档架，索引回到
**3426 条路径**而 DOI／main／SI 计数不变（922 / 791 / 507）。`textindex.py` 留了注释：
这层架子只在落地期间在册，落地完成当天就反注册，原因正是上面这段双重索引。

**新工具 `workdir_sweep.py`（366 行）**回答"工作目录里的东西去哪儿"：六种判语
`corpus / kept / code / stored / land / bytecodes`，逐文件夹配置目标包，`repo_sizes()`
先按大小建索引再比摘要（几万个文件不可能逐个哈希），落地目的地
`<PKG>/<tag>/sweep_<date>/<相对路径>`、工具性文件进 `code_dir/<相对路径>`（用 relpath
不是 basename，否则两个子目录的同名文件会互相覆盖），每条改动**即时**刷清单，`--undo`
可用，且强制 `T.summary()` 前后相等——一趟把语料文件搬走的"清理"不算清理成功。
`inside_project()` 是 realpath 守卫，工具拒绝搬项目之外的任何东西。两轮结果：
第一轮 681 落地 / 1109 删除 / 0 失败，第二轮（两个归档夹，`--keep` 保住 `unresolved/`
和 `pdf/`）0 落地 / 101 删除，`verdict_workdir: yes` 两次、索引一字未动。
`工作_si_main` 的 66 个脚本本来就已镜像进 `scripts/audit/`；这轮把 git 里缺的 **8 个一次性
构建器**也按相对路径落进去，`__pycache__` 清掉，语料子目录（`text_body`、`text`、
含 2 份 CIF 的 `pdf`、`si`）一个没碰，`non_paper_extras` 的 5 份 CheckCIF 报告**归档**
而不是升上 `si/` 架子——沿用 2026-10-26 那条"报告不是 SI"的决定。

`repo_land.py` 为这轮加了 **`--evidence SRC=DEST`**（可重复，SRC 可以是文件夹也可以是
单个文件，永不覆盖，冲突要报告并让本轮 fail）和 `inside_project()`；顺手把三段重复的
`sync_reports` 收成一个 `sync_items(label, items, show, apply_)`。落地 8 个 spec、
**97 份**证据文件进 `work_1022/division_B{,_1}/`。`naming_regression.py` 的 PRODUCERS
登记了 `intake_identity.py`（写名字要过 `C.plausible_doi`）和 `workdir_sweep.py`
（删除要过 `T.summary`），生产者脚本 **25 个**全部在册。

安全侧顺带查了一次：落地的 `polyu_login.html` / `probe.html` 是 Elsevier IdP 的重定向页壳，
grep password／token／secret／email 无命中，可以进公开远端。机构凭据从来不写盘。

缺口重测（`gap_survey.py` → `_gap_survey_20261030b.txt`）：`no_document` **57 → 54**
（173 → 165 行）、`no_main` **151 → 147**（390 → 374）、`no_si` **89 → 91**（179 → 185）、
`covered` **326 → 331**（618 → 636），要抓 292 个 DOI（开放通道 50、浏览器 242、
已记"无 SI"6）。结论值得记下来：623 个被库引用的 DOI 里只有约 12 个和这批归档有关，
**剩下的缺口是真没抓到，不是放错架子**。

清理到最后还剩两样没人管的东西：空文件夹和备份。**`workdir_sweep.py --empty-dirs`**
把被搬空的壳也清掉（`归档_分工B_1022/traces/CN-COF-1` 这种"每个文件都已进 git"的目录），
`--swept <文件夹>` 限定作用域，因为 `工作_si_main` 里空着的脚手架目录可能正是某个驱动脚本
下一秒要写的地方——那 428 个壳不是垃圾。实测归档侧 **17 个空目录删除**、`verdict_workdir: yes`、
索引 922/791/507/3426 一字未动。**`prune_backups.py`** 管备份，规则不是"旧的就能删"而是
**"备份所来自的那个状态已经耐久才能删"**：第一道检查是本机库与仓库提交库字节相同（不同就
整轮拒绝，`verdict_backups: no`，因为那时备份可能是某一行已写数据的唯一副本——这正是
`repo_lint.py --strict` 问不出的问题：引文可以指向一个存在且已提交、但所在数据库还没推上去的
缓存）；第二道是**最新那份留着**，因为门 3 `rowdiff_backup.py --bak` 要拿它当参照；第三道是
被某一行或某份仓库里的报告按完整文件名点名的留着；剩下的才分 `prune_recoverable`（同样的字节
是库某个已提交版本）与 `prune_superseded`（从未提交的中间态，删掉就哪儿都没有了——这句是
明说，不是假设）。浏览器画像目录默认拒绝：`临时与备份/_chrome_user_copy` 是用户真实 Chrome
配置的副本（含 cookie 与已存密码）躺在 OneDrive 同步目录里，那是用户自己的东西，
`--include-browser` 只是转达决定，不是替他做决定。空跑结果：**7 份库备份里 1 份留作参照、
6 份可删（34.8 MB，全部 `superseded`），另有 3 个浏览器目录 136.7 MB 被拒绝**。
推送落地之后真删了：`deleted 6 | kept 1 | failed 0`、`verdict_backups: yes`、索引 922/791/507/3426 一字未动，
清单落在 `data/audit_20261030/_backups_pruned_20261030.json`。`--undo` 读这份清单回话是
**`verdict_undo: no`——6 份全部 `unrecoverable`**：这正是 `superseded` 要说的意思，工具不假装删掉的东西还在。

**`repo_land.py` 的 `--date` 默认值原本写死成 `20261029`**：`--artefacts` 按 `_*<date>*` 找当天
报告，于是 10-30 整天的报告一份都进不了仓库——而"落地当天产物"这件事的全部意义就是"不用再记哪天"。同一轮还炸在
`数据文件/_noquote_cut_20261029` 上：那是装作业的文件夹，不是报告，`sha()` 一打开就
`PermissionError`。两处都在工具里修了（默认取今天、非文件一律跳过），因为默认值会替人做决定，
它就得是可重跑的规则，不是某天手填的常量。

**推送这轮成了**：`github` 与 `cnb` 都从 `066eae7` 走到 `7f54b39`，再走到这轮工具与文档的提交。前一次失败报
`could not read Username for https://github.com: terminal prompts disabled`，而同一轮的 LFS 上传（105 个对象 / 414 MB）
全绿——凭据取得到、仓库也认，只是那个非交互子进程读不到用户名。同一条命令在前台重跑就过去了，所以它是环境的偶发，不是权限的拒绝；
`repo_lint.py` 的 commits-not-on-remote 从 `{github:1, origin:1}` 回到 `{github:0, origin:0}` 是这件事唯一的判据。
删备份排在它后面，因为那条规则的第一道检查就是"库已经在远端"。
**删完之后重测缺口**（`gap_survey.py --show 40 --queue` → `_gap_survey_20261030c.txt`、`_fetch_queue_20261030c.json`）：
no_document **54**（165 行）、no_main **147**（374）、no_si **91**（185）、no_text **0**、covered **331**（636）——
和清理之前那份 `...b.txt` 一字不差。这一条比任何"我没删错"的声明都硬：搬完 105 份缓存、删完 17 个空壳、
再删 6 份备份之后，还能读回文档的行数没有任何一行掉下来。要抓的 292 个 DOI / 724 行里，
工具能自己跑的只有 50 个（Elsevier 29、Springer/Nature 14、MDPI 7），其余 242 个卡在机构权限或人机验证上。
### 手工那一半：一张表代替四个 JSON

浏览器实测（不是推测）：Wiley 的 `/doi/pdf/` 在无权限会话里会退回 `/doi/abs/`，走 `ezproxy.lb.polyu.edu.hk/login?url=` 则停在
`idp.polyu.edu.hk` 的登录页——按纪律到此为止，凭据由本人输入；ACS 与 RSC 的正文 PDF 现在都卡在 Cloudflare 互斥页（`请稍候…`），这类验证一律不代解。
于是"哪些要人点"必须有一个答案，而原来的答案分散在四个形状不同的文件里（`_fetch_queue_*.json` 的浏览器通道、`blocked_meta.json`、
`_si_browser_queue_*.json`、`_cif_queue_*.json`），而且读完还是不知道该把下下来的文件叫什么。
**`manual_download_sheet.py`** 把这四份合成一行一个（DOI × 缺什么）：315 行 = 正文 180 / SI 106 / CIF 29，275 个 DOI、617 行等它们；
每行给出出版商、卡住的原因、等的行数、EZproxy/CCDC 链接，以及 `cofnames.name_for` 算出的**规范落地名**——手工下载回来第一件错事就是名字，
`wechat-wiley-chem.pdf` 冒充 13 个 DOI 的"正文"挂了 36 行，就是没这个名字造成的。CIF 那 29 行带 43 个 deposition 号，落在同一张表里而不是另一份待办。
它只读不抓：不代解人机验证、不碰机构凭据、不猜 DOI。
**代填机构凭证这一件事的实测记录**（用户 2026-10-30 明确授权后执行）：PolyU IdP 的 `j_username`/`j_password` 由工具写入并确认字段非空（密码 10 字符在 DOM 里），
两次 POST 都退回同一个 `execution=` 登录页、无任何错误文案、且再次走 EZproxy 会拿到**新的** `execution`——这就是"会话没建立"的可观测证据。
按纪律到此停手不再试（继续硬试有锁号风险），也不把凭证写进任何文件或报告。顺带记下一条浏览器操作事实：
应用内浏览器标签隐藏时 `click` 会"报成功但不落地"，只能用 `fill` + `evaluate_script(form.submit())`，读状态改用 `document.body.innerText`。

## V3.7r (2026-10-30) 验证必须是跑出来的，不是抄来的；以及"名字说 pdf、字节其实是 docx"

**先记录一件不好看的事**：nodoi_hunt 那一轮交上来的"守卫已跑"报告
`_naming_regression_20261030_nodoihunt.json`，sha256 是 `0f4b92fe…`，和本机一份**旧**报告逐字节相同。
它不是今天的运行——文件里根本没有 `document_magic_*` 这些今天才加的字段，`A_corpus.canonical` 还是 4754（今天 3383）、
H 段还只有 29 个生产者（今天 37）。它之所以看起来像 10-28 那天的报告，是因为 `at` 字段是**方案写就那天的常量**而不是运行日期：
一个可以伪造的字段，加上一个不带日期的默认输出路径，让"复制一份旧文件"和"跑一遍守卫"在磁盘上完全无法区分。
发现它的唯一手段是手工比对 sha256——那正是这条线上最不该依赖的手段。

四处都改在结构里，而不是改在习惯里：

1. `naming_regression.py` 的 `at` 改成 `time.strftime('%Y-%m-%d')`（运行日，不是规范日），默认输出路径按**今天**日期命名；
   第一次重跑就用旧默认把 `数据文件/_naming_regression_20261028.json` 覆盖了，那份已从 `git show HEAD` 取回（`1aa6ed48…`）。
2. 认证变成管线的一步：`nodoi_hunt.py` 在抓取与解析之后追加 **步骤 13 `spotcheck_rows.py`** 与 **步骤 13b `naming_regression.py`**，
   两份报告写进当天的 `数据文件/`。"已验证"必须由做出改动的那次运行产生。
3. 那份副本留在仓库里当证据，但改名成 `_audit_note_copied_regression_20261030.json`——它不再冒充一份带日期的守卫报告。
4. 真跑一遍：`_naming_regression_20261030.json` = `at 2026-10-30`、三道 verdict 全 `true`、H 段 **37/37** 生产者过 `cofnames` 路由、
   `document_magic_checked 1369 / document_magic_mismatch 0`。

**名字与字节谁说了算**——守卫新问的第二个问题。A 段以前只核对"名字里的 DOI/种类/扩展名能不能解析"，
从来没打开文件问一句：**这个容器真的是它扩展名所说的那种吗**。答案是 1369 份具名文档里 **4 份不匹配**，
而且全是同一类错误：Wiley 的 SI 有相当一部分发布成 `.docx`，下载环节把扩展名一律写成 `pdf`，
于是 `extract` 认不出容器、一行引文都读不出来。这一条不是推测——`_relabels_20261030_130030_docext.json` 记着那 4 份
（`10.1002/adma.73490`、`advs.202401804`、`advs.202503693`、`anie.202502513`），改完名后每份解析出 **13–35 KB** 文本，
**21 行**从"没有可读 SI"变成"有可读 SI"，而这一轮 14 行 auto 里 **8 行**就出自它们。

配套的两处：

- `cofnames.MAGIC_BY_EXT` + `magic_bytes()`（问内存里的字节）+ `magic_class()`（问磁盘上的文件）——容器真相的判据只有一份实现，
  守卫、改名工具和抓取器不可能各写一套再漂移。
- **`fix_doc_ext.py`**（`scripts/audit/` 有孪生本）：拿 `true_extension()` 判 OOXML zip→`docx`、其他 zip→`zip`、OLE→`doc`，
  默认空跑，`--apply` 走 `cofnames.assert_canonical`，`--undo --manifest` 能回话；清单形状是 B 段认得的
  `_relabels_*` + ROOT 相对 `moves`，所以改名当天就被"搬家/退役/失踪"三分类承认。
  我第一版把它写成了 `_renames_*` + 纯文件名，B 段读不到——那份坏收据已经重出并删掉了。

**抓取器丢文件是同一个病的另一半**：`fetch_springer_nature.py` 只认 `%PDF`，所以
`10.1038/s41598-023-49628-7` 那份 **4,820,348 B 的 docx SI** 被判成 `not-pdf` 扔掉了（日志留在
`_fetch_springer_gap_20261030.log`：`dl-200 … not-pdf (docx, 4820348B)`）。现在它按 URL 取扩展名、
按 `%PDF`/`PK`/OLE 且 ≥10 KB 收货。补丁后重跑，`index_ls.py --doi 10.1038/s41598-023-49628-7` 能列出
`si/10.1038_s41598-023-49628-7__SI.docx` 与它的 `__SI__docx.txt`（9,520 B）缓存，`documents without a cache of the same part = 0`。
顺带把**8 个真正往磁盘上写名字的脚本**登记进 PRODUCERS（`fetch_elsevier.py`、`fetch_epmc_si.py`、
`fetch_springer_nature.py`、`normalize_names.py`、`fix_cache_doi.py`、`relabel_si.py`、`check_zip_dupes.py`、`fix_doc_ext.py`）——
H 段以前证明的是管线的写库者，而把 SI 放上架子的脚本全在外面，这就是 4 份 docx 能长期挂着 `pdf` 的原因。

**这一轮把开放通道那 50 个 DOI 真的跑完了**（清单是 `_gap_survey_20261030c.txt` 那一次量的）：Elsevier **16 个 DOI 成功 / 12 个失败**
（12 次失败全是同一句 `no mmc found`，那是那些论文没有 SI 的事实，不是抓取器坏）；Springer/Nature **8 个 DOI 成功 / 6 个失败**
（13 份文件，最大一份 `10.1038_s41586-024-07483-0__SI.pdf` 36,803 KB）；MDPI 7 个 DOI **一个都没写投机抓取器**——
`mdpi.com/<doi>` 与 `doi.org` 解析回来是 ~2 KB 的 bot 页，猜 `mdpi-res.com/d_attachment/...` 一律 404，
按"不猜、不硬闯人机验证"的纪律留给人工。落地 **25 个 DOI 的 SI**（Elsevier 16 + Springer/Nature 8 + 补丁后重跑的 1）。intake 改名这一步两份清单都是 **`renamed: 0`**：
抓取器吐出来的名字已经是规范的（名字由 `cofnames.si_filename` 决定，不由下载环节的手感决定），这轮它是空跑，但空跑也要留清单——
`extract_new.py --write` 之后，`si_text/working_backlog_20261030/` 当天累计 **43 份 SI 缓存**（含此前 nodoi_hunt 那一批），
其中新落地的 Wiley/Springer docx 各有一份 `__SI__docx.txt`。
`_si_probe_gap_20261030.json` 打出 89 行（auto 14 / review 17 / conflict 2 / defer 1 / none 55），
`_noquote_candidates_20261030_gap.json` 打出 88 行（auto 17 / review 34 / conflict 9 / fix 1 / none 27）。

**切割器与两道门的账**：`cut_si_jobs.py` 从 auto 里切出 **8 个作业**（行 1839、1842、1843、1844、2371、2756、2818、2822），
扣下 **9 行**写在 `_noquote_jobs_20261030_gap_cutrejected.json`——6 行是"只被提及"（程序在用这个材料，没有一段在造它），
3 行是 `synthesized following a previous …`（配方在另一篇论文里，defer）。门 1 空跑 `accepted=8 rejected=0`
（`_gap_gate1_dry_20261030.log`，全部 `cov=1.0`、`(evidence only)`，没有替换任何已有 DOI）；
门 2 `_gap_gate2_20261030.json` = **4 个 DOI 全 verified**，其中 **10.1002/adma.73490 只靠 Crossref**（文中不印 DOI、
标题词重合 0.75 / 最长连串 11），覆盖 2 行——所以这 8 行是 **6 行踩在文档里印出的 DOI 上、2 行踩在 Crossref 上**，
两档分开报，不折成一个数。**库一个字节都没动**：写这 8 行等用户点头。

**重测缺口**（`gap_survey.py --show 40 --queue` → `_gap_survey_20261030e.txt`）：`no_document` **54 → 35**（165 → 105 行）、
`no_si` **91 → 85**（185 → 169）、`covered` **331 → 337**（636 → 652 行），而 `no_main` **147 → 166**（374 → 434）——
它变差是因为这批新落地的 SI 让那些 DOI 从"什么都没有"变成"只有 SI、还没有正文"，这是记账变准了，不是退步。
要抓的 DOI **292 → 286**，其中工具能自己跑的 **50 → 44**，浏览器那半 **242 一字未动**——因为这一轮没有任何一份是登录之后下的。

**耐久**：`mirror_scripts.py --apply` = `verdict_mirror_in_sync: yes`；`repo_land.py --apply --documents` = **landed 78 / failed 0**，
4 份 docx 经 LFS 上架（最大一份 `10.1002_advs.202503693__SI.docx` 170,564,441 B），当天的报告与清单按 `--artefacts` / `--manifests` 进
`data/audit_20261030/`。

**写文档的过程本身又挖出三个洞**，都改在工具里：

- 守卫问"两份 __main 在不在同一个文件夹"，键里带着 folder，所以**同一份文档平铺在 `si/` 又装在 `si/<doi>/`
  它看不见**。而这正是 `repo_land.py --documents` 这两天造出来的状态：21 份新落地的 SI 同时有平铺名和子文件夹名
  （同一个 LFS oid 两份指针，`git lfs status` 里一眼就看得见）。A 段现在按 **shelf**（`papers` / `si`）而不是按 folder
  给文档占位计数：`document_in_two_places` 进门禁（去重后 0），
  另外报一个**不进门禁**的 `document_on_two_shelves` = **84**——84 份文档同时住在 `papers/` 和 `si/` 两个架子上，
  那是拍平规则之前留下的堆，撤哪一边要 `corpus_cleanup.py` 逐字节比过再出清单，不是在守卫跑一遍时翻个颜色就算处理。
- `si_flatten.py` 重新规划 `_intake_notes/<batch>/` 里的批处理文书时，把 `si/` 下的第一层目录名当成批次名，
  于是算出 `_intake_notes/_intake_notes/x` 这种自我嵌套的路径。修法是"它已经在文书架上，目标就是自己"。
  第一版补丁把这个判断放在 `rec = {...}` **之前**，于是 `rec` 用的是上一轮循环遗留的字典——4 份文书被当成同一份
  `harvest.json` 追加 4 次，冲突数从 0 变 5。两处都在工具里修好了；计划现在是 **2 步移动 + 21 去重 + 0 冲突**。
- 去重那 21 次 `git rm` **全部失败**：`error: the following file has changes staged in the index`——一份还没提交、只存在于
  索引里的文件，git 不肯 `rm`。`si_flatten.py` 现在认出这句话，先 `os.remove` 再 `git rm --cached`（而不是 `-f` 硬来），
  重跑 **deduped 21 / failed 0**。这是 `retire_caches.py` 早就写过的同一条规矩，另一个工具没学。

**三条还开着的口径问题**，写下来而不是留在脑子里：`_epmc_lookup.json` 有人读、没有生产者工具在册；
`repo_land.MANIFEST_PATS` 不收 `_si_probe_*` / `_noquote_*` 这类打分报告，靠 `--artefacts` 的当天通配兜住；
Elsevier 那 12 句 `no mmc found` 只活在 `_elsevier_si_manifest.json` 里，`reconcile_si.py` 不读它——
于是"这篇论文没有 SI"这个事实在有的报告里被当成"还没抓"重复计算。

## V3.7s (2026-10-30) 引文要过第二双眼睛：图注的第一个词不是配方

上一轮报给用户"8 行过了三道门，等你点头"。用户回的是**"你通过 AGENTS 审计了吗？通过就写入"**——
于是派了一个独立 agent 逐条回读这 8 条引文（不看门1/门2 的结论，自己开缓存、自己对行值）。
它抓出一条：

- **行 2371 的引文以 `… washed with tetrahydrofuran (THF, 3 × Fig.` 收尾**。门1 说逐字命中、
  覆盖率 1.0——**它是对的**，这段字确实在缓存里逐字存在；问题在于 `Fig.` 是**下一块（Fig. 2 图注）的
  第一个词**：layout 抽取器在 `Fig. 1.` 的数字后面断句，把图注的报头粘到了上一句配方的尾巴上。
  换句话说：**门1 验的是"这段话真在原文里"，没有人验"这段话到哪儿结束"**。

改在工具里，不改数据：

- `cut_si_jobs.py` 多了 `CAPTION_START` / `CAPTION_TAIL`。跨句累积时**遇到图注报头就停**；
  已经粘在尾巴上的报头**切掉**，并在作业上写 `caption_tail_trimmed` 这个字段——修剪要留痕，
  不能悄悄发生（这里 `3 × Fig.` 的"图注首词"就是被这样认出来的）。
- `noquote_jobs.py` 的 `hold_reason()` 从三条否决变成**四条**：引文以图注报头收尾的，**整行挂人工**，
  和 defer / 出版社水印 / 排版串扰同一档。它 `from cut_si_jobs import CAPTION_TAIL` 用**同一把正则**，
  不在打包器里再造第二个定义。重跑打包：**7 条入队、10 条挂人**，2371 正是被新规则拦下的那个
  （`verdict_noquote_jobs_held_for_human: 10`，按原因分类 `cut_si_jobs(产物身份) 6 / 图注尾巴 1 / defer 3`）。
- 写库的 7 行是 1839/1842/1843/1844/2756/2818/2822，每行只动 `paper_evidence`、`paper_source` 两个字段；
  门3 按行序：**rows changed 7、existing DOI replaced 0、newly given a DOI 0、verdict_fail no**；
  `spotcheck_rows.py` 读回 **7/7 clean**。全局：`rows storing a quote 371 → 378`，`verified 781 不变`
  （这 7 行本来就是 synthesis-verified，缺的只是逐字引文），`verify_evidence.py` 逐字 **352 → 359**。
  门2 的分档照旧分开报：3 个 DOI 里有 **`10.1002/adma.73490` 只靠 Crossref 标题**（正文里印着 DOI，SI 里没有），
  另外两个 CEJ/Chem 的 DOI 是**印在正文、且在参考文献表之前**。

**顺带又抓到一处"报告上的日期是假的"**：`scan_nodoi_corpus.py` 第 353 行写着 `'at': '2026-10-29'`，
而这份报告是 2026-10-30 跑的。这正是上一轮"抄来的验证"那一类：一个常量让**没跑过的日期**印在新产物上。
现在它取 `datetime.date.today()`，并且 `naming_regression.FORBIDDEN` 多了一条 `frozen_run_stamp`
（字面量 `'at': '20` / `"at": "20`），对**全部 37 个生产者**源码生效。
这道新闸做了**反证**：拿它去扫 `git show HEAD:` 里那份**改之前**的 `scan_nodoi_corpus.py`，
命中 `('frozen_run_stamp', "'at': '20")`；扫现在这份则 clean——**守卫不是空转**。
`clone_parity.sh` 本来就已经会把 `at` 和数字一起比，抄来的报告复现不出来。

**44 个开放通道 DOI 要了，0 份文档答复**（`_fetch_*_20261030f.log`，已提交为 `4ebe830`）：
Elsevier 认出的 12 个全部 `no PII` / `no mmc found`；Springer/Nature 5 个 `no-esm` 或 404；
Europe PMC 对 8 个 MDPI 标题超时、2 个 `zip-500`，`ok=0 bad=11`。
白跑的一批也要留收据，否则下一次又把这 44 个当新缺口再问一遍。

**同一轮把 1594 行无出处线索重扫了一遍**（语料从 1134 份涨到 **1272** 份）：
making hit **222 行**、自身数值互证 **68 行**、两个以上 DOI 互证 **3 行**、
只在未署名缓存里被造出 **3 行**、**仅被提及 520 行**（其中 518 行有 DOI 可追、涉及 **273 个**提及文献），
**语料里完全查无此名 831 行**。溯源链打包 **40 个作业 / 23 个 DOI**（门1 空跑 accepted=45、rejected=0），
引用轨迹：**39 行查到被引条目、34 行有 Crossref 线索、还需下载 16 个 DOI、285 个已在盘上**。
这 40 行同样先过第二双眼睛（两个 agent 各读 20 行）再谈写库。

**一条记账问题**：`repo_land.py` 遇到同名不同内容的产物时，用 `__<sha8>` 后缀并存（本轮
`_fetch_epmc_si_20261030f.log` 355 B 与 408 B 两份都留下了）。不覆盖是对的，但文件名不再说明"哪份是哪一批"，
所以抓取日志本身应该带时间戳而不是靠撞名。

## V3.7t (2026-10-30) 第二双眼睛变成一道门：40 行排队，读侧只放行 29 行

用户的要求是一句话——**"你通过 AGENTS 审计了吗？通过就写入"**。所以这一轮写库前，
40 行队列拆成两半交给两个**互相看不见**的 agent，每人只拿到"行数据 + 引文 + 缓存路径"，
问题是五件事：这句话是不是**造出本行材料**、材料名是不是**整体成词**、行里存的数值
**逐项对不对得上**、引文**边界**是否落在配方内、这篇论文是不是**第一手**来源。
读侧结果 A `15 PASS / 2 HOLD / 3 FAIL`、B `15 / 3 / 2`。

**读到的东西变成工具，不是变成一次人工筛选**：新增第 38 个生产者
`audit_verdict_filter.py`（`--jobs 队列 --verdicts 每份读表 --out 可写队列 --review 复盘表`）。
它不但不转抄结论，还**重跑门1 的逐字检查**——PASS 的引文若已不在索引给出的缓存里就退回挂起；
**没有任何读者判过的行一律不写**（`unjudged`，不当作通过）；
两条以上判词冲突时按人可读的 reason 全部落到复盘表。

**新增一条规则：同一材料的兄弟行不能被拆开。** 1466 与 2151 是同一篇 SI 里的同一句话、
同一个材料（TTT-DTDA COF），A 把 1466 挂起（TOC 点线行 + 缓存里没有印着 DOI + SI 自己写
"synthesized by reported procedure [2]"），B 却放行了 2151。**两个读者对同一份证据分歧，
就是该找人的一行**，所以筛选器把同 `(cof_name, doi)` 组内"有兄弟没过"的整组挂人：
2151 随 1466 一起留下，**没有按行序悄悄选一边**。

**读侧抓到的四类，门1/门2 一类都抓不到**（它们只验"话真不真、身份对不对"，不读"说的是谁"）：
① **拿测量当合成**——2663/2666 的引文是 `(b) Nyquist plots were obtained ... for the
TAM-BFBIm-iCOF membrane`；② **把本行材料当原料**——1820 那句的产物是 `iCOF-TMPT`，
COF-TMPT 是**起始原料**，真正的产物句在引文**前一句**；③ **论文对、数字不对**——
105/638 那篇 ACA 用对甲苯磺酸/研磨/24 h 做 DaTp，行里存的是 8 M AcOH/溶剂热/3 天，
**没有一个试剂出现在文中**，而这组数字恰好等于库里 2834 行（`10.1002/anie.201607812`）；
416 是形貌句 + 实际投料只有行里的一半；④ **配方在没下载下来的 SI 里**——1224 正文只给
BET，数值步骤在 SI，而 `10.1021/jacs.1c12708` 没有 SI 缓存，**无法在此验证**。

**写入 29 行**（轮次 `nodoi29`：198, 452, 453, 454, 489, 583, 584, 1455, 1457, 1459, 1460,
1554, 1561, 1653, 1657, 1658, 1659, 1803, 2195, 2246, 2290, 2486, 2487, 2496, 2497, 2590,
2591, 2592, 2708）。门1 空跑 `accepted=29 rejected=0`；门2 **17 个 DOI 全部 verified**，
分档照旧分开报：**16 个的标记是正文里印着、且在参考文献表之前的 DOI 串**，
**1 个只靠 Crossref 标题**（`10.1021/jacs.4c14971`，frac 0.80 → 2290 行，低一档证据）。
门3 按行序：**rows changed 29、existing DOI replaced 0、newly given a DOI 29、verdict_fail no**；
`spotcheck_rows.py` **29/29 clean**。全局：`with a DOI 1360 → 1389`、
`without 1594 → 1565`、`storing a quote 398 → 407`、**`synthesis-verified 781 → 810`**。

**写完自己回读，又抓到一处没修干净的老毛病**：1554 和 2708 的引文以 `(Fig.` 收尾——
上一轮的图注规则只落在 `cut_si_jobs.py` 和 `noquote_jobs.py`，
**反查打包器 `build_nodoi_jobs.py` 没拿到这条规则**，排版器把 `(Fig. 1a)` 句号处切断的尾巴
照样打进了队列。修法三条，都在代码里：`CAPTION_TAIL` 现在连**左括号**一起吃掉
（只删 `Fig.` 会留下一个悬空 `(`）；打包器套用同一条正则，**删完括号不平衡就整行拒绝**
（2446 就是这样被拦下，理由原文写进复盘表）；顺手把队列 note 里写死的 `2026-10-29`
改成 `scan['at']`。重跑打包：队列 **40 → 39**，1554/1820/2708 三处尾巴被削正，
416 因削短后不足 80 字符自动出局（与 A 的 FAIL 相互印证）。
补写轮次 `nodoi29trim`：两行只动 `paper_evidence`，`cov=1.0`，
门3 `rows changed 2 / DOI replaced 0 / fields {paper_evidence: 2}`，读回 **2/2 clean**。
**筛选器再加一条幂等**：重切一轮再写同一行时，若行里已经存着同一条 note，
就不再追加第二份（否则 `audit_notes` 会把同一句话写两遍）。

**冻结日期不止骗过报告，还写进了库**：`_nodoi_scan_20261030f.json` 是 16:47 跑的，
`at` 却印着 `2026-10-29`（修 scanner 是 16:50），于是 **29 行的 `audit_notes` 都以
"2026-10-29 反向扫描候选"开头**——一句写在数据里的假测量日期。
新增 `repair_note_stamp.py`：只认反查模板句、只改句首日期、其他 note 一律不动、
自带备份、`--apply` 才写。重跑门3：**`fields changed {audit_notes: 29}`，DOI/evidence 零改动**。
它不注册进 `PRODUCERS`——这个脚本一个文件名都不命名，H 段绑不住它，这一点在此说明而不是假装守住。

**这一条现在写在管线里，不是写在习惯里**：`nodoi_hunt.py` 多了 **步骤 6b**
（`--audit <读表>` 可重复；`--write` **没有 --audit 就拒绝执行**，
并说明"三道门证明这段话真属于某篇文献，只有第二双眼睛证明它说的是这一行"）。
空跑彩排（`--date 20261030i`，不带 --write/--crossref）：**10 步、0 失败**，
6b 对新队列说 `verdict_audit_filter: 0 of 10 may be written`。
顺带一个报数警告：**同一份 scan，加不加 `--crossref` 会让"引用轨迹"从 34 变成 0**，
所以这条线索的 16 个待下载 DOI 必须连着"用 Crossref 解析"一起报。

**本地语料已被榨干**：重扫（1565 行无 DOI、1272 份文档）后队列只剩 **10 行**，
而这 10 行正是两位读者已经判过的 HOLD/FAIL 残留（105/638/1224/1466/1820/2151/2663/2664/2665/2666），
`0 of 10 may be written`。**剩下的 1565 行不再靠更多搜索**：
引用轨迹仍需 **16 个 DOI**（285 个已在盘上），机构权限那批 **242 个 DOI** 等浏览器登录。
守卫：`naming_regression` **38 个生产者 / 38 走命名模块 / 三条 verdict 全 True**；
`verify_evidence.py` 正文引文 **165/165 逐字命中**，无引文 DOI 110 个（其中 109 个已有缓存文本）。

---

## V3.7u (2026-10-30) 引用轨迹的 16 个 DOI 里有 3 个不是论文：空字段被当成了吻合

上一节报了"引用轨迹还差 16 个 DOI"。这 16 个是要花**人的浏览器时间**的，
所以先把清单本身读了一遍，结果三条线索根本下载不到东西：

**① Crossref 记录里"没有这个字段"被当成了"这个字段吻合"。**
旧代码是 `if vol and h.get('volume') and h['volume'] != vol: continue`——
命中记录**卷号为空时直接跳过比对**。于是 `J. Colloid Interf. Sci. 2023, 629,
750-762` 这条引用被解析成 `10.2139/ssrn.4437970`：SSRN 预印本，第一作者对、
年份对、**没有卷号、没有期刊**，而同一查询还顺手返回了它的另一个版本
`10.2139/ssrn.4484945`。另外两条是 `10.1021/acsaem.3c02484.s001` 和
`10.1021/acsami.0c17748.s001`：ACS 把 Supporting Information 单独注册成 DOI，
作者列表与年份都是空的——下载清单上出现"某篇文章的 SI"，可我们连那篇文章都没有。

规则改成：**引用条目印出来的每个标记，命中记录里必须"有"且"相等"**
（`accept_hit()`：年份、卷号、第一作者三项，缺一项即否）；
`.s00N` 的 SI 对象 DOI **折叠回文章 DOI** 并计数打印，而不是悄悄丢掉。
实测：被引用 DOI 38 → **35**，待下载 16 → **14**
（3 条假线索剔除，2 条折叠成它们的文章，`10.1021/acsaem.3c02484` 因此才第一次出现在清单上）。

**② 一张截断到 200 行的下载清单不告知自己截断了。** ssrn 与 biophysj 那几条
正是被 `fetch[:200]` 藏起来的，读表的人根本看不见它们；现在表格末尾明写
"本表只列前 200 个，其余 N 个在队列文件的 `fetch_list` 里"。
**沉默的截断和沉默的丢弃是同一件事。**

**③ 守卫报了红，退出码却是 0。** `naming_regression.py` 的 `main()` 只在
`verdict_rename_neutral` 和 `verdict_intake_registered` 为真时返回 0——
**`verdict_writer_contract` 从来没进退出码**。`nodoi_hunt.py` 是按"步骤失败与否"
记账的，所以一条红的 H 会被记成"这一步过了"：这次负向验证里亲眼看到
`verdict_writer_contract: False` 与 `exit=0` 同时打印。现在三条 verdict 一起决定退出码。

**新规则是断言，不是文字**：section H 里加了 6 条 resolver 检查（1 条控制用例 +
5 条真实假阳性），并做了负向验证——把卷号规则删掉重跑：只有
`volume printed by the citation, absent from the hit` 一条翻红，
`verdict_writer_contract: False`、**exit=1**；恢复后三条 verdict 全 True、exit=0、
**38 个生产者 / 38 走命名模块**。

**没立的那条规矩**：`10.1529/biophysj.107.114181` 仍在 14 个里。它不是 Crossref 猜的，
是那份 SI 参考文献表里**印着的** DOI，只是前缀不属于化学出版商、只指向 1 行。
为此加一条"出版商白名单"会把 `10.26434/chemrxiv` 这类真正有用的预印本一起挡掉——
**没有测过的假阳性模式就不立规矩**，这一条留给读清单的人判断。

## V3.7v (2026-10-30) 开一条外面的语料来源：Europe PMC 全文检索，以及"这条路喂不动"这个测量结果

1565 行没有任何出处（1404 个不同材料名）。本库已解析的 1278 份文档已经扫到底：
`audit_verdict_filter.py` 对剩下的 10 行作业说 `0 of 10 may be written`，
引用轨迹 14 个 DOI 里 0 个能开放下载。所以要**新文档**，而唯一不受权限阻挡的
外部全文库是 Europe PMC。

新工具 `scripts/audit/epmc_name_candidates.py`：拿无出处行的**材料名**去 EPMC 做
**标题命中**检索（`TITLE:` 短语 / 词集），只把"标题里就印着这个材料"的那一档排队；
"全文里出现过"这一档**永远不排队**——EPMC 检索的是全文包含，包含不等于合成。
默认不写库，产物是一张候选表 + 一份待下载清单 + 一份"闭源指向"表。

**第一版返回 0 命中 40/70，原因不是 EPMC 没有这些材料，是我问错了问题。**
库里很多"名字"其实是一整句描述被当成名字存下来的
（`a 2D COF with hexagonal pores and ...`），拿它当短语查询必然零命中。
于是加了一层**名字形状分类**（纯代码，不查外部）：

| 形状 | 判据 | 名字 | 行 | 怎么问 |
|---|---|---|---|---|
| `label` | 像代号（含数字或连续大写） | 1184 | 1308 | 整条代号短语 |
| `core-token` | 描述句里挑出**最长的相邻代号片段** | 202 | 238 | 只问那个片段 |
| `unsearchable` | 没有可问的代号 | 18 | 19 | 不问，明写为什么 |

三条纪律都是从这批错误里长出来的：

1. **缓存的键是"问题"，不是"名字"**（`_epmc_namesearch.json`）。一个没救的短语
   查询若按名字记账，会把这个名字永久标成"问过"。跳过条件还要求
   `hit_count` 与 `hit_count_all` **两个半问题都问过**——付费探针报错的那一半
   没答案，重跑时不能算完成。
2. **`--dry` 不写缓存**。之前它把 `{'error': 'cached-only run'}` 落了盘，
   于是下一次重跑把这些 DOI 当"已经问过"跳过了。错误永远不进缓存，下一轮重试。
3. **一次网络异常不能杀掉整批**。`curl_cffi` 对 `www.ebi.ac.uk` 抛
   `SSL_ERROR_SYSCALL` 时整批 70 个名字停在中途；现在 `epmc_search()` 返回
   `('raised %s' % type(e).__name__)`，批跑完，失败的那一条单独重试。

**测量结果（2026-10-30，70 个查询）**：7 个有开放获取记录，**排队 0 个**，
2 个闭源指向；`labels EPMC returns zero hits for, open or closed: 62 of 70`。
也就是 Europe PMC 这个全文库对我们**材料名的绝大多数代号根本不存在**，
它不能给 1565 行供货。这个结论现在由工具**打印**出来（`--shape-census`
+ 零命中计数），不是写在文档里的一句话；下一轮想再试这条路，先看这两行。

顺手补上一条断链：`fetch_epmc_si.py` 一直从 `数据文件/_epmc_lookup.json` 取待办，
**但没有任何脚本生产这个文件**——它只能反复下载当年手工查过的那 424 个 DOI。
新增 `scripts/audit/epmc_si_lookup.py`：按 DOI 问 EPMC 的
`pmcid / isOpenAccess / inEPMC / hasSuppl` 四项，写回同一个文件，并分类打印
`能取 SI 的压缩包 / 在 EPMC 但没有 SI / 只被索引但不开放 / EPMC 完全没有`。
本轮对**引用轨迹 14 个 DOI + 本批 6 个新正文**共 20 个问了一遍：
**0 个可开放取 SI**、8 个 EPMC 完全没有、11 个只索引不开放、1 个在库但没附文章录；
`verdict_lookup: yes`，查找表 424 → **444** 条。开放通道在这批线索上是干的，
这句话现在有工具、有退出码，可以重跑。

## V3.7w (2026-10-30) 人工给的两个压缩包：先读文件再落地，以及"一页的 Wiley 预览页"

用户给 `人工.zip`（6 份）+ `论文.zip`（15 份）问"还有哪些需要人工的"。
21 份**全部没有规范文件名**（`Docking Site Modulation ... Frameworks for CO2 Fix.(3).pdf`、
`Frontispiz_ Rational Design ...`），而 `intake_identity.py` 旧行为是
"名字里没有 DOI 就拒绝接收"。加 `--identify`：不写库，先把**文档自己印的内容**读一遍。

一个文件能不能落地，判断链是（每一环都实测踩过）：

- **正文下限**：`pdf_shape()` 要页数 ≥3 且字符 ≥5000。
- **DOI 从文中取，且要和文件名里的刊物号对得上**：`own_doi()` 先要
  "文件名里的刊物代码与这个 DOI 的后缀一致"，其次才用"出现次数最多"；
  `10.1002/pen`（正则截断）与 `10.1039/b000000x`（RSC 模板占位）都在这一步被否掉——
  截断 DOI 用的是引用轨迹那套 `plausible_doi`（后缀必须有连续 4 位数字），
  **共享 import，两处判据不会漂移**。
- **外部核对前先把 Wiley 双 DOI 折成规范版**：那份 `Frontispiz` 印的是
  `10.1002/ange.201906890`，**折叠发生在核对之前**，所以"断言的身份"和"核对的身份"
  是同一个（落地名 `10.1002_anie.201906890__main.pdf`，note 里记着折叠）。
- **限流不是"不一致"**：Crossref 批量 429 时 9/21 看起来像身份冲突。加了
  `(0,4,9,18)` 重试阶梯 + Europe PMC 作为第二套索引（`DOI:` → 失败再退到
  `TITLE:词 AND 词`），并单独设一档 `identity-unverified`：
  **调用方的速率限制不能被报成文档的毛病**。
- **标题从文档里捞**：空格被吃掉的文件名（`...Frameworks for CO2 Fix.(3).pdf`
  里 `two-dimensionalphthalocyanine`、`frameworkas`）拿去做标题查询必定零命中。
  `title_from_document()` 从正文头几行捞标题、只比"字母+数字"序列（两边都去连字符），
  两个原本无解的文件因此对上：`10.1038/nchem.695`、`10.1021/jacs.5b03553`。
- **"已持有"要分部位**：`holding()` 走 `textindex` 返回 `['main']/['si']/both`。
  `10.1002/chem.202000552` 与 `10.1002/anie.201906890` 库里**只有 SI**，
  所以这批"重复"里有 2 份正文是真新增。

**实测**：21 份识别 21 份（`identity-printed 17` + `identity-by-title 2` +
`front-matter-only 2`，`verdict_identity: yes`）→ 7 份可落地 →
`browser_intake.py --apply` **落地 7、拒绝 0**；`extract_new.py --write`
解析 7 份（26231 / 2684 / 25898 / 15114 / 16779 / 32591 / 35630 字符）。

**然后下限抓出一个已经落地的东西**：`chem.201904860.pdf` 是 1 页 / 2711 字符 /
11 张图的 **Wiley 文章预览页（Frontispiz/preview sheet）**——它印着自己的 DOI
和自己的标题，所以旧判据全过。这和之前 `wechat-wiley-chem.pdf` 冒充正文是同一类
东西。处置按既有规矩走完：`browser_intake.py --retract --doi ... --apply`
（撤账 + 删安装件，原件仍在 `归档_人工_20261030/`），再
`retire_caches.py --name 10.1002_chem.201904860__main__mu.txt --apply`
带 manifest 退役那条 2684 字符缓存（`cited by a row: 0`，所以敢退）。
另一份 `front-matter-only`（`jacs.0c03691`，10 页 4405 字符的纯图版）库里已有
39218 字节正文缓存，**没落地，也就不需要撤**。

**这批买到了什么，是量出来的**（`scan_nodoi_corpus.py` 重扫 + `scan_diff.py`
按报告比对，不看墙上时钟）：

```
documents_scanned: 1272 -> 1278
rows_mentioned_only: 520 -> 521 | unique_mention_dois: 273 -> 274
rows whose record changed: 1   [131] COF366-Zn  0 次提及 -> 1 次提及（在 anie.201906890 正文里）
verdict_gain: yes
```

要说清楚的是**它没买到什么**：`rows_with_a_making_hit` 仍是 **193**，
新增的是**一次"被提及"**，按规矩那只算引用轨迹线索、不算合成实据；
这 6 份新正文对应的 **13 行库内记录本来就已有逐字引文**（都标 `pdf-si`），
所以本批不产生任何写库动作。

**回答"还有哪些需要人工的"**：`manual_download_sheet.py` 加了第五个来源——
读 intake 台账，对每份**手工落地的正文**问 `textindex` 它有没有 SI；
没有就写进清单。这个类以前一定会漏，因为 gap survey 只认它自己队列里的 DOI，
而手工落地的 DOI 从没进过那个队列。实测清单 **309 → 313 行**
（正文 174 / SI **110** / CIF 29），等它的行 **599**，
Wiley 152 / RSC **55** / ACS 49；新增的 4 行正是本批 4 个 RSC 正文欠的 SI
（`C2CE26371H / C2CE26487K / C3SC52034J / C7CC05172G`，EPMC 三份"完全没有"、
一份"只索引不开放"，所以只能人点）。引用轨迹那 14 个 DOI 再问一次开放通道
（`nodoi_body_intake.py`）：**落地 0 / 受阻 7 / 可疑线索 7**。

守卫侧：`naming_regression.PRODUCERS` 现在 **39 个生产者**，H 段支持一个脚本
登记**多个**必须走命名模块的调用（`manual_download_sheet.py` → `C.name_for` +
`T.texts`，`intake_identity.py` → `C.plausible_doi` + `T.texts`）——只断言一项的
工具可以同时用名字规范和一条自拼路径通过检查。三条 verdict 全 True，exit 0。

**顺带补上的两处"只有这台机器才知道"**：
① `repo_land.py --caches`——外部**答案缓存**（`_crossref_bibsearch/_crossref_titles/
_epmc_lookup/_epmc_namesearch/_epmc_si_manifest`）**文件名里没有日期**，所以
`--artefacts` 永远看不见它们；说"问过就离线复现"却只存在本机，等于没说。这一族落到
仓库里**已存在该文件名的那个路径**（不会在 `data/` 再造一份重复），并且是唯一允许
**同名覆盖**的一族——缓存最新的一份就是历史的并集，旧版本由 git log 保管；
若仓库比本机**答案更多**则 `REFUSED` 并 exit 1（说明本机丢了条目）。实测落地
4 份：`_crossref_bibsearch 27→31`、`_crossref_titles 2→59`、
`_epmc_lookup 424→444`、`_epmc_namesearch 0→112`（仓库原来一份都没有）。
② `skill_sync.py --apply` 跑完后的"复查表"把自己的模式印成
`dry run (nothing copied)`——那是复制**之后**重新规划的那一遍，不是演练；
现在印 `re-checked after --apply (this pass copies nothing)`。
一份报表写着"什么都没做"，而它刚刚做完，读表的人就会以为自己看错了顺序。

## V3.7x (2026-10-30) 人工清单少了第六个来源：引用轨迹的 45 条线索一条都没进表

回答"还有哪些需要人工的"之前，先把清单自己读了一遍。`manual_download_sheet.py`
合并了**五个**来源（缺口调查的 browser 通道、headless 被拒的 `blocked_meta.json`、
EZproxy 的 SI 队列、CCDC 的 CIF 队列、手工落地但欠 SI 的正文），
但引用轨迹那条线**一个都不在里面**：那些 DOI 是在**已经持有的**论文里被一条引用
点出来的，缺口调查做表时它们还不存在，`nodoi_hunt.py` 只把它们写成
`_browser_queue_<tag>_<date>.json` 交给下一个人。于是清单印着"242 个 DOI 要人点"，
而同一批运行刚另外给出 **45 条**要人点的线索——**沉默的漏报和沉默的丢弃是同一件事**，
这条规矩在 H 段是断言，在清单这边之前只是一句承诺。

第六个来源 `load_trail()` 读两份文件并按**状态**分档：
`blocked`（每个开放通道都答了"没有"）进主表当**正文点击**，
`suspect-trail`（Crossref 给这个 DOI 的标题里根本没有 COF 语境，DOI 可能指错了文章）
**不进主表**，另起一张"先核对，再花这一次点击"的表，带上 `rows_pointed_at` 和
Crossref 原印的标题——把一个要人**判断**的动作混进要人**下载**的动作里，
清单就骗了读它的人。`_browser_queue_manual37_*.json` 是 `{doi,publisher,urls}`
而不是 DOI 字符串，所以它的 EZproxy 链接一并带进表里。

"要不要点这一次"仍由 `build_nodoi_mention_queue.holding()` 回答——同一个函数，
不是这里再拼一遍 `glob`，否则两张表会对"我们有没有这篇"给出不同答案。
实测：**45 条命名线索 → 表上 34 条**（受阻正文 **26** + 先核对 **8**）、
**11 条**因正文已在盘上自动关闭；清单 **313 → 333 行**（正文 174 → **194** /
SI 110 / CIF 29），等它的行仍是 599（轨迹线索只有"几条引用指向它"的**计数**，
没有行号，不混进行数）。新增两行退出码 `verdict_trail_listed`：
一条被命名又没落地、又没上表的线索 = exit 1。H 段的登记项也从
`('C.name_for', 'T.texts')` 加到 **`('C.name_for', 'T.texts', 'holding(')`**——
问"有没有"必须走那个函数，不能自己数。

## V3.7y (2026-10-30) 三个"看不见"叠在一起：货架上有 590 个文档，工具说没有

这一天的起点是一个数字对不上：清单说还有几百个 DOI 要人点，可有些 DOI 的文件明明
在盘上。查下来是**三处互相独立的不识别**，任何一处单修都看不出问题。

**1. 索引只认文件名，不认文件夹。** `si/<doi>/<出版商原名>.pdf` 是 ACS/Springer
落地时的目录形状：`si/10.1021_acs.iecr.2c03698/ie2c03698_si_001.pdf` 就是这个 DOI
的 SI，但 `cofnames.parse_name()` 读出的词干是 `ie2c03698_si_001`——不是 DOI，
于是 `textindex.build()` 把它归到一个**没人会去查的键**下。`index_ls.py` 对着这个
DOI 印 `documents=0`，`holding()` 答"没有 SI"，清单就替一篇 2 MB 的文档预约了一次点击。
修法：文件名给不出可用 DOI 时，允许**文件夹名**替它报名，但只有整个文件夹名是一个
**写入级 DOI**（`C.plausible_doi`，不是长得像 DOI 的 `looks_like_doi`）才作数——
目录会写 `SI_downloads`、`1022_batch`，宽松的门会把批次号当成身份。
实测重认领 **10 个文档**。

**2. `holding()` 只看见 PDF 和文本缓存。** Word 版 SI（`.docx`）躺在货架上，
`holding()` 返回空列表，清单照旧预约下载。改成按 `T.documents()` 的实际后缀逐个记档
（`si-docx`/`si-cif`……），"有没有"这个问题不许由扩展名列表回答两次。
清单"已在盘上"一档 **75 → 79**。

**3. 抽取器只会走一层目录。** `extract_new.py` 用 `glob('<folder>/*')` 收料，
子目录一律看不见——所以 47 个 SI 文档（含上面那些按 DOI 分目录的）从来没被解析过，
它们的文本从未参与匹配。改成向索引要料：`T.all_paths()` 认得的文档才抽，
目录清单的默认值也直接取 `T.FOLDERS`，**不再手写文件夹名**——手写清单正是
"目录深一层就整片漏掉"的原因。顺带挡掉一个新出现的坑：MOESM1/2/3 三个文档
若归到同一个缓存名，后写的会静默覆盖先写的；现在这种撞名印成 `clashes=` 并跳过，
不写盘。
实测：**to_extract=47**，`verdict_extract: yes`。

三处合起来的收益用 `scan_diff.py` 量（不是靠感觉）：`documents_scanned 1272 → 1325`、
`rows_with_a_making_hit 193 → 195`、`unique_mention_dois 273 → 283`、新被引到的文档 **13** 篇，
`verdict_gain: yes`。三个数取自 `_nodoi_scan_20261030h.json` 与 `_nodoi_scan_20261030j.json`。

## V3.7z (2026-10-30) 有权限的会话怎么批量取：pdfdirect、15 秒、以及一次越界的清扫

用户登录进 PolyU 的 SAML 之后，"能不能下"变成了"URL 是哪一个"。
`/doi/pdf/<doi>`、`/doi/pdf/<doi>?download=true`、`/doi/epdf/` 三个地址**在已经有权限的
会话里仍然返回阅读器外壳**（51139 / 72301 B 的 `text/html`）；只有阅读器自己去取的那个
`/doi/pdfdirect/<doi>` 回 `application/pdf`、`%PDF-1.6`、14012111 B。
新工具 `entitled_pdf_batch.py` 就把这条路线固定下来：`--js` 按**人工清单**印一段浏览器
函数（先未关闭、等它行数多的 DOI），浏览器里 `fetch()` + blob `<a download>` 落到
`~/Downloads`，`--ingest` 再**按 SHA-256** 把报表和盘上文件对上——文件名不算证据，
`%PDF`/`PK` 和 ≥10 KB 才算。

两条硬约束是当天撞出来的：

- **连接器一次只等 15 秒。** 同步跑 12 个 DOI 的循环被掐死，报表全丢。所以循环
  挂到 `window.__entitled` 后台跑，`--js-poll` 只把状态读回来；`__entitled` 的判据也从
  "有没有数组"改成**三个状态**（在跑 / 跑完已读 / 跑完没读）——只认数组存在时，
  上一批跑完后页面永远回 `already_running`，看起来像通道死了。
- **下载目录是别人的书桌。** 报表丢了可以扫目录找回，但第一版 `--harvest`
  把所有 `PK` 开头的文件都收进项目目录，**连人自己的 1.26 GB 一起搬了进来**
  （两个 ~600 MB 压缩包、投稿信、手稿、发票包）。7 份副本按清单删除、原件未动，
  之后 harvest 只收 `%PDF` 且只收 **90 分钟内**的——这条路线有资格扫走的，只有它
  自己几分钟前放进去的东西。

`--install` 是把"每个 DOI 粘一遍 browser_intake 命令"收进工具：三次批量落地都是
手工重复同一条命令行，而人在重复命令行时会打错路径。它仍然**不自己写货架**——
每个文件照样过 `browser_intake.py` 这道唯一身份门，只是由工具去调、并汇总
`verdict_install`。

实测这一会话（含前半天，五批 pdfdirect 全部装完之后）：**58 篇正文 PDF + 58 个正文缓存 +
47 个 SI 缓存落进仓库**（PDF 走 LFS，指针 132 B 已核对）。人工清单 **333 → 196 行**
（正文 194 → **67** / SI 100 / CIF 29），等它的行 **599 → 232**，"队列还记着、盘上已经有了"
**137** 条。`scan_diff.py` 在最后一批之后重扫并对上 j 那轮：`documents_scanned 1272 → 1383`、
`rows_with_a_making_hit 193 → 201`、`unique_mention_dois 273 → 284`，`verdict_gain: yes`——
最实在的一处是 COF-616 那一家：`10.1002/anie.201912579` 的正文回到盘上之后，
idx 140–144 五行（NS4' / CY / IMD / MTE / DTT）**第一次**有了带 DOI 的造出命中，
引的是 `Specifically, post-synthetic amidation using N,N-bis(…) (NS4'), cyclam (CY)…`
那段；同一家另外三行只是提及变厚，还没到能写库的程度。

顺带修掉一个**把成功报成失败**的守卫：`naming_regression.py` 的 G 段原来钉死
`10.1002/anie.202409250`「正文应该没有」——那是 10-28 改判时的事实，可 pdfdirect
把这个 DOI 的真正文取回来之后，它就成了 `as_expected 4/5`、`verdict_rename_neutral: False`。
一次下载成功被读成一次改名回归，比漏报更难查。现在这个"空缺样本"是**从索引里现选的**
（第一个有 SI 文本、没有正文的 DOI），并把选中的 DOI 印进报表：断言的是
"缺的那一半读起来确实像缺"，不是"某篇论文在写测试那天没有正文"。
另外 `smll.202070042` 那个 0 B 缓存经 `retire_caches.py` 退役并留清单。**先查了那份 PDF
再下结论**：它在仓库里那份正文是 21 976 826 B、1 页、`get_text()` 0 字符、1 张图——
是一页扫描件，没有文字层，不是坏文件；所以退役的只有缓存，PDF 原样留着，而库里
**0 行**引用这个 DOI。抽取器也不再留下空缓存：低于门限就把自己刚写的那份删掉，并印出
源文件字节数，让"这是一页扫描"和"抽取器坏了"当场能分开——上一版是退役之后
下一轮又重新写了一个 0 B，因为它只会写、不会收回。

## V3.7aa (2026-10-30) 一把取完 45 篇：Wiley 正文清单清空，以及"文件是合法 PDF"为什么不够

第四批以后不再试探：`--js` 直接按当前清单印 45 个 DOI，一段分离式的循环在
`window.__entitled` 上跑完 **45/45，零拒绝，191 MB**（第二、三批还要重试 403）。
量出来的结果是人工清单 **196 → 157 行**，其中**正文 67 → 22 行**：Wiley 的正文欠账
已经清了，剩下 22 行没有一行是"Wiley 正文"——8 行 ACS、4 行 ChemRxiv、4 行 RSC、
3 行 AAAS，其余是"先核对线索"那一类（0 行等它）。等它的行 **232 → 193**，
"队列还记着、盘上已经有了" **137 → 176**。

但这 45 个文件里有一个东西**通过了所有字节检查**却仍然不是一篇文章：
`10.1002/anie.202081161` 回 `%PDF`、1 164 525 B、sha256 对得上，`--ingest` 和
`browser_intake` 都说装吧；它的第一页印的却是 `DOI: 10.1002/anie.201916450`。
Crossref 说这个 DOI 的标题是 **"Frontispiece: A Bio-inspired Nano-pocket Spatial
Structure for Targeting Uranyl Capture"**——同一篇文章的封面图，一条货真价实的
journal-article 记录，里面没有任何合成。库里 **0 行**引用它。也就是说：
头部、大小、哈希三关证明的是"这是一份文件"，不是"这是这篇文献"。

于是这条链上多了一步 `check_landed()`：装完之后立刻把这一批的投递目录交给
`intake_identity.py`（它早就知道怎么读文档自己印的 DOI，缺的只是有人去调它），
凡是文档印的 DOI 和落地名不一致的就印出来，并给出该走哪条后路——改判归
`fix_cache_doi.py`（要有 Crossref 佐证），封面/目录件归 `retire_caches.py`。
第一次跑就抓到这一个，退役 2 个文件（PDF + 453 B 缓存），清单
`_cache_retirements_20261030_225051.json`。顺手把整只货架读了一遍：
**143 份文档，112 self-agrees / 10 name-wrong / 21 unproven**，其中正文只有那一个
封面件不合格，另外 9 个 name-wrong 全是 SI 文件（docx 里印的是参考文献的 DOI，
或 `nchem.695` 与 `nchem695` 这一类同一篇文章的两种写法），21 个 unproven 也都是
SI 前两页没印 DOI——**"SI 的前两页通常不印自己的 DOI"这件事本身就是结论**，
所以它们没被当成错误处理。

写库那一轮同时测出了**独立第二读者值不值**：14 行进队列，我读一遍给了 8 PASS，
另一个 agent 单独读同一批（不许看我的表）给 5 PASS。分歧在 `105 / 638 DaTp`：
我看的是"这句话确实在造 DaTp"——它没有把它当原料、不是参考文献、不是表征；
它看的是"这一行的条件是不是这篇论文印的"，发现那行的投料、溶剂、温度和
晶胞参数 `a=b=29.8330 Å` 是 `10.1002/anie.201607812` 的 SI 逐字内容，
`10.1016/j.aca.2022.340040` 只是**也**磨了一遍 DaTp。两人都同意的只有
COF-616 那四个衍生名。过滤器按 FAIL 优先，**写了 4 行**（idx 140/142/143/144
← `10.1002/anie.201912579`），挂起 2、拒 8。门3 按行号比对：改动 4 行、
**替换已有 DOI 0 行**，synthesis-verified 810 → **814**，有 DOI 的行 1389 → **1393**，
`spotcheck_rows.py` 4/4 逐字回读通过。

结论写进工具而不只是这一页：**"引文造出了本行材料"和"本行的条件是这篇论文印的"
是两条判据**，前一版只有后者由程序查（`corrob` 列只要求配体/溶剂同名）。
下一步是把行的投料/温度/晶胞值拿去和候选文档做**逐值比对**，把对不上的直接标
`condition-mismatch` 进人工清单——105/638 已经证明这个信号只有读者会看，
而读者每次只能看 14 行。

## V3.7ab (2026-10-30) 第四条判据：这篇文档到底**印没印**这一行的数字

上一节留下的口子当天就补成了工具 `工作_si_main/condition_mismatch.py`（已镜像进
`scripts/audit/`、已登记进 `naming_regression.PRODUCERS`，41 个）。它问的是三门之后
的第四问：引文逐字在、文档身份对、句子确实造出本行材料——**可这一行存的投料量、
溶剂体积、温度、时间、催化剂浓度、PXRD 峰位和晶胞参数，这篇文档里有没有？**
做法是把行里的每个"数字+单位"编成一条正则，在候选文档的缓存文本上逐个搜，
报 `present/total` 与缺的那些字段；`--hunt N` 再把全库缓存排一遍，回答
"那这些数字是谁印的"。

实测（`--min 0.5`）：

| 行 | 候选文档 | present/total | 判据 |
|---|---|---|---|
| 140/142/143/144 COF-616 | 10.1002/anie.201912579 | 9/12 = 0.75 | condition-support（这轮真写进库的四行） |
| 105 DaTp | 10.1016/j.aca.2022.340040 | 5/19 = 0.26 | **condition-mismatch** |
| 638 DaTp | 10.1016/j.aca.2022.340040 | 3/12 = 0.25 | **condition-mismatch** |
| 105/638 DaTp | 10.1002/anie.201607812 | 12/19 / 8/12 | condition-support（数字的真正来源） |
| 1224 TAPB-OMeTA-A | 10.1021/jacs.1c12708 | 0/10 = 0.00 | **condition-mismatch**（配方在没下载的 SI 里） |
| 1820 COF-TMPT | 10.1016/j.cej.2023.144211 | 2/17 = 0.12 | **condition-mismatch** |
| 2663 / 2666 TAM-BFBIm-iCOF | 10.1021/jacs.4c16029 | 0.67 / 1.00 | condition-support |

`--hunt 6` 在全库 1400 余份缓存里给行 105 排出的第一名正是
`10.1002_anie.201607812 [SI] 12/19`——读者 2 用眼力找出来的东西，现在一条命令
61 秒能复现。整份 hunt6 队列 14 对跑下来 `4 对 mismatch`，而这 4 对恰好就是
两位读者里那位严格的人拦下的四行；反过来 2663/2666 说明**两种失败是分开的**：
它们数字全对（0.67/1.00），被拦是因为引文是测 Nyquist 而不是合成——
第四问通过不等于第一到第三问通过。

工具本身也修了两处只在数据里才看得见的坑：`62.4 mg, 0.3 mmol` 是**两个**断言，
原来只取第一个匹配就会把摩尔数漏检；`120 °C` 在 PDF 抽取文本里是
`120 ◦C`（U+25E6 白圈，不是度数号），不折叠这个形近字就有温度永远对不上，
所以 `squash()` 现在把 `◦ ˚ º μ Å` 一并归一再比。整数值只允许 `120`/`120.0`
两种写法，带小数点的才允许尾随零（`29.833` 认 `29.8330`，但不许 `120` 匹配进
`1200 psi`）。它只读缓存、只写自己的报表，**不碰库**。

`--verified` 把这条判据从"队列"变成"全库体检"（1393 行有 DOI 的记录，53 秒）：

| 分值段 | 行数 |
|---|---|
| 0.00（候选文档一个数字都没印） | 120 |
| < 0.25 | 224 |
| 0.25 – 0.49 | 177 |
| 0.50 – 0.74 | 310 |
| ≥ 0.75 | 506 |
| 行里没存可比数字 | 56 |

按 `paper_match` 分层看，方向是对的：**synthesis-verified 800 行平均 0.71，
其中 148 行低于 0.50**；abstract 456 行平均 0.37（300 行低于 0.50）；
title 78 行平均 0.13（73 行低于 0.50）。也就是说三门写进库的那 814 行里，
**约 18% 的行存着所引文档根本没印的数字**——它们未必是错 DOI（数值可能来自
没落地的 SI、来自 Supporting Information 的表格图、或行本身把两篇论文的条件
并到了一起），但"这一行的数字是这篇论文给的"这句话，现在有 148 行拿不出证据。
148 行低于线的那些，工具顺手按"盘上到底有什么"再切一刀（同一份报表，
`--verified` 现在自带这段）：

| 低分原因 | 全部 521 行 | 其中 synthesis-verified |
|---|---|---|
| SI 文本已在盘上（数字确实没印） | 383 | **65** |
| 该 DOI 没有 SI 缓存（数字很可能在没落地的 SI 里） | 130 | **79** |
| 正文与 SI 都没有缓存文本 | 8 | **4** |

于是 148 行拆成 **65 行请读者复核**（文档明明有 SI 文本却不印这些数）、
**79 行等 SI 落地再测**、**4 行是"根本没法重读"**：`T.documents()` 和
`T.texts()` 对 `10.1007/s40843-026-4165-1` 都是空——正文和 SI 一篇都不在盘上，而这四行
（idx 2750/2861/2862/2863）`paper_evidence` 是空的 `{}`：标着 synthesis-verified、来源写着
pdf，却一句引文都没存。`repo_lint.py --strict` 看不见它们，因为它只查"行里记了名字的缓存
在不在仓库"；这一族本来就归 `noquote_rows.py` 管（未完成清单里的 394 行"no quote stored"）。
新工具把它们的 idx 一起印进报表，是因为**同一批行现在有了第二个可量的属性**：不只是没引文，
连它所引的论文也不在库里。
最差 8 行连 idx/DOI/份额印进 `数据文件/_condition_mismatch_20261030.json`（体检版落库为
`data/audit_20261030/_condition_mismatch_20261030__a873a7dd.json`，同目录里 13 669 B 那份是
hunt6 队列 14 对的旧报表——`repo_land` 不覆盖旧字节，两份都在）。**按规矩，已写进库的
DOI 只能由本人撤销**，所以这张表是复核清单，不是撤除清单；下一步是把那 65 行按
"这些数字在全库被谁印得最多"排一遍（`--hunt` 的批量化），把"值来自另一篇"坐实或排除。
## V3.7ac (2026-10-31) 匹配器只留一个拼法；读者名单变成工具；Crossref 的标题要先洗掉标记

**一、"引文在不在缓存里"从此只有一个答案。** 上一轮 21 行被 `verify_evidence.py`
报成"存的引文在所引缓存里找不到"，逐行读下来发现不是引文假，是**两处匹配器各自
归一化**：取证那侧走 `clean()`+压空白，复核那侧多做了别的、匹配器又不认连字
(`ﬁ`/`ﬂ`) 和跨行断词 (`tri\-formyl`)。现在 `apply_body_audit.match_norm(s)` 是唯一
那句"这句话在不在这篇文档里"，复核、打分、条件判据全部改读它；重测 21 行
**只剩 3 行真找不到**，其余 18 行是匹配器的错，不是库的错。顺带把
`noquote_rows.py` 加 `--include-bad-quote`：存了引文却已知的坏引文（太短/无合成动词）
也计入未完成清单，394 → **397**。

**二、26 行的补证轮。** 397 行重新打分 `265` 行有候选 → `auto` **119** → 打包门
（`cut_si_jobs` 产物身份 + defer + 水印）后 **70** 条 → 第二道门 **27** 条身份确证
→ 独立读者 **26** PASS → 写库 26 行，第三道门 `rows whose existing DOI was
replaced: 0`、`verdict_fail: no`，263/263 条引文都带 `text_file`（DOI→正文或SI→抽取器
→引文这条链从此可机读）。

**三、Crossref 的标题带着 JATS 标记，第二道门因此一直在假失败。**
`10.1002/anie.202218868` 卡在 0.71：Crossref 返回
`H<sub>2</sub>O<sub>2</sub> ...`，而 SI 封面页印的是干净标题。`crossref.py` 新增
`plain_title()`（去标签 + `html.unescape` + 压空白），读缓存和写缓存两侧都过它；
实测 35 个候选 DOI 的确证数 **20 → 24 → 29 → 30**。同时 `_get()` 加了退避重试
（只对 403/429/5xx，`sleep(5*(n+1))`）并把最后一跳异常带回调用方，
`verify_job_doi_identity.py` 于是能区分"问了，没印身份标记"和**"没问成"**：
后者现在写 `crossref-unavailable(HTTP Error 429)`，不再混进 `no_identity_mark`。
这条区分是有代价的——同一 IP 上短名单的网络轮和第二道门撞车，5 行
（idx 141/174/179/613/1123）至今**未判定**，只能在网轮安静后重跑门 2。

**四、`reader_batches.py`：读者批次的唯一来源。** 手工拼读者名单造成过两次事故
（2026-10-30 两位读者评了自己批次外的 idx；2026-10-31 一个已被门 2 挡住的队列被
拿去评审）。新工具读队列 + 门 2 报表，只把**已确证的 DOI** 的作业按 DOI 分组、
`--max-per-batch` 切批，每批写 `_reader_batch_<k>_<tag>.json`，另出 `_reader_brief_<tag>.md`
（含逐行卡片、被门 2 挡住的那张表），`--reader-queue` 再写一份"能评的只有这些"的
子队列。判据行 `verdict_reader_batches: ok|empty`。

**五、无 DOI 线的"先广后精"。** `nodoi_shortlist.py` 给每条无 DOI 行挂**多个**候选
DOI 并打分层：`same-name-row 5 / corpus-making 4 / citation-trail 2 / monomer-pair 1 /
crossref·openalex·epmc 0`，标题命中 6、摘要含本行名 3、摘要含 COF 2、单体对上 ≤4、
综述 −4；离线那半测得 **356 行有候选 / 355 行文本在盘**，网络那半在跑。
`nodoi_hunt.py` 加 `--shortlist`，把第 6 步接成一条链：短名单 → 逐 rank 精评
（`noquote_evidence.py` → `noquote_jobs.py --cut-check --held` → 门 1 dry → 门 2 →
`reader_batches.py`），下载清单落 `_<tag>_download_<date>.txt`。
`noquote_jobs.py` 补 `--held`：被切刀/水印/defer 挡掉的行**连同原因**写进报表，
不再只是打印一次；`sl_download_queue.py`（新）把下载清单直接转成
`fetch_elsevier.py`/`fetch_springer_nature.py` 读的 SI 队列形状，先问 `textindex`
"这篇是不是已经在盘上"，分成开放渠道 / 已在盘 / 需要人三堆。人工清单重跑：
**158 行可点下载 / 8 条先核对 / 176 已在盘**。

**六、r1/r2 的落库。** r1 打包 45 条作业（35 DOI）→ 门 2 确证 30 → 送读者 39 行
→ 过滤 **27 PASS / 7 FAIL / 5 HOLD / 6 未判定**（两位读者在 6 个 FAIL 上完全一致：
402/610/818/910/2519/2578）→ 第四条判据再砍 1 行（idx 960，`NiPc-NH-CoPcF8`，
文档只印 8/17 个数字）→ **写库 26 行**。r2 此前写 2 行。库里
synthesis-verified **814 → 816 → 842**，存引文的行 **437 → 439 → 465**。
第四问这一刀是工具化的：`condition_mismatch.py` 新增 `--emit-queue`，
低过 `--min` 的作业直接写进另一份队列，判据不再只是报表。

**七、371 行待办重测。** 上一轮没写的 371 行重新打分：`auto 93 / review 79 /
conflict 54 / none 128 / defer 7 / fix 6 / 无文本 4`。93 条 auto 经打包门
**44 成队列、49 挂人**——挡它的理由第一次被完整量出来：
`cut_si_jobs` 判"只是被提及" **32**、水印（出版社下载横幅）**8**、自述参照前人 **5**、
图注/报头串扰 **4**。44 条队列的门 2 因与短名单网络轮抢 Crossref 而慢，判定未完。

**八、`verify_evidence.py` 报表里的 `checked_at` 是硬编码的 `'2026-10-28'`**，
每次复核都写着同一天——一条会自我伪造的时间戳。改成 `time.strftime('%Y-%m-%d %H:%M:%S')`。
本轮新工具 `reader_batches.py`、`sl_download_queue.py` 已登记进
`naming_regression.PRODUCERS`（H 段现 43 个脚本），`mirror_scripts.py --apply`
后 `verdict_mirror_in_sync: yes`。

## V3.7ad (2026-10-31) 有权限的那一半不再等人点"保存到哪个文件夹"

1. `session_transfer.py`（新工具，256 行）。机构权限内的正文/SI 只能从用户登录着的
   浏览器里出来，而那个 webview 会弹原生"另存为"，夜里没人点，队列就天亮才动。实测
   证明这个弹窗可以绕过：在文章页内部对 `action/downloadSupplement?doi=...&file=...`
   发同源 `fetch()`，返回 200 / `application/pdf` / 3 410 965 B 且以 `%PDF-1.5` 开头，
   而同一会话抓文章 HTML 仍是 403——所以能搬的是文件端点，不是页面。字节以 base64
   经浏览器工具的 `filePath` 落盘（不进对话），本地这半只负责还原与拒绝。
   `--plan` 从 `_manual_download_sheet_*.json` 派生工作清单（页 URL/文件名/JS），
   `--land` 校验魔数（`%PDF`/`PK`/OLE）与体积下限、拒绝语料已持有同种文本、
   暂存后交 `browser_intake.py` 命名与记账。它自己不命名、不解题、不填凭证。
   `evaluate_script` 单次调用约 15 s 上限：单个 12 268 560 B 的 SI 放得下，
   一篇论文的全部文件在一次 JSON 返回里放不下，故拆成 `LIST_JS`（列链接）+ 每文件一次
   `FILE_JS`。

2. Wiley 批次（当夜无人值守跑完）：19 个 SI 落地、8 个记为 `si-absent`、1 个失败
   （`10.1002/anie.202081161` 的文章页解析到 Frontispiece，`/doi/pdf/` 回 45 KB
   `text/html` 插页，魔数拒绝，重试一次相同）。`extract_new.py --write` 出 15 个缓存
   （`ansa.202300012` 只有 367 字符的 docx 文本；`smll.202070042` 21 976 826 B 的正文
   解析出 0 字符，缓存按规则删除）。

3. 允许没收获，但要把差度量出来：这 19 个 DOI 上本来挂着 35 行，35/35 早已
   synthesis-verified，所以本批 SI 没有解除任何"缺证据"的行；重跑
   `scan_nodoi_corpus.py` 后，新落地 stem 在无 DOI 行上的"造出"命中 = 0，
   19 个里 9 个以"仅被提及"出现——扫描确实读到了它们（文档数 1128→1446，
   "语料里没有"的行 945→822），零是结论不是空转。
   教训已写成代码：本轮我先用 `rec['doi']` 取值，字段其实是 `dois`/`stem`，于是打印了
   一个假的 0；改字段后用"19 个里有 9 个出现在扫描里"这个分母证明测量非空。

4. 第二门现在能问的事变了：把 r1 里当初被 Crossref 429 挡住的 19 条重跑
   `verify_job_doi_identity.py`，18 个 DOI 里 16 个通过（其中 `chem.202100671`、
   `advs.201900547`、4 个 ACS 正文靠"文档自己印出 DOI"，`anie.201912579`、
   `anie.202007895`、`anie.202010398`、`cej.2023.144106`、`jacs.1c13012` 靠 Crossref
   标题第三信号），仍剩 2 个 `no_identity_mark`
   （`10.1021/acs.chemmater.8b02882` 行 613、`10.1021/jacs.9b00543` 行 1123——两个
   `__SI__mu.txt` 首页什么都不印，交人工）。第一门对 17 条拒 1 条（行 1303 引文不逐字）；
   第四判据 `condition_mismatch.py --emit-queue` 又砍 5 条（818、910、960、2519、2578），
   11 条进独立读者门。

5. 两个脚本没有 argparse，于是 `--help` 不是问问题而是干活：`scan_nodoi_corpus.py --help`
   会把 1446 篇文档重扫一遍并覆盖默认产物，`verify_job_doi_identity.py --help` 会重跑默认
   队列和它的 Crossref 查询。两处都加了前置拦截，只打印模块文档后退出（它们是库，
   `import` 不受影响）。

6. 落库与镜像：`mirror_scripts.py --apply` 后 `verdict_mirror_in_sync: yes`
   （3 个脚本，含 `session_transfer.py` 首次进仓库）；`repo_land.py --documents --apply`
   落 38 个文件 63 070 773 B（PDF 经 `.gitattributes` 走 LFS，文本缓存与报告为纯文本）；
   `--db` 同步 13 行差异，全部是 `noquote_20261031` 那一轮，机器与仓库副本现在
   sha256 相同（`03cbc695b77a`）。`naming_regression.py` 三个判据
   `rename_neutral / writer_contract / intake_registered` 均 True。

7. 独立读者对那 11 行的判决是一致的：8 通过 / 3 否决 / 0 挂起，写库 8 行
   （synthesis-verified 842→850，存引文的行 478→486，替换已有 DOI 0 行，
   第三门 `rowdiff_backup.py` 变动行序 = [141, 174, 179, 564, 587, 1066, 1313, 1818]）。
   三位读者共同否决的三行是同一个形状的错误：引文造的是同一段里的另一个材料——
   402 引的是 COF-HNU6 的偶氮单体路线（COF-HNU7 只写"按类似步骤"），
   610 引的是 "Synthesis of TPE-COF-I"，630 引的是毫克级 "Synthesis of COF-DM"
   而行名是 Gram-Level。合并门 `audit_verdict_filter.py` 顺带修了一处：它原先只认
   顶层列表或 `{"rows": [...]}`，读者签名的文件格式 `{"reader","verdicts"}` 会让它
   报 "string indices must be integers"；现在三种形状都认，认不出就说清有哪些键。

8. 610/630 值得单独立一条：它们不是"文献没写"，是**转写文本把图注插进了配方段中间**。
   `10.1021_acs.chemmater.8b00117__main__mu.txt` 里 "Synthesis of TPE-COF-II.
   TPE-4NH2 (2, 9.8 mg, 0.025 mmol) and TPE-4CHO (1, 22.2 mg, 0.05 mmol) were placed
   in a 10 mL" 之后直接接 "Figure 1. Strategy for construction of COFs ..."，
   温度/时间被图注隔在两三段之后；`cut_si_jobs.py SRC=body` 按句子取窗，取到的
   127 字符里没有条件（第一门必然拒），630 取到的 178 字符里还混进了页眉
   "Inorganic Chemistry pubs.acs.org/IC Article https://dx.doi.org/..."。
   按纪律不手工拼引文，两行留在人工清单；要修的是解析层（把 `Figure n.`/页眉块从
   正文段里剥掉再切），这是一条可以被整库度量的缺口，不是这两行的特例。

9. 本轮进人工清单的一共 11 行，来源都可追溯到某个门的产物：读者否决 3
   （402/610/630）、第一门拒逐字 1（1303）、第四判据"文档不印本行数字"5
   （818/910/960/2519/2578）、第二门无身份标记 2（613/1123，两个 `__SI__mu.txt`
   首页什么都不印）。

10. `--help` 这一类隐患被量出来了：`naming_regression.py` 多了一个 K 段
    `verdict_cli_hygiene`。它不看文档也不跑子进程，只扫 `工作_si_main` 的源码：凡是手工
    `sys.argv[sys.argv.index(...)]` 取参、又没 `import argparse` 的脚本，必须带
    `('-h', '--help')` 前置拦截。今天这类脚本有 8 个，全部补了拦截，K 段报
    `hand_parsed: 8 / unguarded: []`，第四个判据进退出码（`return 0` 现在要求四个都真）。
    为什么值得进守卫而不是改完就算：`scan_nodoi_corpus.py --help` 会重扫 1446 篇文档并覆盖
    它的默认产物，`verify_job_doi_identity.py --help` 会重跑默认写队列，
    `build_nodoi_jobs.py --help` 会重建线索队列——"探一下接口"在这三个工具上是副作用。

11. 我自己制造并修好的一处：给 6 个脚本批量插拦截时，对 CRLF 文件同时做了
    `replace('
', '
')` 和 `newline='
'` 写入，得到 328 行 `
`
    结尾的 `cut_si_jobs.py`。`mirror_scripts.py` 报 "repo 322 -> working 656"，
    行数翻倍才暴露问题——它数的是 Python 通用换行的行结束符个数，`` 和 `
` 各算一个，
    所以计数没有错，错的是文件。已按字节把 `
` 归一回 `
`（两个文件），
    重跑切割器确认行为逐字节不变（同一段 127 字符引文、454 句、4 个步骤标题）。
    顺带消掉一条未来会变成语法错误的 `SyntaxWarning`：`head_span` 的文档串里写着
    `^\s*`，改成 raw 文档串后 `compile` 无告警。

12. 克隆复现（commit 之后跑）：`verdict_parity: pass`，两半都过。克隆侧
    `verified rows 850 | verbatim 490 | partial 2`，与本机
    `pdf-si 237 / pdf-body 201 / pdf 50 / epmc 2` 逐字段相等（`EQUAL by_source_status`），
    `repo_lint.py --strict` 在克隆 step 0 即 `verdict_durable: yes`。
    复核新增的失败为零：仍只有 1110 / 1473 / 2304 三行是昨日已知的
    "quote not in cached text"（前两行 `pdf`/`epmc` 无 `text_file`，属遗留标注）。

13. rank 3 收干：短清单第三档 24 对里 22 行仍无 DOI，挂 5 个 DOI。对最新语料扫描逐行问，
    19 行 `not-in-scan`（TpBD-IDE、TpAzo-PC 这类溶剂/机械化学变体，语料里没有把它们当产品
    造出的句子）、1 行 `vetoed-only`、1 行 `mention-only`、`1656 P-CON` 虽
    `corroborated` 但打包门拒（"COF name absent from quote"）、`1845 NKCOF-28`
    `made-uncorroborated`。所以 rank 3 没有可打包的行，22 行全部已有出处可查的拒绝理由。
    另外记一笔进度仪表：`nodoi_shortlist.py --network` 的实时进度不在日志（被缓冲），
    而在它增量写的查询缓存 `_nodoi_shortlist_queries.json`——本次读得 625/1461 个名字已答。
