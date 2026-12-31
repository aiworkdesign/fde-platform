#!/usr/bin/env python3
"""FDE Platform pre-commit and workspace safety guard (Python 3 stdlib only).

Checks staged files (or explicitly passed files) for:
1. Sensitive files/patterns (.env, .venv/, *.db, API keys, private keys).
2. Unfilled template placeholders ([填写:, tr-___) in deliverable markdown/yaml files.
3. Unauthorized edits to protected read-only paths (data/, schemas/, .agents/skills/platform/, etc.).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

SENSITIVE_PATH_PATTERNS = [
    re.compile(r"(^|/)\.env$"),
    re.compile(r"(^|/)\.env\.local$"),
    re.compile(r"(^|/)\.venv(/|$)"),
    re.compile(r"\.db$"),
    re.compile(r"\.sqlite3?$"),
    re.compile(r"\.pem$"),
    re.compile(r"id_rsa$"),
]

SECRET_CONTENT_PATTERNS = [
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

PLACEHOLDER_PATTERNS = [
    ("Unfilled template placeholder", re.compile(r"\[填写\s*[:：]")),
    ("Unfilled trace_id placeholder", re.compile(r"\btr-_{2,}")),
]

READONLY_PREFIXES = (
    "data/",
    "schemas/",
    "starter/src/core/",
    ".agents/skills/platform/",
    ".agents/rules/",
)

DELIVERABLE_DIRS = (
    "student-project/",
    "deliverables/",
    "specs/",
)


def _git_staged_files(project_dir: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]


def _is_readonly_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").removeprefix("./")
    return any(norm.startswith(prefix) for prefix in READONLY_PREFIXES)


def _is_deliverable_text(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").removeprefix("./")
    if not norm.endswith((".md", ".yaml", ".yml")):
        return False
    if norm.endswith((".template.md", ".template.yaml", ".template.yml")):
        return False
    return any(norm.startswith(prefix) for prefix in DELIVERABLE_DIRS)


def run_guard(
    project_dir: Path,
    files: list[str] | None = None,
    staged: bool = False,
    allow_readonly_update: bool = False,
) -> tuple[bool, list[str]]:
    findings: list[str] = []
    targets: list[str] = []

    if staged:
        targets = _git_staged_files(project_dir)
    elif files:
        targets = [f.replace("\\", "/") for f in files]
    else:
        for d in DELIVERABLE_DIRS:
            sub = project_dir / d.rstrip("/")
            if sub.is_dir():
                for p in sorted(sub.rglob("*")):
                    if p.is_file():
                        targets.append(p.relative_to(project_dir).as_posix())

    for rel in targets:
        norm = rel.replace("\\", "/").removeprefix("./")
        for pat in SENSITIVE_PATH_PATTERNS:
            if pat.search(norm):
                findings.append(f"[BLOCK][SENSITIVE_PATH] {norm} matches forbidden pattern {pat.pattern}")
                break

        if not allow_readonly_update and _is_readonly_path(norm):
            findings.append(f"[BLOCK][READONLY_ZONE] Modification of protected path is disallowed: {norm}")

        abs_path = project_dir / norm
        if not abs_path.is_file():
            continue
        try:
            text = abs_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            for label, pat in SECRET_CONTENT_PATTERNS:
                if pat.search(line):
                    findings.append(f"[BLOCK][SECRET] {norm}:{lineno} detected {label}")
            if _is_deliverable_text(norm):
                for label, pat in PLACEHOLDER_PATTERNS:
                    if pat.search(line):
                        findings.append(f"[BLOCK][PLACEHOLDER] {norm}:{lineno} detected {label}")

    return len(findings) == 0, findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FDE Platform pre-commit & deliverable safety guard")
    parser.add_argument("--project-dir", default=".", help="Project root directory")
    parser.add_argument("--files", nargs="*", help="Explicit relative file paths to inspect")
    parser.add_argument("--staged", action="store_true", help="Inspect git staged files")
    parser.add_argument(
        "--allow-readonly-update",
        action="store_true",
        help="Allow updates to protected paths (e.g. during mount/sync)",
    )
    args = parser.parse_args(argv)

    project_dir = Path(args.project_dir).resolve()
    ok, findings = run_guard(
        project_dir=project_dir,
        files=args.files,
        staged=args.staged,
        allow_readonly_update=args.allow_readonly_update,
    )
    if ok:
        print(f"[PASS] pre_commit_guard: clean ({project_dir})")
        return 0
    for item in findings:
        print(item)
    print(f"[FAIL] pre_commit_guard: {len(findings)} blocking issue(s) found.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
