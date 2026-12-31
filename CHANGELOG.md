# Changelog

All notable changes to the open-source `aiworkdesign/fde-platform` repository will be documented in this file.

## [2.2.0] - 2026-12-29

### Added
- **Initial Open-Source Release** under Apache-2.0 License, companion to the open-source book [《企业级 FDE 实战》](https://github.com/aiworkdesign/enterprise-fde-book).
- **Core Platform (`fde-platform/`)**:
  - `fde_kernel` v2.2.0 (6 plugin slots: Config/GovernanceStorage, VersionedKnowledgeRetriever, DeterministicRuleEngine, FSMGateway, SecurityGuardSuite, AuditLogger/DecisionGateManager/ControlledAgentShell/4D Eval & Dual-Caliber ROI).
  - `fde_cli.py` zero-dependency CLI with 16 subcommands (`new`, `sync-platform`, `check-purity`, `promote`, `verify-evidence`, `templates`, `status`, `init`, `mount`, `scaffold`, `check`, `gate`, `db-reset`, `eval4d`, `roi`, `checkpoint`).
  - 11 standardized AI Coding Skills (`SKILL.md`), `fde-hard-rules.md`, and `pre_commit_guard.py`.
  - 33 Lite/Full dual-tier templates, 7 JSON Schemas, 6 industry reference blueprints, and 4D security adversarial baseline.
- **Four Offline Industry Reference Implementations (`LLM_MODE=mock`)**:
  - Case A (`reference/` & `starter-v2/`): E-Commerce Controlled After-Sales AI (`standard_api`).
  - Case B (`cases/AI-Content-Team/`): Short-Video Multi-Agent Content Team (`im_multi_agent`).
  - Case C (`cases/AI-Recruit-Bridge/`): Legacy No-API Recruitment Browser Bridge (`browser_bridge`).
  - Case D (`cases/AI-Finance-Local/`): Air-Gapped LAN Local Finance Reconciliation (`local_private_engine`).
- **Dual-Tier Production Project Template (`project-template/`)**:
  - `runtime-lite/` for fast 1-2 scenario internal production rollouts.
  - `runtime-flagship/` 6-layer Harness + FastAPI + WebSocket AG-UI + React 18 blank production skeleton (`template_biz`).
- **GitHub Actions CI**: Automated pytest verification across platform, 4 reference cases, and project template.
