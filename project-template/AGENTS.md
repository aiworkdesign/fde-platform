# AGENTS.md — fde-project-template（基于 FDE Platform v2.2.0 生成）

- **项目模式**：`full` | **接入适配器**：`standard_api`
- **常驻规则**：动手前必须遵守 `.agents/rules/fde-hard-rules.md`。
- **平台托管区（只读，随 `fde sync-platform` 升级）**：`.agents/rules/`、`.agents/skills/platform/`。
- **项目业务区（可写，平台永不覆盖）**：`.agents/skills/project/`、`specs/`、`src/domain/`、`deliverables/`。
- **上游反哺暂存**：遇到可跨项目复用的经验或漏洞，登记至 `upstream_candidates/`。
