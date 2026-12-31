---
name: fde-discovery-modeling
description: >-
  Drives multi-requirement intake, deterministic data verification into a
  FACT/CONFLICT/ASSUMPTION/UNKNOWN evidence register, evidence-grounded discovery
  docs, scenario triage with human-in-the-loop gates, and scalar-FK/integer-cents
  domain & FSM modeling.
---

# FDE 业务发现、确定性取证与领域建模技能

## 1. 适用触发场景
当用户输入多方原始需求、访谈纪要或原始业务数据集，需要输出业务发现文档、证据清单、MVP 场景与人机权责边界、领域实体与状态机契约时触发本技能。

## 2. 严禁越界红线
- **先验真、后写 Fact**：严禁凭大模型估算或直接把管理层口述预期写入 `FACT`；所有数值占比必须来自确定性统计脚本。
- **严禁修改原始数据**：绝对不可编辑 `data/` 下的原始 `.csv`、`.json` 或旧制度文件。
- **严禁物理嵌套与浮点金额**：领域模型聚合根之间仅允许标量外键（`*_id`），禁止嵌套子对象列表；金额一律使用整数分（`*_cents`）。
- **严禁混淆业务 FSM 与技术编排**：FSM 仅定义核心业务对象不可违背的客观生命周期不变性（含显式非法跃迁与审批锁），不写技术节点流程。
- **严禁提前写应用代码或残留 `[填写:`**：本阶段仅输出需求基线文档与可校验 YAML 契约。

## 3. 标准化执行与沟通步骤（多需求 → 验真 → 证据清单 → 建模）
1. **多需求结构化归集**：将多来源业务需求整理为 `requirements_intake.json`（每条标明 `id`、`source`、`statement` 与可验证 `check` 或 `hypothesis_only`）。
2. **确定性数据验真与证据清单生成**：调用 `fde_cli.py verify-evidence` 扫描原始数据与制度库，生成 `evidence_register.json` 与 `fact_evidence_list.md`（自动分级为 `FACT` / `CONFLICT` / `ASSUMPTION` / `UNKNOWN`）。
3. **【沟通停顿点 1】向业务方确认冲突与待澄清项**：输出证据清单摘要与《待澄清问题单》，请用户确认 `CONFLICT`/`UNKNOWN` 口径及 `ASSUMPTION` 验证计划后，再基于已证实 `FACT` 生成业务发现文档与 `discovery_brief.yaml`。
4. **场景筛选与人机权责（`DG-*`）**：按合规红线一票排除高危自动决策场景，收敛首期 MVP 场景，锁定各角色权限与人工审批闸口。
5. **领域本体与 FSM 建模**：收敛 3–5 个聚合根（纯标量外键 + 整数分），为高频写操作主实体定义完整 FSM 与非法跃迁禁令，并等待用户确认后落盘。

## 4. 确定性自检命令
```bash
python3 fde_cli.py verify-evidence --data-dir ./data --intake ./requirements_intake.json --out-dir ./deliverables/evidence
python3 fde_cli.py check --day 1 --project-dir . --step all
python3 fde_cli.py gate 1 --project-dir .
```
- **过关标准**：证据账本已生成且零未证实 `FACT`；Schema 与门禁检查全部 `[PASS]`；无 `[填写:` 占位符残留。
