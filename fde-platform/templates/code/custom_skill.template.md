---
name: project-custom-skill
description: >-
  Project-specific FDE skill template stored under .agents/skills/project/.
  Never overwritten by fde sync-platform; parameterize before promoting upstream.
---

# 项目定制 Skill 模板

## 1. 适用触发场景
说明何时触发本领域技能以及对应输入输出。

## 2. 严禁越界红线
- 严禁修改受控基线测试与只读数据区。
- 严禁将鉴权或资金阈值仅依赖提示词约束，必须在确定性后端代码校验。

## 3. 标准化执行步骤
1. 读取项目 specs 契约与目标源码范围；
2. 先输出文件白名单 Plan 并等待确认；
3. 实施最小范围修改并运行自检。

## 4. 确定性自检命令
```bash
python3 fde_cli.py status --project-dir .
```
