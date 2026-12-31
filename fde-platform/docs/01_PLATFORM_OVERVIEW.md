# 01｜FDE 平台架构与核心资产详解（Platform Overview）

> **Community Edition（Open-Core 部分开源说明）**：本仓库采用 Apache-2.0 开放 `fde_kernel` 六大插件槽位、`fde_cli.py`、7 套 JSON Schema、3 个核心入门 Skill、Lite 模板与标杆案例 A（电商客服）；其余 8 个进阶/平台 Skill、Full 企业模板库、完整 4D 红队题库及案例 B/C/D 源码保留在 Pro 与企业实战版本中。


> 本文档面向架构师、技术负责人与首次接触本平台的新成员，系统阐述 `fde-platform` 的设计哲学、五类载体分工、九大目录资产清单、运行时内核 API、CLI 命令集与交付模式选型。

---

## 一、核心设计哲学：Core + Overlay 与五类载体协同

### 1.1 为什么采用 Core + Overlay（80% 稳定内核 + 20% 行业适配）
传统 AI 项目交付常见两种极端：要么每个新客户从零复制粘贴、越改越乱；要么把业务规则和提示词硬编码进公共代码库，导致“牵一发而动全身”。

`fde-platform` 采用 **物理隔离的双层结构**：
- **80% 平台托管层（Core）**：配置管理、三张通用治理表、不可篡改审计链、持证人工审批闸口、版本化 RAG 前置过滤、YAML 规则与 FSM 网关、入出站安全护栏、三档灰度与幂等编排、4D 压测与双口径 ROI 评估，以及配套 CLI、Rules、Hooks、Skills、Schemas 与模板库。
- **20% 项目业务层（Overlay）**：仅包含当前客户的 `specs/`（领域模型/FSM/规则/行为契约）、`src/domain/`（客户库表适配器、受控业务工具、意图路由）以及带版本 Frontmatter 的 `data/knowledge/`。
- **版本锁隔离契约（`fde.lock.yaml`）**：由 `fde_cli.py new` 生成的每个项目都携带 `fde.lock.yaml`，记录平台版本号、路径与托管文件 SHA-256 哈希。执行 `sync-platform` 时**仅更新托管区**，绝不触碰 `.agents/skills/project/`、`specs/`、`src/domain/` 与 `deliverables/`。

### 1.2 五类载体协同原则（各司其职，不把所有东西都做成 Skill）

| 载体类型 | 平台对应实现 | 解决什么问题 | 典型代表 |
| :--- | :--- | :--- | :--- |
| **1. 统一轻量 CLI** | [fde_cli.py](../cli/fde_cli.py) | 100% 确定性机械操作：零幻觉、零外部依赖、1 条短命令替代 10 条手工脚本 | `new`、`verify-evidence`、`sync-platform`、`check-purity`、`promote`、`templates` |
| **2. 常驻工程宪法** | [fde-hard-rules.md](../rules/fde-hard-rules.md) | 跨阶段不可违背的全局红线：自动加载，免去每次在 Prompt 里反复粘贴约束 | 只读区禁改、先 Plan 后改、整数分/秒级差、禁造 `trace_id` |
| **3. 提交前防呆守卫** | [pre_commit_guard.py](../hooks/pre_commit_guard.py) | 对高风险误操作做静默兜底拦截 | 拦截 `.env`/`.venv/`/`*.db`、密钥、残留占位符与只读路径修改 |
| **4. 通用能力 Skills** | [skills/](../skills/) | 需要 AI 推理、业务/IT/风控沟通编排、架构设计与代码/文档生成，并在结尾调用 CLI 验真 | 8 个 `core` + 2 个 `platform` + 1 个 `adapter` |
| **5. 人工决策闸口** | 审批与签收节点 | 商业风险与组织权责归属真人：Skill 负责准备证据清单与反事实追问单，人做最终拍板 | MVP 裁剪、Data Owner 口径、`DG-001`、UAT/熔断签字 |

---

## 二、九大目录资产全景图

