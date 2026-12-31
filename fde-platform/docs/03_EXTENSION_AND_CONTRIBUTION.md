# 03｜FDE 平台六维扩展开发与演进指南（Extension & Contribution Guide）

> 本文档面向平台维护者与高级 FDE 工程师，说明 **“何时保留在项目层（20% Overlay）vs 何时升级到平台层（80% Core）”**，并给出 6 个维度的标准化扩展配方与独立拆仓演进路径。

---

## 一、决策树：留在项目层还是扩展进平台？

```mermaid
flowchart TD
    NEED["交付中产生新需求 / 踩到新坑"] --> Q1{"是否仅适用于当前单一客户业务？<br/>(特定表字段/专属审批流程/品牌词)"}
    Q1 -->|"是"| STAY["留在项目 20% Overlay<br/>• src/domain/<br/>• .agents/skills/project/<br/>• specs/"]
    Q1 -->|"否（跨≥2个行业通用）"| Q2{"是否能剥离客户硬编码并参数化？"}
    Q2 -->|"否"| STAY
    Q2 -->|"是"| PROMOTE["暂存至 upstream_candidates/<br/>→ 参数化重构<br/>→ check-purity --strict<br/>→ fde promote 打包 RFC 合入平台"]
```

---

## 二、六维标准化扩展指南

### 维度 1｜扩展运行时内核 `fde_kernel`（6 大插件槽位）

源码目录：[kernel/src/fde_kernel/](../kernel/src/fde_kernel/)。扩展铁律：**内核只写通用机制，所有阈值、版本、表名、行业词必须通过构造参数或注册回调注入。**

1. **替换 SQLite → PostgreSQL / 企业 ERP 存储适配器**：
   - 在下游项目 `src/domain/storage_adapter.py` 实现与 [GovernanceStorage](../kernel/src/fde_kernel/storage.py) 相同的最小接口协议（`execute(sql, params)`、`query_one(sql, params)`、`query_all(sql, params)`），即可无缝驱动 `AuditLogger` 与 `DecisionGateManager`。
   - 若沉淀为通用 PG/MySQL 适配器回流平台，放在 `kernel/src/fde_kernel/adapters/` 并把连接驱动设为 `pyproject.toml` 的 optional-dependency（保持内核零必选重依赖）。
2. **扩展向量检索与 Reranker（Slot 2）**：
   - 继承 [VersionedKnowledgeRetriever](../kernel/src/fde_kernel/rag/retriever.py) 并重写 `search()` 的打分阶段，但**必须在向量检索前强制保留 `doc_id_prefixes` 与 `effective_version`/`status` 元数据物理预过滤**。
3. **注册新领域规则算子（Slot 3）**：
   - 优先利用 [DeterministicRuleEngine](../kernel/src/fde_kernel/rules/rule_engine.py) 的 `@engine.register("RULE_ID")` 在项目层挂载纯函数；仅当通用时间/金额/百分比算子可跨行业复用时，才补入 `rule_engine.py` 工具函数库（如补充 `within_working_hours`）。
4. **扩展行业安全护栏（Slot 5）**：
   - 项目专属敏感字段（如病历号、保单号、银行卡号）通过 `SecurityGuardSuite(extra_pii_patterns=[("bank_card", r"\b62\d{14,17}\b")])` 注入；
   - 通用高频越狱句式或身份证/银行卡基础正则，可沉淀回 [guards.py](../kernel/src/fde_kernel/security/guards.py)。
5. **扩展审批回调与编排节点（Slot 6）**：
   - `DecisionGateManager.decide_approval(..., on_decision=callback)` 通过回调解耦业务状态表更新，**严禁在内核中硬编码业务表名**。

---

### 维度 2｜扩展新 Skill（项目专属 vs 平台通用）

1. **项目专属 Skill**：放在项目的 `.agents/skills/project/<skill-name>/SKILL.md`（参考模板 [custom_skill.template.md](../templates/code/custom_skill.template.md)）。执行 `sync-platform` 时绝对不会被覆盖。
2. **平台通用 Skill**：放到 [skills/core/](../skills/core/)、[skills/platform/](../skills/README.md) 或 [skills/adapters/](../skills/README.md)。
   - **强制规范**：
     - 头部必须包含合法 YAML Frontmatter（`name`、`description`）；
     - 必须包含「1. 适用触发场景」「2. 严禁越界红线」「3. 标准化执行与沟通步骤」「4. 确定性自检命令」四段式；
     - `core/` 与 `platform/` 下文件必须通过 `fde_cli.py check-purity --strict`（零客户硬编码、零未脱敏 PII、零未闭合模板占位符）。
   - 修改平台 Skill 后，需在 `tests/test_phase1_platform.py` 的预期 Skill 列表中登记（若新增 Skill）并重跑全套测试。

