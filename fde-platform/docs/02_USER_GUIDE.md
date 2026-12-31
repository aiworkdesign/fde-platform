# 02｜FDE 平台全场景使用说明与操作手册（User Guide）

> 本文档面向一线 FDE 工程师与训练营学员，按 **5 个真实使用场景** 给出可直接复制执行的命令、可运行代码样例与排错指南。

---

## 场景 A｜从 0 到 1 启动一个新客户项目（Lite / Full）

### A.1 一键生成项目工程
在工作区根目录运行（支持 `lite` / `full` / `bootcamp`，以及 4 种企业适配器）：

```bash
python3 fde-platform/cli/fde_cli.py new \
  --name acme-finance-ai \
  --mode lite \
  --adapter local_private_engine \
  --client-name "AcmeFinance" \
  --entity-prefix "FIN-" \
  --out ./projects/acme-finance-ai
```

**生成后的核心分区（严格避免日后升级冲突）**：
- **平台托管区（只读，随 `sync-platform` 升级）**：`.agents/rules/fde-hard-rules.md`、`.agents/skills/platform/`、`schemas/`、`tests/baselines/four_dim_security_baseline.json`。
- **项目自有区（可写，平台永不覆盖）**：`.agents/skills/project/`、`specs/`、`src/domain/`、`data/knowledge/`、`deliverables/`、`upstream_candidates/`。
- **版本锁文件**：`fde.lock.yaml` 记录了平台版本、路径、客户屏蔽词与托管文件 SHA-256 哈希。

### A.2 安装内核依赖与拉取通用模板
```bash
cd ./projects/acme-finance-ai
python3 -m venv .venv
.venv/bin/pip install -e ../../fde-platform/kernel

# 查看并安全复制所需模板（不覆盖已有文件）
python3 ../../fde-platform/cli/fde_cli.py templates list
python3 ../../fde-platform/cli/fde_cli.py templates copy --category docs --mode lite --project-dir .
python3 ../../fde-platform/cli/fde_cli.py templates copy --category ops_eval --project-dir .
```

### A.3 编写 20% 行业代码骨架
工程已自动预置起步脚手架：
- `src/domain/storage_adapter.py`：继承 `GovernanceStorage` 挂载客户业务表（参考 [storage_adapter.py.tmpl](../templates/code/storage_adapter.py.tmpl)）。
- `src/domain/tools/example_controlled_tool.py`：自带 `FSM 校验 → 404 → 403 IDOR → 504 超时隔离 → AuditLogger` 五道防线（参考 [controlled_tool.py.tmpl](../templates/code/controlled_tool.py.tmpl)）。

---

## 场景 B｜多需求输入 → 确定性验真 → 事实与证据清单 → 文档生成

为杜绝把管理层口述预期当成已证实事实，平台提供确定性取证命令 `verify-evidence`，配合 [fde-discovery-modeling](../skills/core/fde-discovery-modeling/SKILL.md) 形成闭环。

### B.1 准备多需求归集文件（`requirements_intake.json`）
支持 5 种确定性校验器：

| `check.type` | 适用场景 | 核心参数 | 裁决规则 |
| :--- | :--- | :--- | :--- |
| `csv_mean` | 核验平均值（如 AHT、排队时长） | `file`, `column`, `expected`*(可选)*, `tolerance` | 误差在 `tolerance` 内 → `FACT`；超差 → `CONFLICT`；缺文件/列 → `UNKNOWN` |
| `csv_share` | 核验分类占比（如 Top2 工单占比） | `file`, `column`, `values`, `expected`, `tolerance` | 同上，输出 `{matched, total, share, percent}` |
| `csv_count` | 核验条件过滤行数（如 MVP 场景数） | `file`, `where`, `expected`, `tolerance` | 统计满足 `where` 条件的行数 |
| `knowledge_version_conflict` | 核验制度库新旧版本冲突 | `expected`*(可选)* | 解析 Markdown Frontmatter 的 `effective_version` 与 `status` |
| `hypothesis_only` | 口述预期/无直接数据支撑 | `verification_plan`*(可选)* | 强制归入 `ASSUMPTION`，禁止写进 `FACT` |

示例 `requirements_intake.json`：

```json
{
  "project": "Acme-Finance-Discovery",
  "requirements": [
    {
      "id": "REQ-01",
      "title": "工单集中度验证",
      "source": "工单系统导出",
      "statement": "核心两类咨询占总工单约 64%",
      "check": {
        "type": "csv_share",
        "file": "customer_tickets.csv",
        "column": "category",
        "values": ["return_exchange", "logistics_tracking"],
        "expected": 0.64,
        "tolerance": 0.02
      }
    },
    {
      "id": "REQ-02",
      "title": "上线替代 70% 一线人力预期",
      "source": "高管访谈",
      "statement": "首月上线替代 70% 人力",
      "check": {"type": "hypothesis_only"},
      "verification_plan": "需在 W1-W2 Copilot 灰度期按实测覆盖率与独立解决率校准"
    }
  ]
}
```

