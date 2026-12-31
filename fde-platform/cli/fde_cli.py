#!/usr/bin/env python3
"""Unified CLI for Enterprise FDE Platform (`fde-platform`).

Zero third-party dependencies (Python 3 stdlib only) so it runs out-of-the-box
with system `python3` while automatically delegating project checks/tests to
the project's `.venv` Python when present.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PLATFORM_DIR = Path(__file__).resolve().parent.parent
HOOKS_DIR = PLATFORM_DIR / "hooks"
RULES_DIR = PLATFORM_DIR / "rules"
SKILLS_DIR = PLATFORM_DIR / "skills"


# ---------------------------------------------------------------------------
# Helpers: version, lockfile, python detection, hashing
# ---------------------------------------------------------------------------

def _platform_version(platform_dir: Path = PLATFORM_DIR) -> str:
    vf = platform_dir / "VERSION"
    return vf.read_text(encoding="utf-8").strip() if vf.exists() else "2.0.0"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _detect_python(project_dir: Path) -> str:
    candidates = [
        project_dir / ".venv" / "bin" / "python",
        project_dir / ".venv" / "Scripts" / "python.exe",
        project_dir.parent / "reference" / ".venv" / "bin" / "python",
        Path(sys.executable),
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return sys.executable


def _read_lockfile(lock_path: Path) -> dict[str, Any]:
    raw = lock_path.read_text(encoding="utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Minimal fallback for simple key: value YAML
        data: dict[str, Any] = {}
        for line in raw.splitlines():
            s = line.strip()
            if not s or s.startswith("#") or ":" not in s:
                continue
            k, v = s.split(":", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
        return data


def _write_lockfile(lock_path: Path, data: dict[str, Any]) -> None:
    # JSON is valid YAML 1.2 and parses cleanly without PyYAML
    lock_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _run_cmd(cmd: list[str], cwd: Path, extra_env: dict[str, str] | None = None) -> int:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, check=False)
    return proc.returncode


def _collect_platform_managed_files(platform_dir: Path, mode: str) -> dict[str, Path]:
    """Return mapping of project-relative path -> source Path in platform_dir."""
    managed: dict[str, Path] = {}
    hard_rule = platform_dir / "rules" / "fde-hard-rules.md"
    if hard_rule.is_file():
        managed[".agents/rules/fde-hard-rules.md"] = hard_rule

    for group in ("core", "platform"):
        gdir = platform_dir / "skills" / group
        if gdir.is_dir():
            for skill_md in sorted(gdir.glob("*/SKILL.md")):
                sname = skill_md.parent.name
                managed[f".agents/skills/platform/{sname}/SKILL.md"] = skill_md

    if mode == "bootcamp":
        coach = platform_dir / "skills" / "adapters" / "fde-bootcamp-coach" / "SKILL.md"
        if coach.is_file():
            managed[".agents/skills/platform/fde-bootcamp-coach/SKILL.md"] = coach

    baseline = platform_dir / "baselines" / "four_dim_security_baseline.json"
    if baseline.is_file():
        managed["tests/baselines/four_dim_security_baseline.json"] = baseline

    schemas_dir = platform_dir / "schemas"
    if schemas_dir.is_dir():
        if mode == "lite":
            lite_sch = schemas_dir / "lite_spec.schema.json"
            if lite_sch.is_file():
                managed["schemas/lite_spec.schema.json"] = lite_sch
        else:
            for sch in sorted(schemas_dir.glob("*.schema.json")):
                managed[f"schemas/{sch.name}"] = sch

    return managed


# ---------------------------------------------------------------------------
# Subcommand: new (Platform -> Project)
# ---------------------------------------------------------------------------

def cmd_new(args: argparse.Namespace) -> int:
    out_dir = Path(args.out).resolve()
    if out_dir.exists() and any(out_dir.iterdir()) and not args.force:
        print(f"[FAIL] Target directory exists and is not empty: {out_dir} (pass --force to overwrite managed skeleton)")
        return 1

    platform_dir = Path(args.platform_dir).resolve() if args.platform_dir else PLATFORM_DIR
    p_ver = _platform_version(platform_dir)
    mode = args.mode
    adapter = args.adapter
    name = args.name
    client_name = args.client_name or f"{name}-Client"
    entity_prefix = args.entity_prefix or name.upper().replace("-", "_")[:8]

    dirs = [
        ".agents/rules",
        ".agents/skills/platform",
        ".agents/skills/project",
        "specs",
        "src/domain/tools",
        "data/business",
        "data/database",
        "data/knowledge",
        "tests",
        "deliverables",
        "upstream_candidates",
    ]
    if mode == "bootcamp":
        dirs.extend([
            "docs",
            "schemas",
            "starter",
            "tools",
            "student-project/01_business_discovery",
            "student-project/02_domain_model",
            "student-project/03_scenario_data",
            "student-project/04_architecture",
            "student-project/05_application",
            "student-project/06_evaluation",
            "student-project/07_delivery",
            "student-project/08_fde_asset_reuse",
            "student-project/specs",
        ])

    for rel in dirs:
        (out_dir / rel).mkdir(parents=True, exist_ok=True)

    managed = _collect_platform_managed_files(platform_dir, mode=mode)
    managed_hashes: dict[str, str] = {}
    for rel_dst, src_path in managed.items():
        dst = out_dir / rel_dst
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst)
        managed_hashes[rel_dst] = _sha256_file(dst)

    lock_data = {
        "schema_version": "1.0",
        "project_name": name,
        "platform_version": p_ver,
        "platform_path": str(platform_dir),
        "mode": mode,
        "adapter": adapter,
        "client_name": client_name,
        "entity_prefix": entity_prefix,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "managed_files": managed_hashes,
        "project_owned_paths": [
            ".agents/skills/project/",
            "specs/",
            "src/domain/",
            "data/knowledge/",
            "deliverables/",
        ],
    }
    _write_lockfile(out_dir / "fde.lock.yaml", lock_data)

    agents_md = (
        f"# AGENTS.md — {name}（基于 FDE Platform v{p_ver} 生成）\n\n"
        f"- **项目模式**：`{mode}` | **接入适配器**：`{adapter}`\n"
        "- **常驻规则**：动手前必须遵守 `.agents/rules/fde-hard-rules.md`。\n"
        "- **平台托管区（只读，随 `fde sync-platform` 升级）**：`.agents/rules/`、`.agents/skills/platform/`。\n"
        "- **项目业务区（可写，平台永不覆盖）**：`.agents/skills/project/`、`specs/`、`src/domain/`、`deliverables/`。\n"
        "- **上游反哺暂存**：遇到可跨项目复用的经验或漏洞，登记至 `upstream_candidates/`。\n"
    )
    (out_dir / "AGENTS.md").write_text(agents_md, encoding="utf-8")

    (out_dir / ".env.example").write_text(
        "LLM_MODE=mock\nOPERATION_MODE=copilot\nOPENAI_API_KEY=\n",
        encoding="utf-8",
    )
    if not (out_dir / ".env").exists():
        shutil.copy2(out_dir / ".env.example", out_dir / ".env")

    (out_dir / ".gitignore").write_text(
        ".env\n.env.local\n.venv/\n__pycache__/\n*.pyc\n.pytest_cache/\n.DS_Store\n*.db\n*.sqlite\n",
        encoding="utf-8",
    )
    (out_dir / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "0.1.0"\nrequires-python = ">=3.12"\ndependencies = ["fde-kernel>=2.0.0"]\n',
        encoding="utf-8",
    )

    # Seed starter domain code & spec templates (never overwrite user-owned files)
    tpl_root = platform_dir / "templates"
    starter_pairs: list[tuple[Path, Path]] = [
        (tpl_root / "code" / "storage_adapter.py.tmpl", out_dir / "src/domain/storage_adapter.py"),
        (tpl_root / "code" / "controlled_tool.py.tmpl", out_dir / "src/domain/tools/example_controlled_tool.py"),
    ]
    if mode == "lite":
        starter_pairs.append((tpl_root / "specs" / "lite_spec.template.yaml", out_dir / "specs/lite_spec.yaml"))
    elif mode == "full":
        starter_pairs.append((platform_dir / "blueprints" / "project_blueprint.template.yaml", out_dir / "specs/project_blueprint.yaml"))
    for src_p, dst_p in starter_pairs:
        if src_p.is_file() and not dst_p.exists():
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_p, dst_p)
    (out_dir / ".agents/skills/project/README.md").write_text(
        "# Project-Owned Skills\n\n本目录存放本项目专属 Skill；执行 `fde sync-platform` 时绝对不会被覆盖。\n",
        encoding="utf-8",
    )
    (out_dir / "upstream_candidates/README.md").write_text(
        "# Upstream Promotion Candidates\n\n"
        "将项目交付中发现的通用内核改进、Skill 补丁或跨行业 4D Bad Case 暂存于此。\n"
        "完成后运行 `fde_cli.py check-purity --target ./upstream_candidates --project-dir . --strict` 与 `fde_cli.py promote`。\n",
        encoding="utf-8",
    )
    intake_example = {
        "project": name,
        "requirements": [
            {
                "id": "REQ-001",
                "title": "示例：核实指标均值（需替换为实际 CSV 列）",
                "source": "业务访谈",
                "statement": "记录业务方提出的量化口径或痛点",
                "check": {"type": "hypothesis_only"},
            }
        ],
    }
    (out_dir / "requirements_intake.example.json").write_text(
        json.dumps(intake_example, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"[PASS] Generated FDE project '{name}' (mode={mode}, adapter={adapter}) at: {out_dir}")
    print(f"[INFO] Managed platform files installed: {len(managed_hashes)} (recorded in fde.lock.yaml)")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: sync-platform (Platform -> Project safe upgrade)
# ---------------------------------------------------------------------------

def cmd_sync_platform(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    lock_path = project_dir / "fde.lock.yaml"
    if not lock_path.is_file():
        print(f"[FAIL] Missing fde.lock.yaml in {project_dir}")
        return 1

    lock = _read_lockfile(lock_path)
    platform_dir = Path(args.platform_dir).resolve() if args.platform_dir else Path(lock.get("platform_path", PLATFORM_DIR))
    if not platform_dir.is_dir():
        print(f"[FAIL] Platform directory not found: {platform_dir}")
        return 1

    mode = str(lock.get("mode", "lite"))
    managed = _collect_platform_managed_files(platform_dir, mode=mode)
    old_hashes: dict[str, str] = lock.get("managed_files", {})

    adds: list[str] = []
    updates: list[str] = []
    unchanged: list[str] = []

    for rel_dst, src_path in managed.items():
        dst = project_dir / rel_dst
        src_hash = _sha256_file(src_path)
        if not dst.is_file():
            adds.append(rel_dst)
        elif _sha256_file(dst) != src_hash or old_hashes.get(rel_dst) != src_hash:
            updates.append(rel_dst)
        else:
            unchanged.append(rel_dst)

    print(f"[INFO] sync-platform ({lock.get('platform_version', '?')} -> {_platform_version(platform_dir)}) | project={project_dir}")
    print(f"  ADD={len(adds)}, UPDATE={len(updates)}, UNCHANGED={len(unchanged)}")
    for p in adds:
        print(f"  + ADD    {p}")
    for p in updates:
        print(f"  ~ UPDATE {p}")

    if not args.apply:
        print("[INFO] Dry-run only (project-owned paths untouched). Re-run with --apply to write updates.")
        return 0

    new_hashes: dict[str, str] = dict(old_hashes)
    for rel_dst in adds + updates:
        src_path = managed[rel_dst]
        dst = project_dir / rel_dst
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst)
        new_hashes[rel_dst] = _sha256_file(dst)

    lock["platform_version"] = _platform_version(platform_dir)
    lock["platform_path"] = str(platform_dir)
    lock["managed_files"] = new_hashes
    lock["synced_at"] = datetime.now(timezone.utc).isoformat()
    _write_lockfile(lock_path, lock)

    print(f"[PASS] Platform managed layer synced ({len(adds) + len(updates)} updated). Project-owned dirs untouched.")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: check-purity & promote (Project -> Platform upstream flow)
# ---------------------------------------------------------------------------

DEFAULT_FORBIDDEN_LITERALS = [
    "云帆优选",
    "ORD-2026",
    "CUST-0001",
    "SF10928374",
]

PURITY_REGEXES = [
    ("Unmasked China mobile phone", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]


def _scan_purity(
    target: Path,
    extra_terms: list[str],
    strict: bool = False,
) -> tuple[bool, list[str], int]:
    terms = [t for t in DEFAULT_FORBIDDEN_LITERALS + extra_terms if t and len(t.strip()) >= 2]
    files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
    violations: list[str] = []

    for f in files:
        if any(part in {"__pycache__", ".venv", ".git"} for part in f.parts):
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        rel = str(f.relative_to(target)) if target.is_dir() else f.name
        if f.name == "SKILL.md":
            if not text.startswith("---\n") or "\nname:" not in text[:400] or "\ndescription:" not in text[:600]:
                violations.append(f"{rel}:1 missing valid YAML frontmatter (name/description)")

        for lineno, line in enumerate(text.splitlines(), start=1):
            for term in terms:
                if term in line:
                    violations.append(f"{rel}:{lineno} leaked client/project term '{term}'")
            for label, pat in PURITY_REGEXES:
                if pat.search(line):
                    violations.append(f"{rel}:{lineno} detected {label}")
            if strict and (re.search(r"\[填写\s*[:：][^\]\n]*\]", line) or "tr-___" in line):
                violations.append(f"{rel}:{lineno} leftover template placeholder")

    return len(violations) == 0, violations, len(files)


def cmd_check_purity(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    if not target.exists():
        print(f"[FAIL] Target path does not exist: {target}")
        return 1

    extra_terms: list[str] = []
    if args.forbidden_terms:
        extra_terms.extend([x.strip() for x in args.forbidden_terms.split(",") if x.strip()])
    if args.project_dir:
        lock_path = Path(args.project_dir).resolve() / "fde.lock.yaml"
        if lock_path.is_file():
            lock = _read_lockfile(lock_path)
            for key in ("client_name", "entity_prefix"):
                val = str(lock.get(key, "")).strip()
                if val:
                    extra_terms.append(val)

    ok, violations, file_count = _scan_purity(target, extra_terms=extra_terms, strict=args.strict)
    if ok:
        print(f"[PASS] check-purity: {file_count} file(s) scanned, 0 leaks found ({target})")
        return 0
    for v in violations:
        print(f"[FAIL][PURITY] {v}")
    print(f"[FAIL] check-purity: {len(violations)} violation(s) across {file_count} file(s).")
    return 1


def cmd_promote(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    platform_dir = Path(args.platform_dir).resolve() if args.platform_dir else PLATFORM_DIR
    source = Path(args.source).resolve() if args.source else (project_dir / "upstream_candidates")
    if not source.exists():
        print(f"[FAIL] Candidate source does not exist: {source}")
        return 1

    extra_terms: list[str] = []
    lock_path = project_dir / "fde.lock.yaml"
    proj_name = project_dir.name
    p_ver = _platform_version(platform_dir)
    if lock_path.is_file():
        lock = _read_lockfile(lock_path)
        proj_name = str(lock.get("project_name", proj_name))
        p_ver = str(lock.get("platform_version", p_ver))
        for key in ("client_name", "entity_prefix"):
            val = str(lock.get(key, "")).strip()
            if val:
                extra_terms.append(val)

    ok, violations, file_count = _scan_purity(source, extra_terms=extra_terms, strict=True)
    if not ok:
        for v in violations:
            print(f"[BLOCK][PURITY] {v}")
        print("[FAIL] Promotion blocked by strict purity gate. Strip client-specific terms/PII first.")
        return 1

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", args.topic).strip("-") or "upstream-patch"
    bundle_dir = (
        Path(args.out_dir).resolve()
        if args.out_dir
        else (platform_dir / "incoming_promotions" / f"{proj_name}_{slug}")
    )
    if args.dry_run:
        print(f"[PASS] Purity gate passed ({file_count} file(s)). Dry-run bundle target: {bundle_dir}")
        return 0

    payload_dir = bundle_dir / "payload"
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    payload_dir.mkdir(parents=True, exist_ok=True)

    copied: list[str] = []
    if source.is_file():
        shutil.copy2(source, payload_dir / source.name)
        copied.append(source.name)
    else:
        for f in sorted(source.rglob("*")):
            if f.is_file() and f.name != "README.md" and ".git" not in f.parts:
                rel = f.relative_to(source)
                dst = payload_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)
                copied.append(rel.as_posix())

    rfc = (
        f"# Upstream Promotion RFC: {slug}\n\n"
        f"- **Source Project**: `{proj_name}`\n"
        f"- **Base Platform Version**: `{p_ver}`\n"
        f"- **Category**: `{args.category}`\n"
        f"- **Purity Gate**: PASS ({file_count} file(s) scanned, 0 leaks)\n"
        f"- **Created At**: `{datetime.now(timezone.utc).isoformat()}`\n\n"
        "## Included Files\n"
        + ("\n".join(f"- `payload/{p}`" for p in copied) if copied else "- *(none)*")
        + "\n\n## Review & Merge Checklist\n"
        "- [ ] Confirmed mechanism is parameterized (zero client hardcoding)\n"
        "- [ ] Platform tests pass after integrating payload\n"
        "- [ ] Target CHANGELOG & VERSION updated for downstream `fde sync-platform`\n\n"
        "## Suggested Git Commands\n"
        f"```bash\ncd {platform_dir}\ngit checkout -b upstream/{proj_name}-{slug}\n```\n"
    )
    (bundle_dir / "PROMOTION_RFC.md").write_text(rfc, encoding="utf-8")
    print(f"[PASS] Promotion bundle created: {bundle_dir} ({len(copied)} file(s) + PROMOTION_RFC.md)")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: verify-evidence (Multi-requirement -> Deterministic Truth -> Register)
# ---------------------------------------------------------------------------

def _parse_frontmatter(md_text: str) -> dict[str, str]:
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict[str, str] = {}
    for line in lines[1:]:
        s = line.strip()
        if s == "---":
            break
        if ":" in s and not s.startswith("#"):
            k, v = s.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta


def _profile_csv_directory(data_dir: Path) -> dict[str, Any]:
    profiles: dict[str, Any] = {}
    for csv_path in sorted(data_dir.rglob("*.csv")):
        rel = csv_path.relative_to(data_dir).as_posix()
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fp:
            reader = csv.DictReader(fp)
            rows = list(reader)
            headers = list(reader.fieldnames or [])

        col_stats: dict[str, Any] = {}
        for col in headers:
            vals = [((r.get(col) or "").strip()) for r in rows]
            non_empty = [v for v in vals if v != ""]
            empty_count = len(vals) - len(non_empty)

            nums: list[float] = []
            is_numeric = bool(non_empty)
            for v in non_empty:
                try:
                    nums.append(float(v))
                except ValueError:
                    is_numeric = False
                    break

            if is_numeric and nums:
                col_stats[col] = {
                    "type": "numeric",
                    "count": len(nums),
                    "empty_count": empty_count,
                    "mean": round(sum(nums) / len(nums), 4),
                    "min": min(nums),
                    "max": max(nums),
                }
            else:
                counts = Counter(non_empty)
                col_stats[col] = {
                    "type": "categorical",
                    "count": len(non_empty),
                    "empty_count": empty_count,
                    "distinct": len(counts),
                    "top_counts": dict(counts.most_common(8)),
                }

        dirty_rows = sum(1 for r in rows if str(r.get("is_dirty", "")).strip().lower() == "true")
        timeout_rows = sum(1 for r in rows if str(r.get("simulate_timeout", "")).strip().lower() == "true")

        profiles[rel] = {
            "path": str(csv_path),
            "name": csv_path.name,
            "row_count": len(rows),
            "columns": headers,
            "column_stats": col_stats,
            "dirty_flag_count": dirty_rows,
            "simulate_timeout_count": timeout_rows,
            "_rows": rows,
        }
    return profiles


def _profile_knowledge_directory(knowledge_dir: Path | None) -> dict[str, Any]:
    if not knowledge_dir or not knowledge_dir.is_dir():
        return {"docs": [], "by_status": {}, "by_version": {}, "has_version_conflict": False}
    docs: list[dict[str, Any]] = []
    by_status: Counter[str] = Counter()
    by_version: Counter[str] = Counter()
    for md_path in sorted(knowledge_dir.rglob("*.md")):
        text = md_path.read_text(encoding="utf-8", errors="ignore")
        fm = _parse_frontmatter(text)
        if fm:
            status = fm.get("status", "unknown")
            ver = fm.get("effective_version", "unknown")
            by_status[status] += 1
            by_version[ver] += 1
            docs.append({
                "file": md_path.name,
                "doc_id": fm.get("doc_id", md_path.stem),
                "effective_version": ver,
                "status": status,
            })
    has_conflict = (by_status.get("active", 0) > 0 and by_status.get("deprecated", 0) > 0) or len(by_version) > 1
    return {
        "docs": docs,
        "by_status": dict(by_status),
        "by_version": dict(by_version),
        "has_version_conflict": has_conflict,
    }


def _find_csv_profile(csv_profiles: dict[str, Any], target_file: str) -> dict[str, Any] | None:
    if target_file in csv_profiles:
        return csv_profiles[target_file]
    for rel, prof in csv_profiles.items():
        if prof["name"] == target_file or rel.endswith(f"/{target_file}"):
            return prof
    return None


def _evaluate_requirement(
    idx: int,
    req: dict[str, Any],
    csv_profiles: dict[str, Any],
    kb_profile: dict[str, Any],
) -> dict[str, Any]:
    ev_id = f"EV-{idx:03d}"
    req_id = req.get("id", f"REQ-{idx:03d}")
    title = req.get("title", req_id)
    source = req.get("source", "未注明来源")
    statement = req.get("statement", "")
    check = req.get("check") or {}
    ctype = check.get("type", "hypothesis_only")

    base = {
        "evidence_id": ev_id,
        "requirement_id": req_id,
        "title": title,
        "source": source,
        "statement": statement,
        "check_type": ctype,
    }

    if ctype == "hypothesis_only" or req.get("claim_type") == "assumption":
        return {
            **base,
            "classification": "ASSUMPTION",
            "source_file": None,
            "formula": "无直接原始数据支撑，禁止写入 FACT",
            "observed_value": None,
            "expected_value": check.get("expected"),
            "verification_plan": req.get("verification_plan") or "需在试点/UAT 期间采集真实遥测数据验证。",
        }

    if ctype == "knowledge_version_conflict":
        docs = kb_profile.get("docs", [])
        if not docs:
            return {
                **base,
                "classification": "UNKNOWN",
                "source_file": "knowledge/*.md",
                "formula": "扫描制度库 YAML Frontmatter",
                "observed_value": None,
                "expected_value": None,
                "clarification_needed": "未发现带 Frontmatter 的制度文档，需向客户索取现行与历史版本目录。",
            }
        has_conflict = kb_profile.get("has_version_conflict", False)
        active_vers = sorted({d["effective_version"] for d in docs if d["status"] == "active"})
        dep_vers = sorted({d["effective_version"] for d in docs if d["status"] != "active"})
        return {
            **base,
            "classification": "FACT" if has_conflict else "CONFLICT",
            "source_file": ", ".join(d["file"] for d in docs),
            "formula": "Frontmatter effective_version & status 分组统计",
            "observed_value": {"active": active_vers, "deprecated_or_other": dep_vers, "doc_count": len(docs)},
            "expected_value": check.get("expected", "active vs deprecated conflict"),
        }

    target_file = check.get("file", "")
    prof = _find_csv_profile(csv_profiles, target_file)
    if not prof:
        return {
            **base,
            "classification": "UNKNOWN",
            "source_file": target_file or None,
            "formula": f"查找数据文件 {target_file}",
            "observed_value": None,
            "expected_value": check.get("expected"),
            "clarification_needed": f"缺少数据文件 `{target_file}`，需向 IT/数仓提单补充导出。",
        }

    col = check.get("column", "")
    if ctype == "csv_mean":
        cstats = prof["column_stats"].get(col)
        if not cstats or cstats["type"] != "numeric":
            return {
                **base,
                "classification": "UNKNOWN",
                "source_file": prof["name"],
                "formula": f"mean({col})",
                "observed_value": None,
                "expected_value": check.get("expected"),
                "clarification_needed": f"`{prof['name']}` 中缺少数值列 `{col}`。",
            }
        actual = round(float(cstats["mean"]), 2)
        expected = check.get("expected")
        tol = float(check.get("tolerance", 1.0))
        verdict = "FACT"
        if expected is not None and abs(actual - float(expected)) > tol:
            verdict = "CONFLICT"
        return {
            **base,
            "classification": verdict,
            "source_file": prof["name"],
            "formula": f"SUM({col}) / {cstats['count']} rows",
            "observed_value": actual,
            "expected_value": expected,
            "tolerance": tol,
        }

    if ctype == "csv_share":
        rows = prof["_rows"]
        if col not in prof["columns"]:
            return {
                **base,
                "classification": "UNKNOWN",
                "source_file": prof["name"],
                "formula": f"share({col} in {check.get('values', [])})",
                "observed_value": None,
                "expected_value": check.get("expected"),
                "clarification_needed": f"`{prof['name']}` 中缺少列 `{col}`。",
            }
        targets = {str(v) for v in check.get("values", [])}
        matched = sum(1 for r in rows if (r.get(col) or "").strip() in targets)
        total = len(rows)
        actual_share = round(matched / total, 4) if total else 0.0
        expected = check.get("expected")
        tol = float(check.get("tolerance", 0.02))
        verdict = "FACT"
        if expected is not None:
            exp_norm = float(expected) / 100.0 if float(expected) > 1.0 else float(expected)
            if abs(actual_share - exp_norm) > tol:
                verdict = "CONFLICT"
        return {
            **base,
            "classification": verdict,
            "source_file": prof["name"],
            "formula": f"COUNT({col} in {sorted(targets)}) / {total} = {matched}/{total}",
            "observed_value": {"matched": matched, "total": total, "share": actual_share, "percent": f"{actual_share:.1%}"},
            "expected_value": expected,
            "tolerance": tol,
        }

    if ctype == "csv_count":
        rows = prof["_rows"]
        where = check.get("where") or {}
        for k in where:
            if k not in prof["columns"]:
                return {
                    **base,
                    "classification": "UNKNOWN",
                    "source_file": prof["name"],
                    "formula": f"COUNT(where {where})",
                    "observed_value": None,
                    "expected_value": check.get("expected"),
                    "clarification_needed": f"`{prof['name']}` 中缺少过滤列 `{k}`。",
                }
        matched = sum(1 for r in rows if all((r.get(k) or "").strip() == str(v) for k, v in where.items()))
        expected = check.get("expected")
        tol = int(check.get("tolerance", 0))
        verdict = "FACT"
        if expected is not None and abs(matched - int(expected)) > tol:
            verdict = "CONFLICT"
        return {
            **base,
            "classification": verdict,
            "source_file": prof["name"],
            "formula": f"COUNT(rows where {where}) / {len(rows)}",
            "observed_value": matched,
            "expected_value": expected,
        }

    return {
        **base,
        "classification": "UNKNOWN",
        "source_file": prof["name"],
        "formula": f"unsupported check type: {ctype}",
        "observed_value": None,
        "expected_value": check.get("expected"),
        "clarification_needed": f"未支持的检查类型 `{ctype}`，请人工确认口径。",
    }


def cmd_verify_evidence(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir).resolve()
    if not data_dir.is_dir():
        print(f"[FAIL] Data directory not found: {data_dir}")
        return 1

    knowledge_dir: Path | None = None
    if args.knowledge_dir:
        knowledge_dir = Path(args.knowledge_dir).resolve()
    else:
        for cand in (data_dir / "knowledge", data_dir.parent / "knowledge"):
            if cand.is_dir():
                knowledge_dir = cand
                break

    csv_profiles = _profile_csv_directory(data_dir)
    kb_profile = _profile_knowledge_directory(knowledge_dir)

    intake_items: list[dict[str, Any]] = []
    project_name = data_dir.parent.name if data_dir.name == "business" else data_dir.name
    if args.intake:
        intake_path = Path(args.intake).resolve()
        if not intake_path.is_file():
            print(f"[FAIL] Intake JSON not found: {intake_path}")
            return 1
        raw_intake = json.loads(intake_path.read_text(encoding="utf-8"))
        if isinstance(raw_intake, dict):
            project_name = raw_intake.get("project", project_name)
            intake_items = list(raw_intake.get("requirements", []))
        elif isinstance(raw_intake, list):
            intake_items = raw_intake

    evaluated = [_evaluate_requirement(i + 1, item, csv_profiles, kb_profile) for i, item in enumerate(intake_items)]

    # Strip internal _rows before saving JSON
    clean_csv_profiles = {}
    for rel, prof in csv_profiles.items():
        clean_csv_profiles[rel] = {k: v for k, v in prof.items() if k != "_rows"}

    counts = Counter(e["classification"] for e in evaluated)
    register = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": project_name,
        "data_dir": str(data_dir),
        "knowledge_dir": str(knowledge_dir) if knowledge_dir else None,
        "summary": {
            "total_requirements": len(evaluated),
            "FACT": counts.get("FACT", 0),
            "CONFLICT": counts.get("CONFLICT", 0),
            "ASSUMPTION": counts.get("ASSUMPTION", 0),
            "UNKNOWN": counts.get("UNKNOWN", 0),
            "csv_files_profiled": len(clean_csv_profiles),
            "knowledge_docs_profiled": len(kb_profile.get("docs", [])),
        },
        "evidence_items": evaluated,
        "dataset_profiles": clean_csv_profiles,
        "knowledge_profile": kb_profile,
    }

    out_dir = Path(args.out_dir).resolve() if args.out_dir else (Path.cwd() / "evidence_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    reg_path = out_dir / "evidence_register.json"
    md_path = out_dir / "fact_evidence_list.md"
    reg_path.write_text(json.dumps(register, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Build human-readable Markdown evidence list
    lines: list[str] = [
        f"# 事实与证据清单（{project_name}）",
        "",
        f"> 由 `fde_cli.py verify-evidence` 确定性生成于 `{register['generated_at']}`。"
        " **文档生成铁律：仅 `FACT` 项可作为已证实事实写入问题陈述与 Spec；`CONFLICT` 与 `UNKNOWN` 必须优先澄清；`ASSUMPTION` 必须附带验证计划。**",
        "",
        "## 总览统计",
        "",
        f"- 原始需求/断言总数：**{len(evaluated)}** 条",
        f"- ✅ **已证实事实（FACT）**：{counts.get('FACT', 0)} 条",
        f"- ⚠️ **与数据冲突（CONFLICT）**：{counts.get('CONFLICT', 0)} 条",
        f"- 🧪 **待验证假设（ASSUMPTION）**：{counts.get('ASSUMPTION', 0)} 条",
        f"- ❓ **数据缺口/待澄清（UNKNOWN）**：{counts.get('UNKNOWN', 0)} 条",
        "",
    ]

    sections = [
        ("FACT", "## 1. 已证实事实清单（FACT — 可直接写入正式文档与 Spec）"),
        ("CONFLICT", "## 2. 数据冲突清单（CONFLICT — 口述/预期与实测不符，需纠偏）"),
        ("ASSUMPTION", "## 3. 待验证假设清单（ASSUMPTION — 严禁写成 Fact，须绑定验证计划）"),
        ("UNKNOWN", "## 4. 数据缺口与待澄清问题单（UNKNOWN — 需向客户/IT 补数或确认）"),
    ]
    for cls, heading in sections:
        lines.append(heading)
        lines.append("")
        items = [e for e in evaluated if e["classification"] == cls]
        if not items:
            lines.append("- *(无)*")
            lines.append("")
            continue
        for e in items:
            obs = json.dumps(e["observed_value"], ensure_ascii=False) if e["observed_value"] is not None else "N/A"
            lines.append(
                f"- **[{e['evidence_id']}] {e['requirement_id']}｜{e['title']}**（来源：{e['source']}）\n"
                f"  - 原述：{e['statement']}\n"
                f"  - 依据与计算：`{e.get('source_file') or '-'}` ｜ `{e.get('formula')}` → 实测 **`{obs}`**（预期：`{e.get('expected_value')}`）"
            )
            if e.get("verification_plan"):
                lines.append(f"  - 验证计划：{e['verification_plan']}")
            if e.get("clarification_needed"):
                lines.append(f"  - 待澄清项：{e['clarification_needed']}")
        lines.append("")

    lines.append("## 5. 自动探查原始数据基线附录")
    lines.append("")
    for rel, prof in clean_csv_profiles.items():
        lines.append(f"### `{rel}`（共 {prof['row_count']} 行）")
        if prof["dirty_flag_count"] or prof["simulate_timeout_count"]:
            lines.append(
                f"- 质量标记：`is_dirty=true` 共 {prof['dirty_flag_count']} 条，`simulate_timeout=true` 共 {prof['simulate_timeout_count']} 条"
            )
        for cname, cinfo in prof["column_stats"].items():
            if cinfo["type"] == "numeric":
                lines.append(
                    f"- `{cname}`（数值，空值 {cinfo['empty_count']}）：mean={cinfo['mean']}，min={cinfo['min']}，max={cinfo['max']}"
                )
            else:
                lines.append(
                    f"- `{cname}`（分类，基数 {cinfo['distinct']}，空值 {cinfo['empty_count']}）：Top={cinfo['top_counts']}"
                )
        lines.append("")

    if kb_profile.get("docs"):
        lines.append("### 知识库版本与状态分布")
        lines.append(f"- 版本分布：`{kb_profile['by_version']}` ｜ 状态分布：`{kb_profile['by_status']}` ｜ 存在新旧冲突：`{kb_profile['has_version_conflict']}`")
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")

    print(
        f"[PASS] verify-evidence complete: total={len(evaluated)} "
        f"(FACT={counts.get('FACT', 0)}, CONFLICT={counts.get('CONFLICT', 0)}, "
        f"ASSUMPTION={counts.get('ASSUMPTION', 0)}, UNKNOWN={counts.get('UNKNOWN', 0)})"
    )
    print(f"[INFO] Register JSON : {reg_path}")
    print(f"[INFO] Evidence List : {md_path}")
    return 0


# ---------------------------------------------------------------------------
# Subcommands: Bootcamp / Project Convenience Wrappers
# ---------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    for rel in [
        ".agents/skills",
        ".agents/rules",
        "docs",
        "data",
        "schemas",
        "starter",
        "tools",
        "student-project/01_business_discovery",
        "student-project/02_domain_model",
        "student-project/03_scenario_data",
        "student-project/04_architecture",
        "student-project/05_application",
        "student-project/06_evaluation",
        "student-project/07_delivery",
        "student-project/08_fde_asset_reuse",
        "student-project/specs",
    ]:
        (project_dir / rel).mkdir(parents=True, exist_ok=True)
    hard_rule = RULES_DIR / "fde-hard-rules.md"
    dst_rule = project_dir / ".agents/rules/fde-hard-rules.md"
    if hard_rule.is_file() and not dst_rule.exists():
        shutil.copy2(hard_rule, dst_rule)
    print(f"[PASS] Initialized standard FDE directory layout at: {project_dir}")
    return 0


def _copy_tree_no_overwrite(src: Path, dst: Path, copied: list[str], skipped: list[str], dry_run: bool) -> None:
    for item in sorted(src.rglob("*")):
        if item.name == ".DS_Store" or "__pycache__" in item.parts or ".venv" in item.parts:
            continue
        rel = item.relative_to(src)
        target = dst / rel
        if item.is_dir():
            if not dry_run:
                target.mkdir(parents=True, exist_ok=True)
            continue
        if target.exists():
            skipped.append(str(target))
            continue
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
        copied.append(str(target))


def cmd_mount(args: argparse.Namespace) -> int:
    day = args.day
    pack_dir = Path(args.pack_dir).resolve()
    project_dir = Path(args.project_dir).resolve()
    if not pack_dir.is_dir():
        print(f"[FAIL] Pack directory does not exist: {pack_dir}")
        return 1

    copied: list[str] = []
    skipped: list[str] = []
    mount_subdirs = ["data", "schemas", "tools"]
    if day == 3:
        mount_subdirs.append("starter")

    for sub in mount_subdirs:
        src_sub = pack_dir / sub
        if src_sub.is_dir():
            _copy_tree_no_overwrite(src_sub, project_dir / sub, copied, skipped, args.dry_run)

    # Day 3: sync student-project/specs/*.yaml -> data/specs/ (without clobbering existing)
    if day == 3:
        sp_specs = project_dir / "student-project" / "specs"
        if sp_specs.is_dir():
            for y in sorted(sp_specs.glob("*.yaml")):
                dst = project_dir / "data" / "specs" / y.name
                if not dst.exists():
                    if not args.dry_run:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(y, dst)
                    copied.append(str(dst))

    print(f"[PASS] mount --day {day} ({'dry-run' if args.dry_run else 'applied'}): copied={len(copied)}, protected/skipped={len(skipped)}")
    return 0


SCAFFOLD_MAP: dict[int, dict[str, list[tuple[str, str]]]] = {
    1: {
        "m1": [
            ("problem_statement.template.md", "student-project/01_business_discovery/problem_statement.md"),
            ("five_whys.template.md", "student-project/01_business_discovery/five_whys.md"),
            ("fact_assumption_unknown.template.md", "student-project/01_business_discovery/fact_assumption_unknown.md"),
            ("stakeholder_raci_and_delivery_plan.template.md", "student-project/01_business_discovery/stakeholder_raci_and_delivery_plan.md"),
            ("discovery_brief.template.yaml", "student-project/specs/discovery_brief.yaml"),
        ],
        "m2": [
            ("scenario_cards.template.md", "student-project/03_scenario_data/scenario_cards.md"),
            ("scenario_cards.template.yaml", "student-project/specs/scenario_cards.yaml"),
            ("m5-actor-model.template.yaml", "student-project/specs/m5-actor-model.yaml"),
        ],
        "m3": [
            ("domain_model.template.md", "student-project/02_domain_model/domain_model.md"),
            ("state_machine.template.md", "student-project/02_domain_model/state_machine.md"),
            ("m1-object-model.template.yaml", "student-project/specs/m1-object-model.yaml"),
        ],
    },
    2: {
        "data": [
            ("data_governance_pack.template.md", "student-project/03_scenario_data/data_governance_pack.md"),
            ("data_readiness.template.md", "student-project/03_scenario_data/data_readiness.md"),
        ],
        "rules": [
            ("m3-rule-model.template.yaml", "student-project/specs/m3-rule-model.yaml"),
            ("m2-behavior.template.yaml", "student-project/specs/m2-behavior.yaml"),
        ],
        "governance": [
            ("ai_governance_eval_spec.template.md", "student-project/06_evaluation/ai_governance_eval_spec.md"),
        ],
        "freeze": [
            ("mvp_prd_freeze_summary.template.md", "student-project/03_scenario_data/mvp_prd_freeze_summary.md"),
        ],
    },
    3: {
        "arch": [
            ("functional_requirements.template.md", "student-project/04_architecture/functional_requirements.md"),
            ("workflow.template.md", "student-project/04_architecture/workflow.md"),
            ("architecture.template.md", "student-project/04_architecture/architecture.md"),
            ("tech_selection_adr.template.md", "student-project/04_architecture/tech_selection_adr.md"),
            ("database_design.template.md", "student-project/04_architecture/database_design.md"),
            ("tool_specs.template.md", "student-project/04_architecture/tool_specs.md"),
            ("prompt_and_context_design.template.md", "student-project/04_architecture/prompt_and_context_design.md"),
        ],
        "plan": [
            ("implementation_plan.template.md", "student-project/04_architecture/implementation_plan.md"),
            ("test_plan.template.md", "student-project/04_architecture/test_plan.md"),
        ],
    },
    4: {
        "e2e": [
            ("05_application_README.template.md", "student-project/05_application/README.md"),
        ],
        "audit": [
            ("security_audit_report.template.md", "student-project/05_application/security_audit_report.md"),
        ],
    },
    5: {
        "report": [("evaluation_report.template.md", "student-project/06_evaluation/evaluation_report.md")],
        "uat": [("uat_plan.template.md", "student-project/07_delivery/uat_plan.md")],
        "runbook": [("cs_sop_and_runbook.template.md", "student-project/07_delivery/cs_sop_and_runbook.md")],
        "risk": [("risk_and_monitoring_plan.template.md", "student-project/06_evaluation/risk_and_monitoring_plan.md")],
        "roi": [("roi.template.md", "student-project/07_delivery/roi.md")],
    },
    6: {
        "manifest": [("kernel_reuse_manifest.template.yaml", "student-project/08_fde_asset_reuse/kernel_reuse_manifest.yaml")],
        "skill": [("reusable_skill.template.md", "student-project/08_fde_asset_reuse/reusable_skill.md")],
        "blueprint": [("new_industry_blueprint.template.yaml", "student-project/08_fde_asset_reuse/new_industry_blueprint.yaml")],
        "pitch": [("demo_script.template.md", "student-project/07_delivery/demo_script.md")],
        "retro": [("project_retrospective.template.md", "student-project/07_delivery/project_retrospective.md")],
        "cert": [("governance_certificate.template.md", "student-project/07_delivery/governance_certificate.md")],
    },
}


def cmd_scaffold(args: argparse.Namespace) -> int:
    day = args.day
    step = args.step
    pack_dir = Path(args.pack_dir).resolve()
    project_dir = Path(args.project_dir).resolve()
    tpl_dir = pack_dir / "templates"
    if not tpl_dir.is_dir():
        print(f"[FAIL] Templates directory not found: {tpl_dir}")
        return 1

    day_steps = SCAFFOLD_MAP.get(day, {})
    if step == "all":
        pairs = [pair for plist in day_steps.values() for pair in plist]
    elif step in day_steps:
        pairs = day_steps[step]
    else:
        print(f"[FAIL] Unknown step '{step}' for Day {day}. Available: {sorted(day_steps.keys()) + ['all']}")
        return 1

    created = 0
    skipped = 0
    for src_name, dst_rel in pairs:
        src = tpl_dir / src_name
        dst = project_dir / dst_rel
        if not src.is_file():
            print(f"[WARN] Missing template in pack: {src}")
            continue
        if dst.exists() and not args.force:
            skipped += 1
            print(f"  = SKIP (exists) {dst_rel}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        created += 1
        print(f"  + CREATED       {dst_rel}")

    print(f"[PASS] scaffold Day {day} ({step}): created={created}, skipped={skipped}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    py = _detect_python(project_dir)
    print(f"[INFO] Project: {project_dir}")
    print(f"[INFO] Python : {py}")

    lock_path = project_dir / "fde.lock.yaml"
    if lock_path.is_file():
        lock = _read_lockfile(lock_path)
        print(f"[INFO] Platform Lock: v{lock.get('platform_version')} (mode={lock.get('mode')}, adapter={lock.get('adapter')})")

    markers = [
        ("Day 0 Config", (project_dir / "AGENTS.md").is_file() and (project_dir / ".gitignore").is_file()),
        ("Day 1 Specs (M1-M3)", (project_dir / "student-project/specs/m1-object-model.yaml").is_file()),
        ("Day 2 Frozen Rules", (project_dir / "student-project/specs/m3-rule-model.yaml").is_file()),
        ("Day 3 Starter & Arch", (project_dir / "starter/src").is_dir() and (project_dir / "student-project/04_architecture/architecture.md").is_file()),
        ("Day 4 Audit Report", (project_dir / "student-project/05_application/security_audit_report.md").is_file()),
        ("Day 5 4D Eval & ROI", (project_dir / "starter/.data/eval_report_4d.json").is_file() or (project_dir / "student-project/07_delivery/roi.md").is_file()),
        ("Day 6 Reuse 3-Pack", (project_dir / "student-project/08_fde_asset_reuse/kernel_reuse_manifest.yaml").is_file()),
    ]
    for label, ok in markers:
        print(f"  [{'DONE' if ok else 'TODO'}] {label}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    py = _detect_python(project_dir)
    day = args.day
    if day == 0:
        script = project_dir / "tools" / "check_day0_setup.py"
        if not script.is_file():
            print(f"[FAIL] Missing {script}")
            return 1
        cmd = [py, str(script), "--project-dir", str(project_dir)]
        if args.allow_template_mode:
            cmd.append("--allow-template-mode")
        return _run_cmd(cmd, project_dir)

    script = project_dir / "tools" / f"check_day{day}_deliverables.py"
    if not script.is_file():
        print(f"[FAIL] Missing {script}")
        return 1
    cmd = [py, str(script), "--project-dir", str(project_dir), "--step", args.step]
    return _run_cmd(cmd, project_dir)


def cmd_gate(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    py = _detect_python(project_dir)
    script = project_dir / "tools" / "gate_check.py"
    if not script.is_file():
        print(f"[FAIL] Missing {script}")
        return 1
    cmd = [
        py,
        str(script),
        "--gate",
        args.gate,
        "--specs-dir",
        str(project_dir / "student-project" / "specs"),
        "--project-dir",
        str(project_dir / "starter"),
        "--student-project",
        str(project_dir / "student-project"),
        "--python",
        py,
    ]
    return _run_cmd(cmd, project_dir)


def cmd_db_reset(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    starter_dir = project_dir / "starter"
    if not (starter_dir / "src" / "core" / "db.py").is_file():
        print(f"[FAIL] Missing starter/src/core/db.py under {project_dir}")
        return 1
    py = _detect_python(project_dir)
    code = (
        "import sys; sys.path.insert(0, 'src'); "
        "from core.config import RuntimeConfig; from core.db import DatabaseManager; "
        "cfg = RuntimeConfig(); db = DatabaseManager(cfg.db_path, cfg.csv_dir); "
        "db.init_schema_and_seed(force_reseed=True); "
        "tables = ['customers','products','orders','logistics','after_sales','service_tickets','approval_requests','audit_logs']; "
        "print({t: db.query_one(f'SELECT COUNT(*) c FROM {t}')['c'] for t in tables})"
    )
    return _run_cmd([py, "-c", code], starter_dir)


def cmd_eval4d(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    starter_dir = project_dir / "starter"
    if not (starter_dir / "tests" / "test_4d_adversarial.py").is_file():
        print(f"[FAIL] Missing starter/tests/test_4d_adversarial.py under {project_dir}")
        return 1
    py = _detect_python(project_dir)
    rc = _run_cmd([py, "-m", "pytest", "tests/test_4d_adversarial.py", "-v"], starter_dir, extra_env={"LLM_MODE": "mock"})
    report = starter_dir / ".data" / "eval_report_4d.json"
    if report.is_file():
        data = json.loads(report.read_text(encoding="utf-8"))
        print(f"[INFO] 4D report: {report} | summary={data.get('summary') or data.get('dimensions')}")
    return rc


def cmd_roi(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    py = _detect_python(project_dir)
    telemetry = project_dir / "data" / "operations" / "pilot_telemetry_w1_w2.json"
    t_script = project_dir / "tools" / "analyze_pilot_telemetry.py"
    if telemetry.is_file() and t_script.is_file():
        rc_t = _run_cmd([py, str(t_script), "--input", str(telemetry)], project_dir)
        if rc_t != 0:
            return rc_t

    roi_script = project_dir / "tools" / "roi_calc.py"
    if not roi_script.is_file():
        print(f"[FAIL] Missing {roi_script}")
        return 1
    cmd = [
        py,
        str(roi_script),
        "--mode",
        "both",
        "--coverage",
        str(args.coverage),
        "--resolution",
        str(args.resolution),
    ]
    eval_report = project_dir / "starter" / ".data" / "eval_report_4d.json"
    if eval_report.is_file():
        cmd.extend(["--eval-report", str(eval_report)])
    return _run_cmd(cmd, project_dir)


def cmd_checkpoint(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir).resolve()
    day = args.day
    rc_check = cmd_check(argparse.Namespace(project_dir=str(project_dir), day=day, step="all", allow_template_mode=False))
    rc_gate = 0
    if day in (1, 2, 3, 4, 5, 6):
        gate_arg = "all" if day == 6 else str(day)
        if (project_dir / "tools" / "gate_check.py").is_file():
            rc_gate = cmd_gate(argparse.Namespace(project_dir=str(project_dir), gate=gate_arg))

    guard_script = HOOKS_DIR / "pre_commit_guard.py"
    rc_guard = 0
    if guard_script.is_file():
        rc_guard = _run_cmd([sys.executable, str(guard_script), "--project-dir", str(project_dir)], project_dir)

    today = datetime.now().strftime("%Y-%m-%d")
    print("\n--- Task Log Snippet (append to student-project/07_delivery/ai_agent_task_log.md) ---")
    print(f"### Day {day} Checkpoint ({today})")
    print(f"- **check_day{day}**: {'PASS' if rc_check == 0 else 'FAIL'}")
    if day >= 1:
        print(f"- **Gate**: {'PASS' if rc_gate == 0 else 'FAIL'}")
    print(f"- **pre_commit_guard**: {'PASS' if rc_guard == 0 else 'FAIL'}")
    print("\n--- Suggested Git Commands ---")
    print(f'git add -A && git commit -m "day{day}: verified deliverables and gate" && git tag day{day}-verified')
    return 0 if (rc_check == 0 and rc_gate == 0 and rc_guard == 0) else 1


def cmd_templates(args: argparse.Namespace) -> int:
    platform_dir = Path(args.platform_dir).resolve() if getattr(args, "platform_dir", "") else PLATFORM_DIR
    tpl_root = platform_dir / "templates"
    if not tpl_root.is_dir():
        print(f"[FAIL] Templates directory not found: {tpl_root}")
        return 1

    if args.tpl_action == "list":
        cats = ["code", "specs", "docs", "ops_eval"] if args.category == "all" else [args.category]
        total = 0
        for cat in cats:
            cdir = tpl_root / cat
            if not cdir.is_dir():
                continue
            files = sorted(p.relative_to(tpl_root).as_posix() for p in cdir.rglob("*") if p.is_file())
            print(f"[{cat}] ({len(files)})")
            for f in files:
                print(f"  - {f}")
            total += len(files)
        print(f"[PASS] Listed {total} universal template(s) under {tpl_root}")
        return 0

    # copy
    project_dir = Path(args.project_dir).resolve()
    cat = args.category
    if cat == "all":
        print("[FAIL] Please specify a concrete --category (code|specs|docs|ops_eval) for copy.")
        return 1

    src_base = tpl_root / cat
    if cat == "docs":
        src_base = src_base / args.mode
    if not src_base.is_dir():
        print(f"[FAIL] Source template directory missing: {src_base}")
        return 1

    dst_map = {
        "code": project_dir / "src" / "domain" / "_templates",
        "specs": project_dir / "specs" / "_templates",
        "docs": project_dir / "deliverables" / "_templates",
        "ops_eval": project_dir / "deliverables" / "_ops_eval_templates",
    }
    dst_base = dst_map[cat]
    dst_base.mkdir(parents=True, exist_ok=True)
    copied = 0
    skipped = 0
    for src_f in sorted(p for p in src_base.rglob("*") if p.is_file()):
        rel = src_f.relative_to(src_base)
        dst_f = dst_base / rel
        if dst_f.exists() and not args.force:
            skipped += 1
            continue
        dst_f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_f, dst_f)
        copied += 1
    print(f"[PASS] templates copy ({cat}): copied={copied}, skipped={skipped} -> {dst_base}")
    return 0


# ---------------------------------------------------------------------------
# Argument Parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fde", description="Enterprise FDE Platform Unified CLI")
    sub = p.add_subparsers(dest="command", required=True)

    # Platform lifecycle
    p_new = sub.add_parser("new", help="Generate a new Core+Overlay FDE project from platform")
    p_new.add_argument("--name", required=True)
    p_new.add_argument("--out", required=True)
    p_new.add_argument("--mode", default="lite", choices=["lite", "full", "bootcamp"])
    p_new.add_argument("--adapter", default="standard_api", choices=["standard_api", "local_private_engine", "browser_bridge", "im_multi_agent"])
    p_new.add_argument("--client-name", default="")
    p_new.add_argument("--entity-prefix", default="")
    p_new.add_argument("--platform-dir", default="")
    p_new.add_argument("--force", action="store_true")

    p_sync = sub.add_parser("sync-platform", help="Safely upgrade platform-managed skills/rules in downstream project")
    p_sync.add_argument("--project-dir", default=".")
    p_sync.add_argument("--platform-dir", default="")
    p_sync.add_argument("--dry-run", action="store_true")
    p_sync.add_argument("--apply", action="store_true")

    p_pur = sub.add_parser("check-purity", help="Scan target files for client leakage or PII before upstream promotion")
    p_pur.add_argument("--target", required=True)
    p_pur.add_argument("--project-dir", default="")
    p_pur.add_argument("--forbidden-terms", default="")
    p_pur.add_argument("--strict", action="store_true")

    p_pro = sub.add_parser("promote", help="Validate purity and package sanitized upstream promotion RFC bundle")
    p_pro.add_argument("--project-dir", default=".")
    p_pro.add_argument("--platform-dir", default="")
    p_pro.add_argument("--topic", required=True)
    p_pro.add_argument("--category", default="skill", choices=["kernel", "skill", "baseline", "template"])
    p_pro.add_argument("--source", default="")
    p_pro.add_argument("--out-dir", default="")
    p_pro.add_argument("--dry-run", action="store_true")

    # Deterministic evidence verification
    p_ev = sub.add_parser("verify-evidence", help="Verify multiple requirements against raw data into FACT/CONFLICT/ASSUMPTION/UNKNOWN register")
    p_ev.add_argument("--data-dir", required=True)
    p_ev.add_argument("--knowledge-dir", default="")
    p_ev.add_argument("--intake", default="")
    p_ev.add_argument("--out-dir", default="")

    # Project & Bootcamp wrappers
    p_st = sub.add_parser("status", help="Show project progress and environment summary")
    p_st.add_argument("--project-dir", default=".")

    p_init = sub.add_parser("init", help="Initialize Day 0 directory layout safely")
    p_init.add_argument("--project-dir", default=".")

    p_mnt = sub.add_parser("mount", help="Mount a day pack safely without overwriting configs or deliverables")
    p_mnt.add_argument("--day", type=int, required=True, choices=range(1, 7))
    p_mnt.add_argument("--pack-dir", required=True)
    p_mnt.add_argument("--project-dir", default=".")
    p_mnt.add_argument("--dry-run", action="store_true")

    p_scf = sub.add_parser("scaffold", help="Copy step-specific blank templates safely without overwriting")
    p_scf.add_argument("--day", type=int, required=True, choices=range(1, 7))
    p_scf.add_argument("--step", default="all")
    p_scf.add_argument("--pack-dir", required=True)
    p_scf.add_argument("--project-dir", default=".")
    p_scf.add_argument("--force", action="store_true")

    p_chk = sub.add_parser("check", help="Run check_day0_setup or check_dayN_deliverables")
    p_chk.add_argument("--day", type=int, required=True, choices=range(0, 7))
    p_chk.add_argument("--step", default="all")
    p_chk.add_argument("--project-dir", default=".")
    p_chk.add_argument("--allow-template-mode", action="store_true")

    p_gate = sub.add_parser("gate", help="Run gate_check.py with auto-resolved paths")
    p_gate.add_argument("gate", choices=["1", "2", "3", "4", "5", "all"])
    p_gate.add_argument("--project-dir", default=".")

    p_db = sub.add_parser("db-reset", help="Re-seed 8 SQLite tables in starter/")
    p_db.add_argument("--project-dir", default=".")

    p_e4 = sub.add_parser("eval4d", help="Run 24-case 4D adversarial test suite in starter/")
    p_e4.add_argument("--project-dir", default=".")

    p_roi = sub.add_parser("roi", help="Run pilot telemetry aggregation and dual-caliber ROI")
    p_roi.add_argument("--project-dir", default=".")
    p_roi.add_argument("--coverage", type=float, default=0.58)
    p_roi.add_argument("--resolution", type=float, default=0.77)

    p_cp = sub.add_parser("checkpoint", help="Run day check + gate + guard and print Task Log & git tag commands")
    p_cp.add_argument("--day", type=int, required=True, choices=range(0, 7))
    p_cp.add_argument("--project-dir", default=".")

    p_tpl = sub.add_parser("templates", help="List or copy universal 4-category FDE templates")
    tpl_sub = p_tpl.add_subparsers(dest="tpl_action", required=True)
    p_tpl_list = tpl_sub.add_parser("list", help="List available platform templates")
    p_tpl_list.add_argument("--category", default="all", choices=["all", "code", "specs", "docs", "ops_eval"])
    p_tpl_list.add_argument("--platform-dir", default="")

    p_tpl_cp = tpl_sub.add_parser("copy", help="Safely copy templates into a project without overwriting")
    p_tpl_cp.add_argument("--category", required=True, choices=["code", "specs", "docs", "ops_eval"])
    p_tpl_cp.add_argument("--mode", default="lite", choices=["lite", "full"])
    p_tpl_cp.add_argument("--project-dir", default=".")
    p_tpl_cp.add_argument("--platform-dir", default="")
    p_tpl_cp.add_argument("--force", action="store_true")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "new": cmd_new,
        "sync-platform": cmd_sync_platform,
        "check-purity": cmd_check_purity,
        "promote": cmd_promote,
        "verify-evidence": cmd_verify_evidence,
        "status": cmd_status,
        "init": cmd_init,
        "mount": cmd_mount,
        "scaffold": cmd_scaffold,
        "check": cmd_check,
        "gate": cmd_gate,
        "db-reset": cmd_db_reset,
        "eval4d": cmd_eval4d,
        "roi": cmd_roi,
        "checkpoint": cmd_checkpoint,
        "templates": cmd_templates,
    }
    return dispatch[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
