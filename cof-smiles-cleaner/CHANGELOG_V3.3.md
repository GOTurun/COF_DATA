# V3.3 变更日志 (2026-09-08 至 2026-09-10)

## 核心成果

### 1. SMILES 质量控制系统
- **RDKit 验证 gate**：`smiles_dict.py::is_valid_complete_smiles()` 现拦截所有自由基片段、累积双键、不可解析 SMILES
- **金属配合物 allowlist**：Cu²⁺/Co²⁺/Fe³⁺/B/Si 等 d-block 金属与类金属元素的自由基电子被视为合法（卟啉、酞菁、盐均通过）
- **benzyne 误报修复**：从过于宽泛的 `C1=C[CF]=C` 收窄至精确 `C1=CC=C=C=C1` 模式，消除 TTF/苯并噻二唑等芳环化合物误判
- **毒化缓存清空**：pubchem_cache 8 条 + opsin_cache 45 条自由基片段查询结果已标 null，stage_lookup 重建时将通过修正后 gate 重新查询

**审计结果**：
- 检查 10,033 个 SMILES 字段
- 识别 296 个无效条目（293 bracketed-radical + 3 cumulated-double-bond）
- benzyne 假阳性从 360 降至 0
- rdkit-radical 假阳性从 42 降至 0（金属配合物正常）

### 2. DOI 人工审核体系
**文件**：`reviewed_doi_overrides.json` + `record_repairs.json`

**reviewed_doi_overrides.json** (10 条审核)：
- **verified (2)**：COF-808 (10.1002/anie.201909020)、TPB-TP-COF (1) (10.1021/jacs.6b08377)
- **rejected (6)**：TAPT-COF ×2、g-C3N4@COF、COF-SO3H ×2、COFilm（摘要提及≠合成该配方）
- **unresolved (3)**：TP-Por CON、TPB-TP-COF ×2（单体/配方矛盾，待正文级反查）

**record_repairs.json** (6 条修复)：
- **applied (3)**：TAPT SMILES 修正、COF-808 L-3C SMILES 重建、COF-808 溶剂字段去重
- **pending (3)**：TAPT/DPP2/TpBDH 用量小数点异常（待 SI 确认）

**管道集成**：
- `resolve_dois.py`：manual/verified DOI 写入 doi_map（source=manual，不被重评分覆盖）
- `regrade_cache.py`：跳过 manual/verified 条目，防止审核结论降级
- `apply_dois.py`：record-level overlay 应用，新增 paper_status/paper_review_id/paper_evidence 字段

### 3. 用量交叉审计
**方法**：对所有含 mg+mmol 的配体用量，用 RDKit MW 交叉验证 `mg ≈ mmol × MW`

**结果**：
- 检查 1,804 条配体用量
- 标记 263 条 ratio <0.5 或 >2.0 的异常
- **80 条真实候选**（SMILES 有效但用量矛盾）→ 大部分为小数点错位（×10、×4 倍数）
- **183 条假阳性**（SMILES 仍为自由基片段导致 MW 极低）→ 待 SMILES 重建后消失

高置信度用量错误（已写入 record_repairs pending）：
- TAPT-COF: 141.2 mg / 0.04 mmol（应为 0.4 mmol）
- TpBDH: 210 mg / 0.3 mmol（应为 ~1.26 mmol）
- DPP2-HHTP-COF: 25.02 mg / 0.153 mmol（应为 0.0766 mmol 或 mg 为 50）

### 4. 论文下载补充
- 尝试下载 17 个新 DOI（标题命中但 V3.2 遗漏）
- 实际触发 104 个 DOI 重试（包含旧 blocked 条目）
- **成功 1 篇**（其余均为 PolyU 无订阅出版社）
- 确认剩余 103 篇无法通过 EZproxy 获取