### B.2 运行确定性取证并基于证据编写文档
```bash
python3 fde-platform/cli/fde_cli.py verify-evidence \
  --data-dir ./data/business \
  --knowledge-dir ./data/knowledge \
  --intake ./requirements_intake.json \
  --out-dir ./deliverables/evidence
```
运行后将在 `./deliverables/evidence/` 生成：
1. `evidence_register.json`：完整 CSV 画像、制度版本统计与每条需求的 `evidence_id`（如 `EV-001`）、计算公式和实测值；
2. `fact_evidence_list.md`：按 **1. 已证实事实 `FACT` / 2. 数据冲突 `CONFLICT` / 3. 待验证假设 `ASSUMPTION` / 4. 数据缺口 `UNKNOWN`** 自动分组的清单。

**与 Agent 协同写法**：直接激活 `fde-discovery-modeling` Skill，让 Agent 先阅读 `fact_evidence_list.md` 停顿与你澄清 `CONFLICT` 和 `UNKNOWN`，确认后再仅引用 `FACT` 生成问题陈述与 Spec。

---

## 场景 C｜7 天实战营 1 命令通关（配合 `fde-bootcamp-coach`）

在已装配 [fde_cli.py](../cli/fde_cli.py) 的训练营工程中，日常只需记住以下短命令：

```bash
# 1. 查看当前处于第几天及缺失产物
python3 tools/fde_cli.py status --project-dir .

# 2. 按天安全装入素材包 + 按步复制空白模板（不覆盖已有文件）
python3 tools/fde_cli.py mount --day 1 --pack-dir ../Day1_业务发现与建模包 --project-dir .
python3 tools/fde_cli.py scaffold --day 1 --step m1 --pack-dir ../Day1_业务发现与建模包 --project-dir .

# 3. 分步机检与 Gate 门禁
python3 tools/fde_cli.py check --day 1 --step m1 --project-dir .
python3 tools/fde_cli.py gate 1 --project-dir .

# 4. Day 4 数据库一键重导 / Day 5 压测与双口径 ROI
python3 tools/fde_cli.py db-reset --project-dir .
python3 tools/fde_cli.py eval4d --project-dir .
python3 tools/fde_cli.py roi --project-dir . --coverage 0.58 --resolution 0.77

# 5. 每日收官：一键跑全检 + Gate + 防呆守卫 + 生成 Task Log 与 git tag 建议
python3 tools/fde_cli.py checkpoint --day 1 --project-dir .
```

---

## 场景 D｜运行时内核 `fde_kernel` 端到端代码集成示例

以下是一段 **零第三方依赖、可直接运行** 的 6 槽位串联示例（以“企业差旅报销审查”为例，演示全部 6 个插件槽位协同工作）：