| 目录 / 文件 | 核心职责 | 关键资产数量 |
| :--- | :--- | :--- |
| [VERSION](../VERSION) & [CHANGELOG.md](../CHANGELOG.md) | 语义化版本控制与演进日志（当前 `2.2.0`） | 2 份元文件 |
| [kernel/](../kernel/pyproject.toml) | 可安装 Python 包 `fde-kernel`（6 大插件槽位，零客户硬编码） | 14 个源码文件 |
| [cli/fde_cli.py](../cli/fde_cli.py) | 纯 Python 标准库统一命令行入口 | 16 个子命令 |
| [skills/](../skills/) | 标准化可执行技能库 | 11 个 `SKILL.md` |
| [rules/](../rules/fde-hard-rules.md) & [hooks/](../hooks/pre_commit_guard.py) | 常驻规则宪法与 Git/工作区防呆守卫 | 2 份守卫资产 |
| [schemas/](../schemas/) | YAML 契约校验 JSON Schema（6 套 Full + 1 套 Lite） | 7 套 Schema |
| [baselines/](../baselines/four_dim_security_baseline.json) | 跨行业通用 4D 安全红线对抗基线集 | 8 条通用基线用例 |
| [blueprints/](../blueprints/) | 新项目蓝图模板 + 4 行业脱敏参考示例 | 5 份蓝图 YAML |
| [templates/](../templates/) | 4 大类通用模板（`code` / `specs` / `docs` / `ops_eval`） | 33 份模板文件 |
| [tests/](../tests/) | 自动化端到端测试集（覆盖 Phase 1/2/3 与文档完整性） | 4 套测试脚本 |

---

## 三、运行时内核 `fde_kernel`（6 大插件槽位与公开 API）

安装方式：`pip install -e ./fde-platform/kernel`（核心仅依赖 Python >= 3.12 标准库，可选安装 `pyyaml`）。

| 插件槽位 | 模块路径 | 导出符号（来自 `fde_kernel`） | 80% 稳定机制 | 20% 项目替换点 |
| :--- | :--- | :--- | :--- | :--- |
| **Slot 1a 配置** | [config.py](../kernel/src/fde_kernel/config.py) | `KernelConfig`, `load_dotenv`, `load_spec_data` | `.env` 安全加载、运行模式与版本参数化 | 项目侧传入 `active_policy_version` 与阈值 |
| **Slot 1b 存储** | [storage.py](../kernel/src/fde_kernel/storage.py) | `GovernanceStorage` | 管理 `service_tickets` / `approval_requests` / `audit_logs` 三张通用治理表 | 通过 `register_domain_schema()` / `seed_table_from_csv()` 挂载业务表 |
| **Slot 2 版本 RAG** | [retriever.py](../kernel/src/fde_kernel/rag/retriever.py) | `VersionedKnowledgeRetriever`, `KnowledgeChunk` | Markdown Frontmatter 解析 + 先按前缀与 `active_version`/`active_status` 硬过滤再打分 | 更换客户制度文档目录与 `doc_id_prefixes` |
| **Slot 3 规则引擎** | [rule_engine.py](../kernel/src/fde_kernel/rules/rule_engine.py) | `DeterministicRuleEngine`, `RuleEvalOutcome`, `elapsed_seconds`, `within_seconds`, `is_below_cents`, `validate_no_fuzzy_words`, `FUZZY_WORDS` | 加载规则 YAML、拦截模糊词、提供秒级差与整数分精度工具 | 通过 `@engine.register("RULE_ID")` 注册业务纯函数 |
| **Slot 4 FSM 网关** | [fsm_gateway.py](../kernel/src/fde_kernel/rules/fsm_gateway.py) | `FSMGateway`, `FSMIllegalTransitionError` | 解析 Full/Lite 状态机、拦截非法跃迁、按当前状态裁剪工具白名单 | 更换项目的对象状态机 YAML |
| **Slot 5 安全护栏** | [guards.py](../kernel/src/fde_kernel/security/guards.py) | `SecurityGuardSuite` | 入站注入检测、403 IDOR `verify_ownership`、出站手机号/身份证/高风险承诺拦截 | 传入 `extra_pii_patterns` / `extra_promise_patterns` |
| **Slot 6a/b 审计审批** | [audit_logger.py](../kernel/src/fde_kernel/audit_logger.py)<br>[decision_gate.py](../kernel/src/fde_kernel/decision_gate.py) | `AuditLogger`, `new_trace_id`, `DecisionGateManager`, `DecisionGateError` | SHA-256 哈希审计链与防篡改核验；持证人工审批闸口 | 通过 `on_decision` 回调更新项目侧业务主单状态 |
| **Slot 6c 受控编排** | [base.py](../kernel/src/fde_kernel/orchestration/base.py) | `ControlledAgentShell`, `SessionContext`, `ensure_fsm_tool_allowed` | `human_only` 一键熔断、`copilot` 草稿与二次确认护栏、`auto`、`(session_id, message_id)` 幂等防重 | 传入领域 `DomainTurnHandler` |
| **Slot 6d 评测 ROI** | [harness.py](../kernel/src/fde_kernel/eval/harness.py) | `run_4d_suite`, `calculate_dual_caliber_net_roi` | 4D 全维压测（安全/规则双百门禁 + 真 `trace_id`）与扣足 5 项成本的双口径净 ROI | 接入领域 4D 用例集与试点遥测口径 |

