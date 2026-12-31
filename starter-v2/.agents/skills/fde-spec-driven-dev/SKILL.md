---
name: fde-spec-driven-dev
description: >-
  Executes single-task spec-driven development using a strict 6-step loop
  (Read Spec -> Plan & Whitelist -> Confirm -> Minimal Edit -> Optional Edge
  Tests -> Deterministic Verification) while preserving read-only tests and core.
---

# FDE 规范驱动单任务编码技能（Spec-Driven Dev）

## 1. 适用触发场景
当实施通用技术底座模块（Prompt 注册中心、版本化 RAG、YAML 规则引擎与 FSM 网关、安全中间件）或行业受控业务工具、意图路由与图编排任务时触发本技能。

## 2. 严禁越界红线
- **严禁破坏只读区**：绝对不可修改官方 `tests/` 断言、`data/` 原始数据、`schemas/` 与第 1 层核心壳 `src/core/`。
- **严禁一次性跨多任务大改**：严格按单 Task 逐个推进，每次仅修改当前 Task 白名单内的 1–2 个源码文件。
- **严禁跳过 Plan 直接落盘**：必须先列出待改文件、函数签名、边界异常（`403`/`404`/`409`/`422`/`504`/审批挂起）及审计事件，获确认后再编码。
- **严禁底座硬编码业务实例**：通用底座层禁止写死特定客户名称或业务测试单号；金额用整数分、时间用秒级差。

## 3. 标准化 6 步开发闭环
1. **读取最小 Context**：仅阅读当前 Task 对应的 Spec 条目、契约接口定义与目标单测用例，避免无关文件稀释注意力。
2. **【沟通停顿点】输出修改 Plan**：用 3–5 条要点列出白名单文件、核心分支顺序（例如先校验存在与属主权限，再处理超时/规则/审批）与 `AuditLogger` 事件名，等待用户确认。
3. **最小职责编码**：仅编辑白名单内目标文件，保持代码简洁、确定性护栏全在后端 Python 执行（绝不把鉴权/算账仅放进 Prompt）。
4. **边界测试核验**：可按需新增独立补充测试文件覆盖边界条件，严禁修改官方测试文件。
5. **运行确定性单步校验与测试**：执行当前 Task 对应验收命令，并检查是否破坏前序已绿基线。
6. **原样汇报结果**：完整贴出终端命令与真实通过/失败输出，并记录本次改动要点供任务日志归档。

## 4. 确定性自检命令
```bash
# 按当前阶段与任务号执行单步校验，再跑全量回归
python3 fde_cli.py check --day <3|4> --project-dir . --step <t1..t8>
LLM_MODE=mock .venv/bin/python -m pytest starter/tests/test_framework_smoke.py starter/tests/test_tech_foundation.py starter/tests/test_unit_core.py -v
```
- **过关标准**：当前 Task 单步 `[PASS]`，且已通过的前序核心测试套件 100% 绿灯零退化。
