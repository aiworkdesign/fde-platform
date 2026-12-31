## Summary
- 简要说明本次 PR 的改动目的与影响范围。

## Verification Checklist
- [ ] 已运行 `make test-all` 且全部通过
- [ ] 已运行 `make check-purity` 且无客户私有信息/密钥/硬编码路径泄漏
- [ ] 未破坏整数分金额、版本前置过滤、FSM 门控或安全护栏红线
- [ ] 如修复安全或规则 Bug，已补充对应自动化回归用例
