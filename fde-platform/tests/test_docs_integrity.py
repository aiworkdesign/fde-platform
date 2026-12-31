"""Automated documentation integrity, link, CLI sync, and quickstart execution tests."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLATFORM_DIR = REPO_ROOT / "fde-platform"
CLI_PATH = PLATFORM_DIR / "cli" / "fde_cli.py"
KERNEL_SRC = PLATFORM_DIR / "kernel" / "src"

if str(PLATFORM_DIR / "cli") not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR / "cli"))

import fde_cli  # noqa: E402


class TestDocsIntegrity(unittest.TestCase):
    def _doc_files(self) -> list[Path]:
        return [
            PLATFORM_DIR / "README.md",
            PLATFORM_DIR / "docs" / "01_PLATFORM_OVERVIEW.md",
            PLATFORM_DIR / "docs" / "02_USER_GUIDE.md",
            PLATFORM_DIR / "docs" / "03_EXTENSION_AND_CONTRIBUTION.md",
        ]

    def test_01_docs_exist_and_pass_strict_purity(self) -> None:
        for p in self._doc_files():
            self.assertTrue(p.is_file(), f"Missing doc: {p}")

        for target in (PLATFORM_DIR / "README.md", PLATFORM_DIR / "docs"):
            res = subprocess.run(
                [sys.executable, str(CLI_PATH), "check-purity", "--target", str(target), "--strict"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"Purity failed on {target}: {res.stdout}\n{res.stderr}")

    def test_02_zero_broken_relative_links(self) -> None:
        link_re = re.compile(r"\[[^\]]+\]\((\./[^)#]+|\.\./[^)#]+)(?:#[^)]+)?\)")
        broken: list[str] = []
        checked = 0
        for doc_path in self._doc_files():
            text = doc_path.read_text(encoding="utf-8")
            # Strip fenced code blocks before scanning links
            stripped = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            for match in link_re.finditer(stripped):
                rel = match.group(1)
                resolved = (doc_path.parent / rel).resolve()
                checked += 1
                if not resolved.exists():
                    broken.append(f"{doc_path.relative_to(PLATFORM_DIR)} -> {rel} (resolved={resolved})")
        self.assertGreater(checked, 15, "Expected at least 15 relative doc links to validate")
        self.assertEqual(broken, [], f"Broken relative links found: {broken}")

    def test_03_all_cli_subcommands_documented_in_overview(self) -> None:
        parser = fde_cli.build_parser()
        subparsers_action = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
        actual_cmds = sorted(subparsers_action.choices.keys())
        self.assertEqual(len(actual_cmds), 16)

        overview = (PLATFORM_DIR / "docs" / "01_PLATFORM_OVERVIEW.md").read_text(encoding="utf-8")
        for cmd in actual_cmds:
            self.assertIn(f"`{cmd}`", overview, f"CLI subcommand '{cmd}' missing from 01_PLATFORM_OVERVIEW.md")

    def test_04_quickstart_python_example_executes_cleanly(self) -> None:
        guide = (PLATFORM_DIR / "docs" / "02_USER_GUIDE.md").read_text(encoding="utf-8")
        m = re.search(r"```python\s*\n(# runnable-quickstart-example\n.*?)```", guide, re.DOTALL)
        self.assertIsNotNone(m, "Could not find # runnable-quickstart-example block in 02_USER_GUIDE.md")
        code = m.group(1)

        env = os.environ.copy()
        env["PYTHONPATH"] = str(KERNEL_SRC)
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"Quickstart failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        self.assertIn("QUICKSTART_6_SLOTS_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
