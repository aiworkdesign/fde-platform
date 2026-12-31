# Contributing to Enterprise FDE Platform (`fde-platform`)

感谢你关注并参与 AI WorkDesign 开源生态！我们欢迎以下形式的贡献：

- 修复 `fde_kernel`、`fde_cli.py` 或 4 行业参考工程中的缺陷；
- 新增跨行业通用 4D 安全对抗基线用例（`fde-platform/baselines/four_dim_security_baseline.json`）；
- 提交脱敏后的新行业参考蓝图（`fde-platform/blueprints/examples/<industry>.yaml`）；
- 完善通用 AI Skills、文档与测试覆盖率。

## 贡献底线（与 FDE 工程红线一致）

1. **零客户私有信息与零密钥**：严禁提交任何真实企业名称、未脱敏手机号/邮箱、API 密钥、`.env` 文件或本机绝对路径。
2. **严禁破坏确定性原则**：金额计算必须坚持整数分（禁止 `float`），规则引擎必须保持零副作用纯函数，安全护栏不可绕过。
3. **Bad Case 反哺规范**：修复安全或规则类缺陷时，请同步补充至少 1 条对应的自动化回归测试用例。
4. **保持轻量与零重依赖**：`fde-platform/cli/fde_cli.py` 必须严格仅依赖 Python 3 标准库；`fde_kernel` 保持零必选第三方重依赖。

## 本地验证步骤

提交 PR 前，请在仓库根目录执行：

```bash
# 1. 运行平台底座与全部示例工程测试
make test-all

# 2. 对改动目录执行严格纯度检查（确认无客户名、明文手机号、密钥泄漏）
python3 fde-platform/cli/fde_cli.py check-purity --target fde-platform/kernel --strict
python3 fde-platform/cli/fde_cli.py check-purity --target fde-platform/skills/core --strict
```

## 书籍勘误

如果你在阅读《企业级 FDE 实战》正文或附录时发现错别字、图表问题或表述改进建议，请直接前往书籍仓库提交 Issue / PR：[aiworkdesign/enterprise-fde-book](https://github.com/aiworkdesign/enterprise-fde-book)。
