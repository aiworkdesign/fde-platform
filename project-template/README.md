# FDE 轻量生产项目模板（`project-template` · Community Lite Edition）

> **开箱即用的轻量级受控 AI 启动脚手架**：用 **`fde-platform` 跑交付流程**（确定性取证、Spec 契约冻结、Gate 门禁），基于 **`runtime-lite/`** 快速交付 1–2 个高价值受控 AI 场景。

---

## 一、目录结构

```text
project-template/
├── README.md                    # 本说明
├── HANDOFF_TO_PROD.md           # 从交付 Spec 过渡到 Lite 生产的 checklist
├── Makefile                     # 统一命令（取证 / Lite 测试 / CLI 演示）
├── fde.lock.yaml                # fde-platform Community 托管层版本锁
├── .agents/
│   ├── rules/fde-hard-rules.md  # 常驻工程红线（整数分、先 Plan 后改等）
│   └── skills/
│       ├── platform/            # 3 个 Community 托管入门 Skill
│       └── project/             # 本项目专属 Skill（升级永不覆盖）
├── deliverables/                # 需求取证、一页纸立项章程、UAT 与双口径 ROI
├── specs/                       # 唯一真源 SSOT 契约目录
├── schemas/                     # JSON Schema 强校验定义
├── data/                        # 脱敏业务数据与带版本标记的制度知识库
└── runtime-lite/                # 【轻量生产态】规则护栏 + DG-001 审批 + human_only 熔断
    ├── src/domain/handler.py    # 业务规则、安全拦截与审批逻辑
    ├── app.py                   # 极简入口（可替换为 Webhook / FastAPI / Streamlit）
    ├── tests/                   # 自动化冒烟测试
    └── Dockerfile               # 单容器部署
```

---

## 二、30 秒快速上手

```bash
# 1. 复制本模板为你的新项目目录（在 fde-platform 仓库根目录执行）
cp -R ./project-template ../my-fde-project
cd ../my-fde-project

# 2. 运行 Lite 轻量生产基线测试
make test-lite

# 3. 启动 Lite 交互式演示
make dev-lite
```

---

## 三、关于旗舰全栈底座（Flagship Harness · Pro Edition）

如果你需要面向高并发商业 SaaS 或多业务线统一治理的 **6 层 Harness 全栈底座**（FastAPI + WebSocket AG-UI + React 18 商业控制台 + 主从多 Agent 并行 Fork + 4D 评测自进化飞轮 + Docker Redis/Qdrant 全栈编排），该模块保留在 **FDE 2.0 旗舰研发版（Pro / Enterprise）** 中，可通过微信公众号 **AI工作重构**（ID：`aiworkdesign`）后台回复 `FDE` 了解详情。