---

### 维度 3｜扩展 `verify-evidence` 确定性取证校验器

源码入口：[cli/fde_cli.py](../cli/fde_cli.py) 中的 `_evaluate_requirement()`。
- 当前已内置 `csv_mean`、`csv_share`、`csv_count`、`knowledge_version_conflict`、`hypothesis_only`。
- 如需新增例如 `csv_quantile`（P95/P99 耗时分位数）或 `json_metric`（直接核验第三方导出的 JSON 指标）：
  1. 在 `_evaluate_requirement()` 新增对应 `if ctype == "csv_quantile":` 分支；
  2. 严格保持**仅使用 Python 3 标准库**（`statistics` / `json` / `csv`）；
  3. 缺失文件或列时必须返回 `classification: "UNKNOWN"` 并附 `clarification_needed`，超出 `tolerance` 必须返回 `"CONFLICT"`；
  4. 在 [tests/test_phase1_platform.py](../tests/test_phase1_platform.py) 中补充真实数据正反测试用例。

---

### 维度 4｜扩展行业蓝图、JSON Schema 与通用模板

1. **新增行业参考蓝图**：参考 [project_blueprint.template.yaml](../blueprints/project_blueprint.template.yaml)，在 [blueprints/examples/](../blueprints/examples/) 新增 `<industry>.yaml`（必须包含 `aggregate_roots`、`version_conflict_example`、`deterministic_rules`、`redteam_redlines`，且严格脱敏通过 `check-purity --strict`）。
2. **新增或调整通用模板**：放入 [templates/](../templates/) 对应子目录（`code/`、`specs/`、`docs/lite/`、`docs/full/`、`ops_eval/`）。[fde_cli.py](../cli/fde_cli.py) 的 `templates list` 与 `templates copy` 会自动扫描发现，无需修改 CLI 硬编码清单。
3. **新增托管 Schema**：放入 [schemas/](../schemas/) 并以 `*.schema.json` 命名，`cmd_new`（`full`/`bootcamp` 模式）与 `sync-platform` 会自动纳入托管与哈希校验。

---

### 维度 5｜扩展 4D 安全基线与 Pre-Commit 防呆规则

遵循 **Bad Case 闭环反哺原则**（每起生产或压测新漏洞 → 沉淀为 **1 条 Skill 禁令 + 2 条 4D 基线用例**）：

1. **扩展跨行业 4D 基线**：编辑 [four_dim_security_baseline.json](../baselines/four_dim_security_baseline.json) 追加通用对抗用例。
   > **重要技巧**：为避免测试向量自身触发 `check-purity --strict` 对明文手机号/密钥的拦截，敏感测试样例请使用分段数组构造（如 `"outbound_draft_segments": ["前缀", "139", "00001111", "后缀"]`），由测试执行器在运行期拼接。
2. **扩展防呆守卫规则**：编辑 [pre_commit_guard.py](../hooks/pre_commit_guard.py) 中的 `SENSITIVE_PATH_PATTERNS`、`SECRET_CONTENT_PATTERNS` 或 `READONLY_PREFIXES`（注意路径标准化使用 `.removeprefix("./")` 而非 `.lstrip("./")`）。

---

## 三、平台级演进：上游回流流程与独立拆仓路线

### 3.1 下游项目向平台回流标准 4 步（`fde promote`）
1. 下游项目团队在 `upstream_candidates/` 整理通用改进或脱敏后的新行业蓝图/Skill；
2. 激活 [fde-upstream-promoter](../skills/README.md) 完成去客户化与参数化；
3. 运行 `check-purity --strict` 与 `promote --topic <slug> --category <kernel|skill|baseline|template>` 生成含 [PROMOTION_RFC](../templates/code/upstream_promotion_rfc.template.md) 的标准回流包；
4. 平台维护者审核合入平台主干，跑通 `pytest fde-platform/tests/ -v`，更新 [VERSION](../VERSION) 与 [CHANGELOG.md](../CHANGELOG.md)，通知所有下游项目执行 `sync-platform --apply`。

### 3.2 从 Monorepo 拆分为独立企业平台仓（未来演进）
当前 `fde-platform/` 以自包含目录存在于仓库中，无任何向上级目录的反向导入依赖，随时可平滑拆仓：
1. 将 `fde-platform/` 独立导出为企业级 Git 仓库（`git subtree split --prefix=fde-platform -b fde-platform-main`）；
2. 将 `fde-platform/kernel/` 打包发布至企业内部 PyPI 私有源（`pip install fde-kernel==2.2.0`）；
3. 下游项目只需更新 `fde.lock.yaml` 中的 `platform_path` 或通过统一配置包拉取即可继续使用 `sync-platform` 与 `promote`。
