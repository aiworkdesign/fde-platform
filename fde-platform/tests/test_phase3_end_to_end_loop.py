"""Phase 3 end-to-end tests: full bidirectional platform loop & repo integration."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLATFORM_DIR = REPO_ROOT / "fde-platform"
CLI_PATH = PLATFORM_DIR / "cli" / "fde_cli.py"


def run_cli(*args: str, cli_path: Path = CLI_PATH) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(cli_path), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


class TestPhase3EndToEndLoop(unittest.TestCase):
    def test_01_full_bidirectional_platform_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tmp_platform = tmp_path / "fde-platform"
            shutil.copytree(
                PLATFORM_DIR,
                tmp_platform,
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "incoming_promotions"),
            )
            tmp_cli = tmp_platform / "cli" / "fde_cli.py"

            # 1. Generate TWO downstream projects from tmp_platform
            proj_fin = tmp_path / "proj-finance"
            proj_rec = tmp_path / "proj-recruit"
            r1 = run_cli(
                "new",
                "--name",
                "proj-finance",
                "--mode",
                "lite",
                "--adapter",
                "local_private_engine",
                "--client-name",
                "HuayueFinance",
                "--entity-prefix",
                "FIN-",
                "--platform-dir",
                str(tmp_platform),
                "--out",
                str(proj_fin),
                cli_path=tmp_cli,
            )
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)

            r2 = run_cli(
                "new",
                "--name",
                "proj-recruit",
                "--mode",
                "full",
                "--adapter",
                "browser_bridge",
                "--client-name",
                "TalentHub",
                "--entity-prefix",
                "REC-",
                "--platform-dir",
                str(tmp_platform),
                "--out",
                str(proj_rec),
                cli_path=tmp_cli,
            )
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)

            # 2. Run verify-evidence inside proj-finance on synthetic finance CSVs
            (proj_fin / "data" / "business" / "claims.csv").write_text(
                "claim_id,channel,handling_seconds\n"
                "C1,travel,520\n"
                "C2,travel,560\n"
                "C3,office,540\n",
                encoding="utf-8",
            )
            intake_path = proj_fin / "intake.json"
            intake_path.write_text(
                json.dumps(
                    {
                        "project": "proj-finance",
                        "requirements": [
                            {
                                "id": "REQ-F1",
                                "title": "平均核票时长",
                                "source": "财务导数",
                                "statement": "平均核票 540 秒",
                                "check": {
                                    "type": "csv_mean",
                                    "file": "claims.csv",
                                    "column": "handling_seconds",
                                    "expected": 540.0,
                                    "tolerance": 1.0,
                                },
                            },
                            {
                                "id": "REQ-F2",
                                "title": "口述冲突",
                                "source": "部门访谈",
                                "statement": "每单只需 60 秒",
                                "check": {
                                    "type": "csv_mean",
                                    "file": "claims.csv",
                                    "column": "handling_seconds",
                                    "expected": 60.0,
                                    "tolerance": 5.0,
                                },
                            },
                            {
                                "id": "REQ-F3",
                                "title": "管理假设",
                                "source": "立项会",
                                "statement": "预期上线降本 80%",
                                "check": {"type": "hypothesis_only"},
                            },
                            {
                                "id": "REQ-F4",
                                "title": "缺失字段",
                                "source": "IT 沟通",
                                "statement": "核对税率异常率",
                                "check": {
                                    "type": "csv_mean",
                                    "file": "claims.csv",
                                    "column": "tax_error_rate",
                                },
                            },
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            ev_out = proj_fin / "deliverables" / "evidence"
            r_ev = run_cli(
                "verify-evidence",
                "--data-dir",
                str(proj_fin / "data" / "business"),
                "--intake",
                str(intake_path),
                "--out-dir",
                str(ev_out),
                cli_path=tmp_cli,
            )
            self.assertEqual(r_ev.returncode, 0, r_ev.stdout + r_ev.stderr)
            reg = json.loads((ev_out / "evidence_register.json").read_text(encoding="utf-8"))
            self.assertEqual(reg["summary"]["FACT"], 1)
            self.assertEqual(reg["summary"]["CONFLICT"], 1)
            self.assertEqual(reg["summary"]["ASSUMPTION"], 1)
            self.assertEqual(reg["summary"]["UNKNOWN"], 1)

            # 3. Add a project-owned custom skill that MUST survive platform sync
            custom_skill = proj_fin / ".agents" / "skills" / "project" / "finance-invoice-check" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True, exist_ok=True)
            custom_skill.write_text("# HuayueFinance Custom Invoice Skill\n", encoding="utf-8")

            # 4. Stage impure candidate -> assert promote BLOCKS
            cand_skill = proj_fin / "upstream_candidates" / "fde-idempotency-guard" / "SKILL.md"
            cand_skill.parent.mkdir(parents=True, exist_ok=True)
            cand_skill.write_text(
                "---\nname: fde-idempotency-guard\ndescription: Generic idempotency guard.\n---\n"
                "Custom rule for HuayueFinance FIN-001.\n",
                encoding="utf-8",
            )
            bad_pro = run_cli(
                "promote",
                "--project-dir",
                str(proj_fin),
                "--platform-dir",
                str(tmp_platform),
                "--topic",
                "idempotency-guard",
                "--category",
                "skill",
                cli_path=tmp_cli,
            )
            self.assertNotEqual(bad_pro.returncode, 0)

            # 5. Sanitize & parameterize -> promote PASSES
            cand_skill.write_text(
                "---\nname: fde-idempotency-guard\ndescription: Enforces (session_id, message_id) deduplication.\n---\n\n"
                "# Idempotency Guard\n"
                "## 1. Trigger\nBefore executing write tools.\n"
                "## 2. Hard Rules\nDo not execute duplicate message_id twice.\n"
                "## 3. Steps\nCheck cache and log DUPLICATE_MESSAGE_SKIPPED.\n"
                "## 4. Verify\nRun pytest.\n",
                encoding="utf-8",
            )
            ok_pro = run_cli(
                "promote",
                "--project-dir",
                str(proj_fin),
                "--platform-dir",
                str(tmp_platform),
                "--topic",
                "idempotency-guard",
                "--category",
                "skill",
                cli_path=tmp_cli,
            )
            self.assertEqual(ok_pro.returncode, 0, ok_pro.stdout + ok_pro.stderr)

            promo_dir = tmp_platform / "incoming_promotions" / "proj-finance_idempotency-guard"
            self.assertTrue((promo_dir / "PROMOTION_RFC.md").is_file())
            promoted_file = promo_dir / "payload" / "fde-idempotency-guard" / "SKILL.md"
            self.assertTrue(promoted_file.is_file())

            # 6. Simulate platform merge + version bump to 2.3.0
            merged_dst = tmp_platform / "skills" / "core" / "fde-idempotency-guard" / "SKILL.md"
            merged_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(promoted_file, merged_dst)
            (tmp_platform / "VERSION").write_text("2.3.0\n", encoding="utf-8")

            # 7. Sync BOTH downstream projects safely
            for proj in (proj_fin, proj_rec):
                dry = run_cli(
                    "sync-platform",
                    "--project-dir",
                    str(proj),
                    "--platform-dir",
                    str(tmp_platform),
                    "--dry-run",
                    cli_path=tmp_cli,
                )
                self.assertEqual(dry.returncode, 0, dry.stdout)
                self.assertIn("ADD=1", dry.stdout)
                self.assertFalse((proj / ".agents" / "skills" / "platform" / "fde-idempotency-guard" / "SKILL.md").exists())

                app = run_cli(
                    "sync-platform",
                    "--project-dir",
                    str(proj),
                    "--platform-dir",
                    str(tmp_platform),
                    "--apply",
                    cli_path=tmp_cli,
                )
                self.assertEqual(app.returncode, 0, app.stdout)
                self.assertTrue((proj / ".agents" / "skills" / "platform" / "fde-idempotency-guard" / "SKILL.md").is_file())
                lock = json.loads((proj / "fde.lock.yaml").read_text(encoding="utf-8"))
                self.assertEqual(lock["platform_version"], "2.3.0")

            # Verify project-owned custom skill survived sync untouched
            self.assertEqual(custom_skill.read_text(encoding="utf-8"), "# HuayueFinance Custom Invoice Skill\n")

    def test_02_v2_and_root_integration(self) -> None:
        # 1. starter-v2 always has modern V2 skills and NO legacy fde-safe-dev/fde-security-review
        st_v2 = REPO_ROOT / "starter-v2"
        if st_v2.is_dir():
            self.assertFalse((st_v2 / ".agents" / "skills" / "fde-safe-dev").exists())
            self.assertFalse((st_v2 / ".agents" / "skills" / "fde-security-review").exists())
            self.assertTrue((st_v2 / ".agents" / "skills" / "fde-spec-driven-dev" / "SKILL.md").is_file())
            self.assertFalse((st_v2 / ".agents" / "skills" / "fde-redteam-audit").exists())

        # 2. Private monorepo-only checks (courseware + root .agents/skills)
        if not (REPO_ROOT / "courseware" / "7d-bootcamp-v2").is_dir():
            return

        root_skills = REPO_ROOT / ".agents" / "skills"
        self.assertTrue((root_skills / "fde-case-factory" / "SKILL.md").is_file())
        self.assertTrue((REPO_ROOT / ".agents" / "rules" / "fde-hard-rules.md").is_file())
        for sname in (
            "fde-project-bootstrap",
            "fde-discovery-modeling",
            "fde-data-rules-spec",
            "fde-arch-plan",
            "fde-spec-driven-dev",
            "fde-redteam-audit",
            "fde-rollout-telemetry-roi",
            "fde-asset-reuse-defense",
            "fde-project-generator",
            "fde-upstream-promoter",
            "fde-bootcamp-coach",
        ):
            self.assertTrue((root_skills / sname / "SKILL.md").is_file(), f"Missing root skill {sname}")

        day3_starter = (
            REPO_ROOT
            / "courseware"
            / "7d-bootcamp-v2"
            / "Day3_架构计划与基础技术开发"
            / "02_发给学生"
            / "Day3_架构计划与底座开发包"
            / "starter"
        )
        self.assertFalse((day3_starter / ".agents" / "skills" / "fde-safe-dev").exists())
        self.assertFalse((day3_starter / ".agents" / "skills" / "fde-security-review").exists())
        self.assertTrue((day3_starter / ".agents" / "skills" / "fde-spec-driven-dev" / "SKILL.md").is_file())
        self.assertTrue((day3_starter / ".agents" / "skills" / "fde-redteam-audit" / "SKILL.md").is_file())

        # 3. Day 0 pack CLI works cleanly
        day0_cli = (
            REPO_ROOT
            / "courseware"
            / "7d-bootcamp-v2"
            / "Day0_方法论技术导论与框架"
            / "02_发给学生"
            / "Day0_项目起步与配置包"
            / "tools"
            / "fde_cli.py"
        )
        self.assertTrue(day0_cli.is_file())
        help_res = run_cli("--help", cli_path=day0_cli)
        self.assertEqual(help_res.returncode, 0, help_res.stderr)

        # 4. Guide & portal link exist, and pre-existing Lite manuals were NOT wiped
        common = REPO_ROOT / "courseware" / "7d-bootcamp-v2" / "00_共用总册与2.0体系说明"
        self.assertTrue((common / "FDE_通用平台与Skill极简操作指南.md").is_file())
        self.assertTrue((common / "FDE_全生命周期轻量敏捷版_快速迭代规范手册.md").is_file())
        self.assertTrue((common / "FDE_全生命周期全景视图.html").is_file())
        portal_html = (REPO_ROOT / "courseware" / "7d-bootcamp-v2" / "00_从这里开始_全流程总入口.html").read_text(encoding="utf-8")
        self.assertIn("FDE_通用平台与Skill极简操作指南.md", portal_html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