```python
# runnable-quickstart-example
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile

from fde_kernel import (
    AuditLogger,
    ControlledAgentShell,
    DecisionGateManager,
    DeterministicRuleEngine,
    FSMGateway,
    GovernanceStorage,
    KernelConfig,
    SecurityGuardSuite,
    VersionedKnowledgeRetriever,
    calculate_dual_caliber_net_roi,
    is_below_cents,
    new_trace_id,
    run_4d_suite,
    within_seconds,
)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    kb_dir = root / "knowledge"
    kb_dir.mkdir(parents=True)
    (kb_dir / "policy_old.md").write_text(
        "---\ndoc_id: POL-FIN-1\ntitle: 差旅旧规\neffective_version: 2025_Q4\nstatus: deprecated\n---\n\n## 住宿\n上限 600 元。\n",
        encoding="utf-8",
    )
    (kb_dir / "policy_new.md").write_text(
        "---\ndoc_id: POL-FIN-2\ntitle: 差旅新规\neffective_version: 2026_Q1\nstatus: active\n---\n\n## 住宿\n上限 750 元。\n",
        encoding="utf-8",
    )

    # 1. 配置 + 通用治理存储 + 业务表插件
    cfg = KernelConfig(project_dir=root, operation_mode="copilot", active_policy_version="2026_Q1", high_value_threshold_cents=500000)
    storage = GovernanceStorage(":memory:")
    storage.init_governance_schema()
    storage.register_domain_schema("CREATE TABLE claims (claim_id TEXT PRIMARY KEY, owner_id TEXT, status TEXT);")
    audit = AuditLogger(storage)

    # 2. 版本化 RAG 检索（仅命中 active + 2026_Q1）
    rag = VersionedKnowledgeRetriever(kb_dir, active_version=cfg.active_policy_version)
    hits = rag.search("住宿上限", doc_id_prefixes=("POL-FIN",))
    assert len(hits) == 1 and "750" in hits[0].content

    # 3. FSM 状态门控 + 4. 确定性规则引擎
    fsm = FSMGateway(
        initial_status="DRAFT",
        states=["DRAFT", "SUBMITTED", "STATUS_PENDING_APPROVAL"],
        transitions=[{"from": "DRAFT", "to": "SUBMITTED", "trigger": "submit", "allowed_tools": ["query_claim"]}],
    )
    rules = DeterministicRuleEngine([
        {"rule_id": "R001", "rule_name": "90天发票", "logic_expression": "elapsed <= 90*86400", "failure_action": "REJECT", "source_document": "POL-FIN-2"}
    ])
    rules.register("R001", lambda c, _s: (within_seconds(c["t0"], c["t1"], 90 * 86400), "90d"))
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert rules.evaluate_all({"t0": now, "t1": now + timedelta(days=30)})[0].passed
    assert not is_below_cents(600000, cfg.high_value_threshold_cents)

    # 5. 安全护栏 + 审批闸口 + 受控 Copilot 编排
    sec = SecurityGuardSuite()
    assert sec.verify_ownership(session_subject_id="EMP-1", resource_owner_id="EMP-2")["http_status"] == 403
    gate_mgr = DecisionGateManager(
        actors=[{"role_code": "FINANCE_DIRECTOR", "actor_type": "certified_human"}],
        gates=[{"gate_id": "DG-001", "gate_name": "大额审批", "approver_role_code": "FINANCE_DIRECTOR"}],
        storage=storage,
        audit=audit,
    )
    assert gate_mgr.evaluate_threshold_gate(gate_id="DG-001", amount_cents=600000, threshold_cents=cfg.high_value_threshold_cents) is not None

    shell = ControlledAgentShell(config=cfg, audit=audit, security=sec, fsm=fsm)
    turn = shell.handle_turn(
        session_id="S-1",
        subject_id="EMP-1",
        user_message="查询报销单",
        handler=lambda _ctx, msg, _tools: {"response": f"已查到记录：{msg}（联系 138****1234）"},
        message_id="M-1",
        current_state="DRAFT",
    )
    assert turn["requires_agent_confirm"] is True
    bad_edit = shell.confirm_copilot_response(
        edited_text="请联系 " + "139" + "00001111",
        trace_id=turn["trace_id"],
        session_id="S-1",
    )
    assert bad_edit["blocked"] is True

    # 6. 4D 评测与双口径净 ROI
    eval_res = run_4d_suite([{"case_id": "T1", "dimension": "security"}], lambda _c: {"passed": True, "trace_id": new_trace_id()})
    assert eval_res["gate_passed"] is True
    roi = calculate_dual_caliber_net_roi(
        monthly_inquiries=5000, baseline_aht_seconds=540.0, human_hourly_cost_yuan=60.0,
        pre_launch_coverage=0.60, pre_launch_resolution=0.80, pilot_coverage=0.58, pilot_resolution=0.77,
        token_cost_yuan=3000, infra_cost_yuan=2000, ops_labeling_cost_yuan=2000, security_audit_cost_yuan=1000, human_review_cost_yuan=2000,
    )
    assert roi["pilot_realized"]["net_roi_yuan"] > 0
print("QUICKSTART_6_SLOTS_OK")
```

---

## 场景 E｜安全守卫、版本同步与日常排错 FAQ

### E.1 接入 Git Pre-Commit 防呆守卫
在项目根目录 `.git/hooks/pre-commit` 中写入：
```bash
#!/usr/bin/env bash
python3 /path/to/fde-platform/hooks/pre_commit_guard.py --project-dir . --staged
```
一旦暂存区出现 `.env`、`.venv/`、`*.db`、密钥片段、未填完的占位符或直接修改 `.agents/skills/platform/`，提交将被自动阻断。

### E.2 从平台平滑拉取升级（`sync-platform`）
```bash
# 先预览差异（绝不写入）
python3 fde-platform/cli/fde_cli.py sync-platform --project-dir ./projects/acme-finance-ai --dry-run
# 确认只更新托管区后应用
python3 fde-platform/cli/fde_cli.py sync-platform --project-dir ./projects/acme-finance-ai --apply
```

### E.3 常见问题速查
1. **报错 `Promotion blocked by strict purity gate`**：候选资产里残留了 `fde.lock.yaml` 记录的 `client_name` / `entity_prefix`、明文 11 位手机号或模板占位符；按输出的行号剥离参数化后重跑 `check-purity --strict`。
2. **`sync-platform` 会覆盖我自己在 `.agents/skills/project/` 写的 Skill 吗？** 不会。`sync-platform` 仅同步 `managed_files` 清单中的 `.agents/rules/`、`.agents/skills/platform/`、`schemas/` 与 `tests/baselines/`。
3. **没有安装 `PyYAML` 能跑 `fde_cli.py` 吗？** 可以。`fde_cli.py` 仅使用 Python 3 标准库，零第三方包依赖；`fde-kernel` 也内置了无 PyYAML 时的 JSON-YAML / Frontmatter 兜底解析。
