# 跨行业异构案例展厅（Pro / 实战全案预览）

> 本开源仓库（Community Edition）完整开源了 **案例 A（云帆优选电商售后 `standard_api`）** 的离线可运行参考代码（位于根目录 [`reference/`](../reference/) 与 [`starter-v2/`](../starter-v2/)），用于验证 `fde_kernel` 与三链路隔离核心闭环。
>
> 以下 **案例 B / C / D** 展示了同一套 `fde_kernel` 底座如何以 20% 差异化代码攻克多智能体协同、无 API 遗留系统与局域网不出域财务三类高门槛企业现场；其完整参考实现源码、数据集、独立工作台 App 与完整 24 条 4D 对抗题库保留在 **FDE 2.0 实战全案与企业交付版本** 中。

| 案例 | 行业场景 | 接入适配器 | 架构亮点 | 对应书稿章节 |
| :--- | :--- | :--- | :--- | :--- |
| [案例 B｜星辰消费品 AI 短视频获客数字员工团队](./AI-Content-Team/README.md) | 新消费品 / 内容营销与 MCN | `im_multi_agent` | 飞书群聊多 Agent 协同 + 广告法双层违禁词守卫 + 主编 DG-001 人工审批 + 9:16 样片分镜合成 | 第 12 章（12.1–12.3） |
| [案例 C｜极光科技无 API 老系统 AI 智能招聘专家](./AI-Recruit-Bridge/README.md) | 企业 HR / 传统无接口遗留系统集成 | `browser_bridge` | 受控网页 Browser Bridge + DOM 改版 v2_changed 自动熔断 + 403 跨部门权限隔离 + Copilot 写回队列 | 第 12 章（12.4–12.6） |
| [案例 D｜华鼎智造局域网不出域本地财务 AI 团队](./AI-Finance-Local/README.md) | 制造业 / 政企财务与合规内控 | `local_private_engine` | Ollama 纯内网推理 + 403 外发阻断 + Decimal 整数分精确对账 + IndependentVerifier 双校验 + SHA-256 验签 | 第 13 章（13.1–13.4） |

---

如需获取跨行业完整源码、企业级 6 层 Harness 旗舰工作台与内训支持，请关注微信公众号 **AI工作重构**（ID：`aiworkdesign`），后台回复 `FDE`。
