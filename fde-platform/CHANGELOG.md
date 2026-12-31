# Changelog — Enterprise FDE Platform (`fde-platform`)

## [2.2.0] - 2026-12-08 (Phase 3)

### Added & Integrated
- **Root & Bootcamp V2 Integration**:
  - Installed `fde-hard-rules.md` and all 11 platform Skills into root `.agents/` (preserving `fde-case-factory`).
  - Replaced legacy v1 `fde-safe-dev` / `fde-security-review` in `starter-v2/.agents/skills/` and Day 3 `starter/.agents/skills/` with `fde-spec-driven-dev` and `fde-redteam-audit` (also updated `tools/build_starter_v2.py`).
  - Additively integrated `fde_cli.py`, `pre_commit_guard.py`, `fde-hard-rules.md`, and the 11 platform Skills into `bootcamp-walkthrough-v2/Day0_.../Day0_项目起步与配置包/` and `参考样本_Day0标准工程/` (also wired into `tools/v2_day0_kit.py`).
  - Added `bootcamp-walkthrough-v2/00_共用总册与2.0体系说明/FDE_通用平台与Skill极简操作指南.md` and linked it in `00_从这里开始_全流程总入口.html`.
- **CLI Fix**: Parameterized `_platform_version(platform_dir)` so `sync-platform --platform-dir` resolves external platform versions cleanly.
- **End-to-End Bidirectional Loop Test**: Added `tests/test_phase3_end_to_end_loop.py` verifying `new` (2 projects) -> `verify-evidence` -> `promote` (impure blocked, clean promoted) -> `sync-platform` across projects while preserving project-owned files.

## [2.1.0] - 2026-12-08 (Phase 2)

### Added
- **Parameterized 6-Slot Runtime Kernel (`kernel/src/fde_kernel/`)**:
  - Installable `fde-kernel` package (`kernel/pyproject.toml`) with zero client/e-commerce hardcoding:
  - Slot 1: `KernelConfig` + `GovernanceStorage` (3 universal governance tables + `register_domain_schema` / `seed_table_from_csv`).
  - Slot 2: `VersionedKnowledgeRetriever` (parameterized `active_version`, `active_status`, `doc_id_prefixes`).
  - Slot 3: `DeterministicRuleEngine` + precision helpers (`elapsed_seconds`, `within_seconds`, `is_below_cents`, `validate_no_fuzzy_words`).
  - Slot 4: `FSMGateway` (supports both Full `aggregate_roots` and Lite `aggregate_root`).
  - Slot 5: `SecurityGuardSuite` (extensible injection, 403 IDOR, outbound PII & promise guards).
  - Slot 6: `AuditLogger` (with `verify_trace_integrity`), `DecisionGateManager` (callback-decoupled), `ControlledAgentShell` (`human_only`/`copilot`/`auto`, idempotency, secondary Copilot guardrail), `run_4d_suite`, `calculate_dual_caliber_net_roi`.
- **Universal Contracts, Baselines, Blueprints & 4-Category Templates**:
  - `schemas/` (6 Full JSON Schemas + `lite_spec.schema.json`).
  - `baselines/four_dim_security_baseline.json` (8 cross-industry universal adversarial tests).
  - `blueprints/` (`project_blueprint.template.yaml` + 4 sanitized cross-industry blueprint examples).
  - `templates/` (`code/`, `specs/`, `docs/lite/`, `docs/full/`, `ops_eval/`).
- **CLI Enhancements (`cli/fde_cli.py`)**:
  - `new` & `sync-platform` now manage `schemas/` and `tests/baselines/four_dim_security_baseline.json` and seed starter domain files.
  - Added `templates list` and `templates copy` subcommands.

## [2.0.0] - 2026-12-08 (Phase 1)

### Added
- Initial platform skeleton, `fde_cli.py` (including `verify-evidence`), 11 Skills, `rules/fde-hard-rules.md`, and `hooks/pre_commit_guard.py`.
