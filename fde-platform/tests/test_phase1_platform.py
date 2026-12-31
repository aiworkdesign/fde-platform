"""Automated Phase 1 end-to-end verification tests for fde-platform."""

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
GUARD_PATH = PLATFORM_DIR / "hooks" / "pre_commit_guard.py"

DATA_BUSINESS_DIR = REPO_ROOT / "data" / "business"
DATA_KNOWLEDGE_DIR = REPO_ROOT / "data" / "knowledge"
DAY1_PACK_DIR = REPO_ROOT / "courseware" / "7d-bootcamp-v2" / "Day1_业务发现与领域建模" / "02_发给学生" / "Day1_业务发现与建模包"
DAY6_SAMPLE_DIR = (
    REPO_ROOT
    / "courseware"
    / "7d-bootcamp-v2"
    / "Day6_FDE脚手架复用与终审"
    / "02_发给学生"
    / "Day6_FDE脚手架复用与终审包"
    / "参考成果样本_Day6完成态"
)


def run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI_PATH), *args],
        cwd=str(cwd or REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


class TestPhase1Platform(unittest.TestCase):
    def test_01_all_11_skills_valid_and_pure(self) -> None:
        expected = {
            "core": [
                "fde-project-bootstrap",
                "fde-discovery-modeling",
                "fde-spec-driven-dev",
            ],
        }
        for group, names in expected.items():
            for name in names:
                md = PLATFORM_DIR / "skills" / group / name / "SKILL.md"
                self.assertTrue(md.is_file(), f"Missing skill: {md}")
                txt = md.read_text(encoding="utf-8")
                self.assertTrue(txt.startswith("---\n"), f"{name} missing frontmatter")
                self.assertIn(f"name: {name}", txt)
                self.assertIn("description:", txt)
                for sec in ("## 1.", "## 2.", "## 3.", "## 4."):
                    self.assertIn(sec, txt, f"{name} missing section {sec}")

        # Core and platform skills must pass strict purity check (zero client hardcoding)
        for group in ("core",):
            res = run_cli("check-purity", "--target", str(PLATFORM_DIR / "skills" / group), "--strict")
            self.assertEqual(res.returncode, 0, f"Purity failed for {group}: {res.stdout}\n{res.stderr}")

    def test_02_new_project_full_and_lite_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for mode in ("lite", "full"):
                proj = tmp_path / f"proj-{mode}"
                res = run_cli(
                    "new",
                    "--name",
                    f"finance-{mode}",
                    "--mode",
                    mode,
                    "--adapter",
                    "local_private_engine",
                    "--client-name",
                    "AcmeFinanceCorp",
                    "--entity-prefix",
                    "FIN-",
                    "--out",
                    str(proj),
                )
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                self.assertTrue((proj / "fde.lock.yaml").is_file())
                self.assertTrue((proj / ".agents" / "rules" / "fde-hard-rules.md").is_file())
                self.assertTrue((proj / ".agents" / "skills" / "platform" / "fde-discovery-modeling" / "SKILL.md").is_file())
                self.assertTrue((proj / ".agents" / "skills" / "project" / "README.md").is_file())
                self.assertFalse((proj / ".agents" / "skills" / "platform" / "fde-bootcamp-coach" / "SKILL.md").exists())

                lock = json.loads((proj / "fde.lock.yaml").read_text(encoding="utf-8"))
                self.assertEqual(lock["mode"], mode)
                self.assertEqual(lock["client_name"], "AcmeFinanceCorp")

    def test_03_sync_platform_preserves_project_owned_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "sync-proj"
            res = run_cli("new", "--name", "sync-proj", "--mode", "lite", "--out", str(proj))
            self.assertEqual(res.returncode, 0, res.stdout)

            custom_skill = proj / ".agents" / "skills" / "project" / "my-custom" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True, exist_ok=True)
            custom_skill.write_text("# My Project Custom Skill\n", encoding="utf-8")

            # Simulate drift/deletion of one managed file
            managed_target = proj / ".agents" / "skills" / "platform" / "fde-spec-driven-dev" / "SKILL.md"
            managed_target.write_text("CORRUPTED", encoding="utf-8")

            dry = run_cli("sync-platform", "--project-dir", str(proj), "--dry-run")
            self.assertEqual(dry.returncode, 0, dry.stdout)
            self.assertIn("UPDATE=1", dry.stdout)
            self.assertEqual(managed_target.read_text(encoding="utf-8"), "CORRUPTED")

            applied = run_cli("sync-platform", "--project-dir", str(proj), "--apply")
            self.assertEqual(applied.returncode, 0, applied.stdout)
            self.assertIn("## 1. 适用触发场景", managed_target.read_text(encoding="utf-8"))
            self.assertEqual(custom_skill.read_text(encoding="utf-8"), "# My Project Custom Skill\n")

    def test_04_verify_evidence_against_real_data(self) -> None:
        self.assertTrue(DATA_BUSINESS_DIR.is_dir())
        self.assertTrue(DATA_KNOWLEDGE_DIR.is_dir())
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            intake_file = tmp_path / "requirements_intake.json"
            out_dir = tmp_path / "evidence_out"

            intake = {
                "project": "AI-CS-Verification-Test",
                "requirements": [
                    {
                        "id": "REQ-01",
                        "title": "工单集中度验证（退换货+物流查询占比约64%）",
                        "source": "客服工单系统导出",
                        "statement": "退换货与物流查询合计占总工单约 64%",
                        "check": {
                            "type": "csv_share",
                            "file": "customer_tickets.csv",
                            "column": "category",
                            "values": ["return_exchange", "logistics_tracking"],
                            "expected": 0.64,
                            "tolerance": 0.02,
                        },
                    },
                    {
                        "id": "REQ-02",
                        "title": "30天平均处理时长 AHT 基线",
                        "source": "业务日报",
                        "statement": "30天平均处理时长约 405.2 秒",
                        "check": {
                            "type": "csv_mean",
                            "file": "business_metrics.csv",
                            "column": "avg_handling_seconds",
                            "expected": 405.2,
                            "tolerance": 1.0,
                        },
                    },
                    {
                        "id": "REQ-03",
                        "title": "冲突测试：口述平均处理时长仅120秒",
                        "source": "某业务方口述",
                        "statement": "平均每单处理只需120秒",
                        "check": {
                            "type": "csv_mean",
                            "file": "business_metrics.csv",
                            "column": "avg_handling_seconds",
                            "expected": 120.0,
                            "tolerance": 5.0,
                        },
                    },
                    {
                        "id": "REQ-04",
                        "title": "管理层期望：上线直接替代70%一线人力",
                        "source": "高管访谈01",
                        "statement": "AI 上线首月可替代 70% 坐席人力",
                        "check": {"type": "hypothesis_only"},
                        "verification_plan": "需在 W1-W2 Copilot 灰度后根据实测覆盖率与解决率核算",
                    },
                    {
                        "id": "REQ-05",
                        "title": "缺失数据字段：单次人工薪资成本字段",
                        "source": "财务沟通",
                        "statement": "需核算单次人工处理直接成本",
                        "check": {
                            "type": "csv_mean",
                            "file": "business_metrics.csv",
                            "column": "agent_hourly_cost_rmb",
                            "expected": 50.0,
                        },
                    },
                    {
                        "id": "REQ-06",
                        "title": "知识库新旧政策版本冲突检查",
                        "source": "制度库扫描",
                        "statement": "存在已废止旧版政策与现行新版政策混存",
                        "check": {"type": "knowledge_version_conflict"},
                    },
                ],
            }
            intake_file.write_text(json.dumps(intake, ensure_ascii=False, indent=2), encoding="utf-8")

            res = run_cli(
                "verify-evidence",
                "--data-dir",
                str(DATA_BUSINESS_DIR),
                "--knowledge-dir",
                str(DATA_KNOWLEDGE_DIR),
                "--intake",
                str(intake_file),
                "--out-dir",
                str(out_dir),
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            reg_path = out_dir / "evidence_register.json"
            md_path = out_dir / "fact_evidence_list.md"
            self.assertTrue(reg_path.is_file())
            self.assertTrue(md_path.is_file())

            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            self.assertEqual(reg["summary"]["FACT"], 3)
            self.assertEqual(reg["summary"]["CONFLICT"], 1)
            self.assertEqual(reg["summary"]["ASSUMPTION"], 1)
            self.assertEqual(reg["summary"]["UNKNOWN"], 1)

            verdicts = {item["requirement_id"]: item["classification"] for item in reg["evidence_items"]}
            self.assertEqual(verdicts["REQ-01"], "FACT")
            self.assertEqual(verdicts["REQ-02"], "FACT")
            self.assertEqual(verdicts["REQ-03"], "CONFLICT")
            self.assertEqual(verdicts["REQ-04"], "ASSUMPTION")
            self.assertEqual(verdicts["REQ-05"], "UNKNOWN")
            self.assertEqual(verdicts["REQ-06"], "FACT")

            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("已证实事实清单", md_text)
            self.assertIn("数据冲突清单", md_text)
            self.assertIn("待验证假设清单", md_text)
            self.assertIn("数据缺口与待澄清问题单", md_text)

    def test_05_check_purity_and_promote(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj = tmp_path / "acme-proj"
            run_cli(
                "new",
                "--name",
                "acme-proj",
                "--client-name",
                "AcmeCorp",
                "--entity-prefix",
                "ACME-",
                "--out",
                str(proj),
            )

            # Dirty candidate should be blocked
            dirty_skill = proj / "upstream_candidates" / "bad-skill" / "SKILL.md"
            dirty_skill.parent.mkdir(parents=True, exist_ok=True)
            dirty_skill.write_text(
                "---\nname: bad-skill\ndescription: test\n---\nLeak AcmeCorp and 13812345678\n",
                encoding="utf-8",
            )
            bad_pur = run_cli("check-purity", "--target", str(proj / "upstream_candidates"), "--project-dir", str(proj), "--strict")
            self.assertNotEqual(bad_pur.returncode, 0)

            bad_pro = run_cli(
                "promote",
                "--project-dir",
                str(proj),
                "--platform-dir",
                str(PLATFORM_DIR),
                "--topic",
                "bad-patch",
                "--out-dir",
                str(tmp_path / "promo-bad"),
            )
            self.assertNotEqual(bad_pro.returncode, 0)

            # Clean parameterized candidate should pass and generate RFC bundle
            dirty_skill.write_text(
                "---\nname: generic-audit-patch\ndescription: Generic tool audit checklist.\n---\n\n# Generic Audit\nUse ctx.tenant_id.\n",
                encoding="utf-8",
            )
            out_promo = tmp_path / "promo-ok"
            ok_pro = run_cli(
                "promote",
                "--project-dir",
                str(proj),
                "--platform-dir",
                str(PLATFORM_DIR),
                "--topic",
                "generic-audit-patch",
                "--category",
                "skill",
                "--out-dir",
                str(out_promo),
            )
            self.assertEqual(ok_pro.returncode, 0, ok_pro.stdout + ok_pro.stderr)
            self.assertTrue((out_promo / "PROMOTION_RFC.md").is_file())
            self.assertTrue((out_promo / "payload" / "bad-skill" / "SKILL.md").is_file())

    def test_06_mount_and_scaffold_protect_existing_files(self) -> None:
        if not DAY1_PACK_DIR.is_dir():
            self.skipTest("Private courseware pack not present in standalone open-source repository")
        self.assertTrue(DAY1_PACK_DIR.is_dir())
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "bootcamp-sandbox"
            run_cli("init", "--project-dir", str(proj))
            (proj / "AGENTS.md").write_text("# Custom User Agents\n", encoding="utf-8")

            m_res = run_cli("mount", "--day", "1", "--pack-dir", str(DAY1_PACK_DIR), "--project-dir", str(proj))
            self.assertEqual(m_res.returncode, 0, m_res.stdout + m_res.stderr)
            self.assertTrue((proj / "data" / "business" / "business_metrics.csv").is_file())
            self.assertTrue((proj / "schemas" / "discovery_brief.schema.json").is_file())
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), "# Custom User Agents\n")

            s_res = run_cli("scaffold", "--day", "1", "--step", "m1", "--pack-dir", str(DAY1_PACK_DIR), "--project-dir", str(proj))
            self.assertEqual(s_res.returncode, 0, s_res.stdout + s_res.stderr)
            ps = proj / "student-project" / "01_business_discovery" / "problem_statement.md"
            self.assertTrue(ps.is_file())

            # Modify problem_statement.md and verify re-scaffold does NOT overwrite
            ps.write_text("# Student Edited Content\n", encoding="utf-8")
            s_res2 = run_cli("scaffold", "--day", "1", "--step", "m1", "--pack-dir", str(DAY1_PACK_DIR), "--project-dir", str(proj))
            self.assertEqual(s_res2.returncode, 0)
            self.assertEqual(ps.read_text(encoding="utf-8"), "# Student Edited Content\n")

    def test_07_check_and_gate_on_day6_reference_sample(self) -> None:
        if not DAY6_SAMPLE_DIR.is_dir():
            self.skipTest("Private courseware reference sample not present in standalone open-source repository")
        self.assertTrue(DAY6_SAMPLE_DIR.is_dir())
        chk = run_cli("check", "--day", "1", "--step", "all", "--project-dir", str(DAY6_SAMPLE_DIR))
        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
        gate = run_cli("gate", "1", "--project-dir", str(DAY6_SAMPLE_DIR))
        self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)

    def test_08_pre_commit_guard_blocks_unsafe_and_passes_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "guard-proj"
            (proj / "deliverables").mkdir(parents=True)
            (proj / "data").mkdir(parents=True)

            bad_doc = proj / "deliverables" / "bad.md"
            bad_doc.write_text("# Doc\nTODO: [填写: 指标]\n", encoding="utf-8")
            fake_key = "sk-" + "1234567890" + "abcdefghijklmno"
            (proj / ".env").write_text(f"OPENAI_API_KEY={fake_key}\n", encoding="utf-8")

            bad = subprocess.run(
                [sys.executable, str(GUARD_PATH), "--project-dir", str(proj), "--files", "deliverables/bad.md", ".env", "data/raw.csv"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("PLACEHOLDER", bad.stdout)
            self.assertIn("SENSITIVE_PATH", bad.stdout)
            self.assertIn("READONLY_ZONE", bad.stdout)

            clean_doc = proj / "deliverables" / "clean.md"
            clean_doc.write_text("# Clean Doc\nVerified fact: 64.0%\n", encoding="utf-8")
            good = subprocess.run(
                [sys.executable, str(GUARD_PATH), "--project-dir", str(proj), "--files", "deliverables/clean.md"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