---

## 四、统一命令行 `fde_cli.py`（16 个子命令全览）

### 4.1 平台生命周期与模板管理（5 个）
1. `new`：基于平台生成新项目（`--mode lite|full|bootcamp`，支持 4 类适配器，自动写入 `fde.lock.yaml`）。
2. `sync-platform`：安全升级下游项目托管区（默认 `--dry-run`，加 `--apply` 生效，绝不修改项目业务层）。
3. `check-purity`：扫描候选文件是否含客户名、实体前缀、未脱敏手机号、密钥、占位符（`--strict`）或缺失 Skill Frontmatter。
4. `promote`：先过 `check-purity --strict`，再打包脱敏资产并自动生成 `PROMOTION_RFC.md` 供平台评审合入。
5. `templates`：`list` 查看 4 大类 33 份通用模板，`copy` 按分类与档位安全复制到项目目录（不覆盖已存在文件）。

### 4.2 多需求确定性取证（1 个）
6. `verify-evidence`：扫描原始 CSV（行数、均值、最大/最小值、分布、缺失、脏标记）与制度文档 Frontmatter 版本冲突，结合 `requirements_intake.json` 裁决输出 `evidence_register.json` 与 `fact_evidence_list.md`（`FACT` / `CONFLICT` / `ASSUMPTION` / `UNKNOWN`）。

### 4.3 项目与 7 天实战营快捷指令（10 个）
7. `status`：检查工程环境、平台版本锁与 Day 0–Day 6 完成度。
8. `init`：安全创建标准目录树并安装常驻规则。
9. `mount`：按天安全装入素材包（自动跳过已有配置与成果，Day 3 自动同步 `specs/*.yaml`）。
10. `scaffold`：按步骤安全复制空白模板（不覆盖已编辑文件）。
11. `check`：统一调度 `check_day0_setup.py` 与 `check_day1..6_deliverables.py`。
12. `gate`：自动补全路径参数运行 `gate_check.py`（`1..5` 或 `all`）。
13. `db-reset`：一键重置并灌入 `starter/` 8 张 SQLite 种子表。
14. `eval4d`：以 `LLM_MODE=mock` 运行 4D 对抗压测并汇总报告。
15. `roi`：串联试点遥测聚合与双口径 ROI 精算。
16. `checkpoint`：一键执行当日 `check` + `gate` + `pre_commit_guard.py`，输出可粘贴的 Task Log 片段与推荐 `git tag` 命令。

---

## 五、11 个标准化 Skills 全景

