# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :---: |
| `2.2.x` | ✅ |
| `< 2.2.0` | ❌ |

## Reporting a Vulnerability

如果你在 `fde_kernel`、安全护栏（`guards.py`）、`pre_commit_guard.py` 或 `project-template/runtime-flagship/` 的 6 层 Harness 治理引擎中发现潜在安全漏洞（例如越权绕过、提示词注入逃逸、审计链校验缺陷、隐私脱敏漏检等）：

1. **请勿直接在公开 Issue 中披露未修复的高危利用细节**；
2. 请优先通过 GitHub 仓库的 **Security Advisories（Private vulnerability reporting）** 提交报告；
3. 报告中请尽量附带最小可复现步骤（输入样本、预期拦截结果与实际行为）及对应 `file:line` 定位。

我们通常会在 72 小时内确认收到报告，并在修复后将脱敏后的攻击样本沉淀进 `four_dim_security_baseline.json` 回归基线。
