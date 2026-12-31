# Upstream Promotion RFC 模板

- **提案标题**：`feat/fix/skill/baseline: <简明主题>`
- **来源项目**：`<project-name>`（基于平台版本 `v2.x`）
- **回流类别**：`kernel` | `skill` | `baseline` | `template`
- **是否破坏性变更（Breaking Change）**：`否` / `是（说明迁移方案）`

## 1. 背景与痛点（真实项目踩坑）
简述该问题在下游交付中如何出现、造成什么风险。

## 2. 通用化与参数化改造说明
说明已剥离哪些客户专有词/前缀/硬编码阈值，并将其抽离为哪些通用配置参数。

## 3. 纯度与测试验收结果
- `fde_cli.py check-purity --strict`：`PASS`（0 客户硬编码/PII/占位符）
- 平台单元测试与 4D 基线回归：`PASS`
