# Enterprise FDE Platform (`fde-platform`)

<p align="center">
  <strong>给概率大模型套上一层确定性外壳 · 企业级 AI 前线部署工程（FDE）Open-Core 开源底座</strong>
</p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-blue.svg" alt="License: Apache-2.0"></a>
  <img src="https://img.shields.io/badge/Edition-Community_Open--Core-00A86B.svg" alt="Community Open-Core">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB.svg" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/Version-2.2.0-00A86B.svg" alt="Version 2.2.0">
  <a href="https://aiworkdesign.github.io/enterprise-fde-book/"><img src="https://img.shields.io/badge/Book-在线试读_开源样章-orange.svg" alt="Read Book Online"></a>
</p>

---

> **核心工程信念**：决定企业 AI 落地成败的，从来不是模型上限，而是工程下限。
> 本仓库是技术专著 **[《企业级 FDE 实战：从业务发现到受控 AI 生产交付的工程方法论》](https://github.com/aiworkdesign/enterprise-fde-book)**（[免费在线试读站](https://aiworkdesign.github.io/enterprise-fde-book/)）的官方 **Community Edition（Open-Core 部分开源）** 配套工程底座与示范参考实现。

---

## 一、仓库全景：Open-Core（Community vs Pro 开源边界）

```mermaid
flowchart LR
    subgraph CORE["Community Edition 开源底座 (Apache-2.0)"]
        K["fde_kernel v2.2.0<br/>6 大插件槽位 · 整数分 · FSM · 护栏 · SHA-256审计"]
        CLI["fde_cli.py<br/>零依赖 CLI + pre_commit_guard"]
        STD["7 套 JSON Schema + 6 条底线规则<br/>3 个入门 AI Skills + Lite 模板 + 4 条演示基线"]
    end

    subgraph CASE_A["开源标杆案例 A (LLM_MODE=mock 离线直跑)"]
        C1["云帆优选·电商受控售后<br/>reference/ + starter-v2/ + 6 条 4D 演示集"]
    end

    subgraph LITE["轻量生产项目模板 (project-template/)"]
        T1["runtime-lite/<br/>规则护栏 + DG-001 审批 + human_only 熔断"]
    end

    subgraph PRO["Pro / 企业实战版保留 (非开源)"]
        P1["案例 B/C/D 完整源码与数据<br/>短视频多Agent / 无API招聘 / 局域网财务"]
        P2["8 个进阶与平台级 Skills<br/>Full 12 份模板 + 完整 24×4 红队题库"]
        P3["Flagship 6 层 Harness 全栈底座<br/>FastAPI + React AG-UI + 4D 评测飞轮"]
    end

    CORE --> CASE_A
    CORE --> LITE
    CORE -.-> PRO
```

### Community Edition 与 Pro / 企业实战版对照

| 能力模块 | Community Edition（本开源仓库 · Apache-2.0） | Pro / 企业实战版（保留） |
| :--- | :--- | :--- |
| **核心运行时内核** | ✅ 完整 `fde_kernel` v2.2.0（6 大插件槽位、整数分/秒级差、FSM、护栏、SHA-256 审计） | ✅ 同源内核 + 企业定制扩展 |
| **标准契约与 CLI** | ✅ 全部 7 套 JSON Schema + `fde_cli.py` + `fde-hard-rules.md` + `pre_commit_guard.py` | ✅ 同源标准 + 高级安全规则库 |
| **AI Coding Skills** | ✅ 3 个入门核心 Skill（`bootstrap` / `discovery-modeling` / `spec-driven-dev`） | 🔒 其余 8 个进阶/平台级 Skill（规则蒸馏、6 层架构、红队审计、ROI、脚手架生成等） |
| **交付文档与蓝图模板** | ✅ Lite 3 合 1 模板 + 核心代码/Spec 模板 + `ecommerce_cs` 蓝图 | 🔒 Full 12 份企业交付模板 + 其余 5 行业蓝图库 |
| **行业参考工程** | ✅ **案例 A（云帆优选电商售后）** 完整可运行 Mock 源码 + `starter-v2/` | 🔒 **案例 B / C / D** 完整源码、数据集与独立 App（本仓提供架构展厅预览） |
| **4D 对抗压测集** | ✅ 评测框架 + 4 条平台演示基线 + 6 条案例 A 四维演示用例 | 🔒 完整 4 行业 × 24 条企业级红队对抗题库与 7 点源码审计规则 |
| **生产项目模板** | ✅ `project-template/runtime-lite/` 轻量单容器生产骨架 | 🔒 `Flagship Harness` 全栈底座（6 层治理引擎 + React 18 AG-UI + 评测飞轮） |

---

## 二、3 分钟极速上手（无需外部 API Key）

> 环境要求：**Python 3.12+**

```bash
# 1. 克隆仓库
git clone https://github.com/aiworkdesign/fde-platform.git
cd fde-platform

# 2. 创建虚拟环境并安装核心依赖
python3 -m venv .venv
.venv/bin/pip install -r reference/requirements.txt
.venv/bin/pip install -e ./fde-platform/kernel

# 3. 零依赖运行平台 CLI：浏览社区版模板 & 生成你的第一个 Core + Overlay 项目
python3 fde-platform/cli/fde_cli.py templates list
python3 fde-platform/cli/fde_cli.py new \
  --name my-demo-ai \
  --mode lite \
  --adapter standard_api \
  --client-name "DemoCorp" \
  --entity-prefix "ORD-" \
  --out ./tmp-demo/my-demo-ai

# 4. 一键跑通平台底座 + 案例 A 电商售后 + Lite 模板全部自动化测试
make test-all
```

### 标杆案例与跨行业架构展厅

| 案例与行业 | 接入适配器 | 开源状态 | 路径 | 核心验证点 |
| :--- | :--- | :---: | :--- | :--- |
| **案例 A：云帆优选（电商售后）** | `standard_api` | ✅ 完整可跑 | [`reference/`](./reference/) · [`starter-v2/`](./starter-v2/) | 三链路隔离、R001–R005 整数分规则、504/404 语义分离、6 条四维演示压测 |
| **案例 B：星辰消费品（短视频）** | `im_multi_agent` | 🔒 架构预览 | [`cases/AI-Content-Team/`](./cases/AI-Content-Team/README.md) | 飞书多智能体协同、广告法双层守卫、`DG-001` 主编审批 |
| **案例 C：极光科技（招聘桥接）** | `browser_bridge` | 🔒 架构预览 | [`cases/AI-Recruit-Bridge/`](./cases/AI-Recruit-Bridge/README.md) | 无 API 老网页浏览器桥接、DOM 改版熔断、跨部门 `403` 隔离 |
| **案例 D：华鼎智造（本地财务）** | `local_private_engine` | 🔒 架构预览 | [`cases/AI-Finance-Local/`](./cases/AI-Finance-Local/README.md) | 局域网不出域 `403` 物理阻断、整数分对账、`IndependentVerifier` 防篡改 |

单独运行案例 A 体检与自动化验收测试（默认 `LLM_MODE=mock`）：

```bash
cd reference
LLM_MODE=mock ../.venv/bin/python check_env.py
LLM_MODE=mock ../.venv/bin/pytest tests/ -v
```

---

## 三、目录结构与专题手册导航

- **平台三大深度手册**：
  - [01｜平台架构与核心资产详解](./fde-platform/docs/01_PLATFORM_OVERVIEW.md)
  - [02｜全场景使用说明与操作手册](./fde-platform/docs/02_USER_GUIDE.md)
  - [03｜六维扩展开发与平台演进指南](./fde-platform/docs/03_EXTENSION_AND_CONTRIBUTION.md)
- **开源技能与轻量模板**：
  - [AI Coding Skills 边界说明](./fde-platform/skills/README.md)
  - [project-template/README.md](./project-template/README.md) & [Lite 生产交接指南](./project-template/HANDOFF_TO_PROD.md)
- **配套专著试读（前 3 章 + 第 5 章样章 + 全书目录导览）**：
  - GitHub 书稿仓：[aiworkdesign/enterprise-fde-book](https://github.com/aiworkdesign/enterprise-fde-book)
  - 免费在线试读站：[https://aiworkdesign.github.io/enterprise-fde-book/](https://aiworkdesign.github.io/enterprise-fde-book/)

---

## 四、开源许可协议与商业授权边界

- 本仓库（Community Edition）代码、Schema 与工程模板采用 **[Apache License 2.0](./LICENSE)** 开源，允许个人与企业免费学习、修改、内网部署及用于自身商业项目交付。
- 配套专著《企业级 FDE 实战》试读站托管于 [aiworkdesign/enterprise-fde-book](https://github.com/aiworkdesign/enterprise-fde-book)，采用 **CC BY-NC-SA 4.0** 协议（作者保留全书纸质出版、电子书与商业培训课程专有版权）。
- 企业级私有定制交付、团队内训工作坊、跨行业全案（案例 B/C/D）与 Flagship 6 层 Harness 全栈底座，请关注微信公众号 **AI工作重构**（微信号：`aiworkdesign`）后台回复 `FDE` 联系。

---

## 五、交流社区与参与贡献

- **微信公众号**：搜索或微信扫码关注 **AI工作重构**（微信号：`aiworkdesign`），后台回复 **`FDE`** 加入读者技术交流群，获取持续更新的企业级 AI 落地实战复盘与联系作者。
- **参与贡献**：欢迎通过 Issue 与 Pull Request 贡献新的开源行业蓝图（`fde-platform/blueprints/examples/`）、通用确定性校验器或 Bug 修复。提交前请先阅读 [CONTRIBUTING.md](./CONTRIBUTING.md) 并确保通过 `make test-all` 与 `make check-purity`。

<p align="center">
  <img src="./docs/assets/wechat_oa_aiworkdesign_qr.png" alt="微信公众号 AI工作重构 二维码" width="200" />
  <br />
  <sub>微信扫码关注个人公众号 <strong>AI工作重构</strong>（ID：<code>aiworkdesign</code>），后台回复 <code>FDE</code> 交流与联系</sub>
</p>
