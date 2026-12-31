# Enterprise FDE Platform (`fde-platform`) · v2.2.0

> **Community Edition（Open-Core 部分开源说明）**：本仓库采用 Apache-2.0 开放 `fde_kernel` 六大插件槽位、`fde_cli.py`、7 套 JSON Schema、3 个核心入门 Skill、Lite 模板与标杆案例 A（电商客服）；其余 8 个进阶/平台 Skill、Full 企业模板库、完整 4D 红队题库及案例 B/C/D 源码保留在 Pro 与企业实战版本中。


> **Core + Overlay 企业级 AI 交付平台**：将「**80% 跨行业稳定内核 + 通用能力 Skills + 确定性取证 CLI + 四大类双档模板**」沉淀在平台层，让每个下游项目只聚焦 **20% 行业 Spec、受控工具与业务数据**，并通过 **版本锁平滑同步 + 纯度门禁安全回流** 形成越用越强的组织飞轮。

---

## 核心双向闭环架构

```mermaid
flowchart LR
    subgraph P["fde-platform（80% 稳定平台层）"]
        K["fde_kernel（6 插件槽位）"]
        S["11 个标准化 Skills + Rules + Guard"]
        C["fde_cli.py（16 个零依赖子命令）"]
        T["4 大类双档模板 + 7 套 Schema + 4D 基线"]
    end

    subgraph D["下游项目工程（20% 业务 Overlay）"]
        L["fde.lock.yaml（托管清单与版本锁）"]
        O["specs/ + src/domain/ + knowledge/"]
        U["upstream_candidates/（通用经验暂存）"]
    end

    P -->|"1. fde new 生成项目（lite / full / bootcamp）"| D
    P -->|"2. fde sync-platform 只升托管层，不碰业务区"| D
    U -->|"3. check-purity --strict + fde promote"| P
```

---

## 三大专题手册导航（按角色直达）

| 文档 | 目标读者 | 核心内容 |
| :--- | :--- | :--- |
| **[01｜平台架构与核心资产详解](./docs/01_PLATFORM_OVERVIEW.md)** | 架构师 / 技术负责人 / 新成员 | Core+Overlay 设计哲学、五类载体协同、9 大目录与 80+ 资产清单、6 槽位内核 API、16 个 CLI 命令与 11 个 Skill 全景 |
| **[02｜全场景使用说明与操作手册](./docs/02_USER_GUIDE.md)** | 一线 FDE 工程师 / 训练营学员 | 新项目从 0 启动（Lite/Full）、多需求确定性取证流水线、7 天实战营 1 命令通关、`fde_kernel` 可运行代码样例与排错 FAQ |
| **[03｜六维扩展开发与平台演进指南](./docs/03_EXTENSION_AND_CONTRIBUTION.md)** | 平台维护者 / 高级 FDE | 何时留项目层 vs 沉平台层、扩展 6 大内核槽位 / 新 Skill / 取证校验器 / 行业模板与蓝图 / 4D 基线 / 独立拆仓与多仓治理 |

---

## 3 分钟极速上手

```bash
# 1. 生成一个企业轻量敏捷版（lite）新项目
python3 fde-platform/cli/fde_cli.py new \
  --name my-finance-ai \
  --mode lite \
  --adapter local_private_engine \
  --client-name "DemoCorp" \
  --entity-prefix "FIN-" \
  --out ./projects/my-finance-ai

# 2. 对多方业务需求与原始数据执行确定性验真，输出 FACT / CONFLICT / ASSUMPTION / UNKNOWN 清单
python3 fde-platform/cli/fde_cli.py verify-evidence \
  --data-dir ./data/business \
  --knowledge-dir ./data/knowledge \
  --intake ./projects/my-finance-ai/requirements_intake.example.json \
  --out-dir ./projects/my-finance-ai/deliverables/evidence

# 3. 浏览或安全拉取 4 大类通用模板（自动跳过已存在文件）
python3 fde-platform/cli/fde_cli.py templates list
python3 fde-platform/cli/fde_cli.py templates copy --category docs --mode lite --project-dir ./projects/my-finance-ai

# 4. 严格纯度审计 + 打包回流平台（生成 PROMOTION_RFC.md）+ 下游平滑升级
python3 fde-platform/cli/fde_cli.py check-purity --target ./projects/my-finance-ai/upstream_candidates --project-dir ./projects/my-finance-ai --strict
python3 fde-platform/cli/fde_cli.py promote --project-dir ./projects/my-finance-ai --platform-dir ./fde-platform --topic custom-guard
python3 fde-platform/cli/fde_cli.py sync-platform --project-dir ./projects/my-finance-ai --platform-dir ./fde-platform --dry-run
```

---

## 目录速览与自动化验证

- 核心文件：[VERSION](./VERSION) ｜ [CHANGELOG.md](./CHANGELOG.md) ｜ [fde_cli.py](./cli/fde_cli.py) ｜ [fde-hard-rules.md](./rules/fde-hard-rules.md) ｜ [pre_commit_guard.py](./hooks/pre_commit_guard.py)
- 运行时内核：[kernel/pyproject.toml](./kernel/pyproject.toml) ｜ [fde_kernel 包入口](./kernel/src/fde_kernel/__init__.py)
- 规格与基线：[schemas/](./schemas/) ｜ [baselines/four_dim_security_baseline.json](./baselines/four_dim_security_baseline.json) ｜ [blueprints/](./blueprints/) ｜ [templates/](./templates/)
- 全量测试验证：
  ```bash
  reference/.venv/bin/pytest fde-platform/tests/ -v
  ```
