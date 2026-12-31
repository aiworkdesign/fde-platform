---
name: fde-project-bootstrap
description: >-
  Initializes a standardized FDE project repository (AGENTS.md, .env, .gitignore,
  Python >= 3.12 venv, Git isolation) and verifies environment readiness via
  deterministic CLI checks without generating premature business code.
---

# FDE 项目建仓与环境就绪技能（Bootstrap）

## 1. 适用触发场景
当用户要求从零初始化标准 FDE 工程、修复 `.env`/`.gitignore`/`.venv` 配置或排查 Python 与 Git 基线问题时触发本技能。

## 2. 严禁越界红线
- **严禁提前编造业务或测试代码**：建仓阶段禁止生成业务工具、规则引擎、路由或编排源码。
- **严禁泄漏或提交敏感配置**：`.env` 必须默认 `LLM_MODE=mock` 且真实 Key 留空；`.gitignore` 必须先于首次 `git add` 屏蔽 `.env`、`.venv/`、`*.db`。
- **严禁跳过 Plan 直接覆盖已有文件**：输出目录结构与文件清单 Plan 并获确认后再落盘。
- **严禁虚报体检结果**：必须原样贴出环境检查脚本的真实终端输出。

## 3. 标准化执行与沟通步骤
1. **核对项目模式与目录分层**：确认采用 `lite`、`full` 或 `bootcamp` 模式，规划核心分层（`.agents/`、`specs/`、`data/`、`schemas/`、`src/`、`tests/`、`deliverables/`）。
2. **输出建仓 Plan 并等待确认**：列出待创建目录与配置文件清单（`AGENTS.md`、`.env.example`、`.env`、`.gitignore`、`pyproject.toml`）。
3. **落盘配置并初始化环境**：
   - 生成项目 `AGENTS.md`（写明只读边界、先 Plan 后改、机检验收习惯）；
   - 检查本机 `python3 >= 3.12`，创建 `.venv` 并安装依赖；若离线或安装慢，显式报错并提供镜像源建议，严禁擅自降低 Python 版本要求。
4. **初始化 Git 并核验忽略规则**：执行 `git init` 后先跑 `git status`，确认 `.env` 与 `.venv/` 已被屏蔽后再做初始提交。

## 4. 确定性自检命令
```bash
python3 fde_cli.py status --project-dir .
python3 fde_cli.py check --day 0 --project-dir .
python3 hooks/pre_commit_guard.py --project-dir . --staged
```
- **过关标准**：全部体检项输出 `[PASS]`，退出码为 `0`，且 `git status` 中无 `.env` 或 `.venv/`。