### 5.1 8 个跨行业通用能力 Skill（`skills/core/`，零客户硬编码）
- [fde-project-bootstrap](../skills/core/fde-project-bootstrap/SKILL.md)：项目建仓、`AGENTS.md`/`.env`/`.gitignore` 与 Python >= 3.12 环境就绪。
- [fde-discovery-modeling](../skills/core/fde-discovery-modeling/SKILL.md)：多需求归集 → `verify-evidence` 确定性取证 → `CONFLICT`/`UNKNOWN` 澄清停顿 → 场景筛选与 `DG-*` 权责 → 标量外键/整数分本体与 FSM。
- [fde-data-rules-spec](../skills/README.md)：非破坏探数、5D 就绪度、反事实追问消灭模糊规则、三链路受控工具契约、1 页 PRD 单一真相源冻结。
- [fde-arch-plan](../skills/README.md)：To-Be 流程、分层架构与 6 层控面、ADR 选型权衡、带文件白名单的正交开发计划。
- [fde-spec-driven-dev](../skills/core/fde-spec-driven-dev/SKILL.md)：单 Task 6 步编码闭环（最小 Context → Plan 白名单停顿确认 → 最小编码 → 边界单测 → 原样汇报机检）。
- [fde-redteam-audit](../skills/README.md)：E2E 故障注入、7 项安全防线源码 `file:line` 取证、4D 压测 L1–L6 归因、绑定真实 `trace_id`。
- [fde-rollout-telemetry-roi](../skills/README.md)：四阶段灰度与 5 秒 `human_only` 熔断、UAT 映射、遥测聚合、扣足 5 项成本的双口径净 ROI。
- [fde-asset-reuse-defense](../skills/README.md)：内核纯度审计、资产沉淀三件套、Bad Case 反哺、4 幕路演对齐与 1v1 源码口试模拟考官。

### 5.2 2 个平台生命周期元 Skill（`skills/platform/`） + 1 个场景适配器（`skills/adapters/`）
- [fde-project-generator](../skills/README.md)：对话采集新项目模式与适配器参数，调用 `fde_cli.py new` 派生下游工程。
- [fde-upstream-promoter](../skills/README.md)：梳理 `upstream_candidates/`，剥离客户词并参数化后跑 `check-purity --strict` 与 `promote` 打包 RFC。
- [fde-bootcamp-coach](../skills/README.md)：7 天实战营日程导航器，串联 `status` → `mount`/`scaffold` → 路由 `core` Skill → `checkpoint`。

---

## 六、交付模式与企业适配器选型指南

| 维度 | `lite`（轻量敏捷版） | `full`（企业完整版） | `bootcamp`（7 天教学演练版） |
| :--- | :--- | :--- | :--- |
| **适用场景** | 单业务域、1–2 个 MVP 场景、1–3 人、1–3 周快速上线 | 多系统联调、3+ 场景、需完整六体归档与三方会签 | 7 天标准训练营教学与个人/团队走查考核 |
| **托管 Schema** | [lite_spec.schema.json](../schemas/lite_spec.schema.json) | 全套 7 份 JSON Schema | 全套 7 份 JSON Schema |
| **推荐文档模板** | [templates/docs/lite/](../templates/docs/lite/)（3 件合册） | [templates/docs/full/](../templates/docs/README.md)（12 件完整归档） | 配合每日 `scaffold` 按步生成 |
| **预装 Skills** | 8 `core` + 2 `platform` | 8 `core` + 2 `platform` | 8 `core` + 2 `platform` + `fde-bootcamp-coach` |

**4 种企业接入适配器（`--adapter`）**：
- `standard_api`：客户具备标准 REST/GraphQL/SQL 接口，直接通过受控工具访问；
- `local_private_engine`：客户要求内网私有化模型或本地隔离运行；
- `browser_bridge`：无开放 API 的遗留系统，通过受控浏览器桥接采集与协同；
- `im_multi_agent`：面向企微/飞书/钉钉等多角色协同与人工审核确认流。
