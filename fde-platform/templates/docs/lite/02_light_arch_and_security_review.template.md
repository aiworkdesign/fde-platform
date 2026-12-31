# 轻接口方案与 5 项安全快审单（Lite Stage 2）

## 1. 80% 通用内核复用 vs 20% 行业适配边界
- **80% 复用槽位（`fde_kernel`）**：`KernelConfig`、`GovernanceStorage`、`VersionedKnowledgeRetriever`、`DeterministicRuleEngine`、`FSMGateway`、`SecurityGuardSuite`、`ControlledAgentShell`。
- **20% 本项目新建层（`src/domain/`）**：[填写: 业务存储适配器、受控工具列表、意图路由模块]

## 2. 正交开发任务白名单
| Task | 目标源码文件 | 关联规则/契约 | 独立验收命令 |
| :--- | :--- | :--- | :--- |
| T1 | [填写: 存储适配器路径] | `lite_spec.yaml` | [填写: pytest 命令] |
| T2 | [填写: 受控工具与路由] | FSM + 规则 + 护栏 | [填写: pytest 命令] |

## 3. 5 项强制安全快审实测（附真实 `file:line`）
- [ ] **鉴权与规则代码化**：[填写: file:line]
- [ ] **水平越权 `403 IDOR`**：[填写: file:line]
- [ ] **FSM 禁跃迁与工具裁剪**：[填写: file:line]
- [ ] **超时 `504 != 404` 隔离 + 版本前置过滤**：[填写: file:line]
- [ ] **出站护栏 + Copilot 二次护栏 + `trace_id` 审计**：[填写: file:line]
