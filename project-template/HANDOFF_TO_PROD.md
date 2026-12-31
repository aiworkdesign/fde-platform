# 从交付 Spec 过渡到 Lite 生产指南（`HANDOFF_TO_PROD.md`）

本文档说明如何将 `fde-platform` 交付阶段沉淀的 `specs/` 与 `data/` 平滑交接至 `runtime-lite/` 轻量生产态。

## 一、交接前 4 项硬检查（Gate）

1. **需求取证闭环**：已完成 `make verify-evidence`，事实/冲突/假设/未知四象限有明确结论。
2. **规则无模糊词**：所有金额统一整数分、时间统一秒级差、规则无“原则上/酌情/大约”等模糊表述。
3. **知识库版本隔离**：`data/knowledge/` 所有制度文档均带 `effective_version` 与 `status: active|deprecated` 前置元数据。
4. **安全红线到位**：`runtime-lite/src/domain/handler.py` 已接入入站注入拦截、越权检查、`DG-001` 人工审批与 `human_only` 熔断。

## 二、Lite 轻量投产 3 步上线

1. 按 `specs/lite_spec.yaml` 更新 `runtime-lite/src/domain/handler.py` 中的确定性规则与受控工具。
2. 运行 `make test-lite` 确保所有规则与安全基线测试 100% 通过。
3. 使用 `runtime-lite/Dockerfile` 构建单容器镜像，在灰度期默认以 `OPERATION_MODE=copilot` 启动，验证稳定后再逐步放量。

## 三、何时升级到旗舰全栈架构（Pro Edition）？

当项目同时满足以下任意 2 条时，建议从 `runtime-lite/` 升级至 **FDE Flagship Harness（6 层治理引擎 + React AG-UI + 4D 评测飞轮）**：
- 业务线超过 2 条，需要“一核多案”插件化复用；
- 需要 WebSocket 流式人机协同审批弹窗与商业级 React 工作台；
- 需要高并发异步队列、并行 Sub-Agent Fork、上下文压缩与线上漂移监控。