### 5. 脚本同步
已同步至 `_repo/cof-smiles-cleaner/scripts/`：
- `smiles_dict.py`（gate 修正 + metal allowlist）
- `add_smiles.py`（gate 集成到 4 层 lookup）
- `apply_dois.py`（overlay 应用逻辑）
- `resolve_dois.py`（manual DOI 保护 + 摘要命中警示）
- `regrade_cache.py`（manual 条目跳过）
- `reviewed_doi_overrides.json` + `record_repairs.json`

## 待处理项

### 高优先级
1. **SMILES 全量重建**：运行 `add_smiles.py stage_lookup` 以：
   - 通过修正后 clean_query（不再提取取代基）+ gate（拦截自由基）重新查询 53 个已 nulled 缓存键
   - 为 curated 正确 SMILES（TAPT/TAPB/COF-808 L-3C）写入 `SMILES_DICT`，确保字典优先级生效
   - 重建派生文件链：lookup → build_complexes → resolve_metal_complexes → apply → apply_dois

2. **unresolved DOI 反查**：
   - TP-Por CON：检索是否存在 TPP-OH4+PBDA 同名论文；确认 10.1021/acsami.1c10031（二硼酸卟啉+HHTP）是否为单体误录
   - TPB-TP-COF ×2：正文级确认 Nat. Chem. 2015 / Chem. Commun. 2016 原始路线并回填

3. **pending 用量修复证据收集**：
   - 找到 TAPT-COF、DPP2-HHTP-COF、TpBDH 对应论文 SI
   - 验证修复假设后将 status 改为 applied 并写入 new_value

### 中优先级
4. **摘要命中批量审核**：718 条 abstract-match 条目（431 unique DOI）中，570 已下载 PDF → 可运行三角色审计管道验证
5. **GitHub 推送**：`git push github main`（需用户代理，直连超时）
6. **OpenAlex 配额恢复**：继续 daily cron 补查（已 644/2430，剩余 1786）

### 低优先级
7. **quantity_audit 假阳性清理**：SMILES 重建后重新运行，过滤掉 183 条因片段 MW 过低导致的误报
8. **TPB-TP-COF 3-record 去重**：确认 DOI 分配后评估是否需要合并重复记录

## 文件清单

### 新增审计报告
- `smiles_quality_audit.json` (296 issues, 57 KB)
- `quantity_audit.json` (263 issues, 72 KB)
- `pubchem_cache.json.bak_20260908` (备份)
- `opsin_cache.json.bak_20260908` (备份)

### 人工审核层
- `reviewed_doi_overrides.json` (10 reviews, 6.1 KB)
- `record_repairs.json` (6 repairs, 3.3 KB)

### 已修改脚本
- `smiles_dict.py`：+120 行（gate + metal allowlist + substituent filter）
- `add_smiles.py`：gate 集成至 stage_lookup 4 层
- `apply_dois.py`：完全重写，overlay 匹配 + 新增 paper_* 字段
- `resolve_dois.py`：manual DOI 保护 + 输出注释更新
- `regrade_cache.py`：manual 跳过逻辑

## 验证清单

V3.3 提交前必须完成：
- [ ] COF-808 审计回归：`ligands[1].smiles` 已修正，`solvents` 已去重
- [ ] TAPT-COF 审计回归：`ligands[1].smiles` 已修正
- [ ] 8 MATCH 条目 DOI 未变
- [ ] 6 rejected 条目 `paper_doi=null`，`paper_status='rejected'`
- [ ] manual DOI 在 `resolve_dois.py` 和 `regrade_cache.py` 多次运行后仍保持不变
- [ ] pubchem/opsin 缓存已清空 53 条毒化键
- [ ] smiles_dict.py benzyne 正则已收窄
- [ ] 脚本已同步至 `_repo/cof-smiles-cleaner/scripts/`

---

**版本标识**：V3.3  
**构建日期**：2026-09-10  
**主要贡献者**：Claude Sonnet 4.6 + 用户审核
