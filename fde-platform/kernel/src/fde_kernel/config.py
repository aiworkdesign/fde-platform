"""Slot 1a: Parameterized runtime configuration and .env loader."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from .env without overriding existing process env vars."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


def load_spec_data(path: Path) -> dict[str, Any]:
    """Load YAML or JSON-compatible YAML safely (with PyYAML fallback to stdlib JSON)."""
    raw = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(raw) or {}
    except ImportError:
        import json

        return json.loads(raw)


@dataclass
class KernelConfig:
    """Domain-agnostic configuration for Enterprise FDE runtime."""

    project_dir: Path = field(default_factory=lambda: Path.cwd())
    llm_mode: str = field(default_factory=lambda: os.getenv("LLM_MODE", "mock"))
    operation_mode: str = field(default_factory=lambda: os.getenv("OPERATION_MODE", "copilot"))
    active_policy_version: str | None = field(
        default_factory=lambda: os.getenv("ACTIVE_POLICY_VERSION") or None
    )
    active_policy_status: str = field(default_factory=lambda: os.getenv("ACTIVE_POLICY_STATUS", "active"))
    enable_rag_version_filter: bool = True
    high_value_threshold_cents: int = 100000
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_base_url: str = field(
        default_factory=lambda: os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    )
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    db_path: Path = field(default_factory=lambda: Path(":memory:"))
    data_dir: Path | None = None
    specs_dir: Path | None = None
    knowledge_dir: Path | None = None

    def __post_init__(self) -> None:
        self.project_dir = Path(self.project_dir)
        if self.data_dir is None:
            self.data_dir = self.project_dir / "data"
        if self.specs_dir is None:
            self.specs_dir = self.project_dir / "specs"
        if self.knowledge_dir is None:
            self.knowledge_dir = self.data_dir / "knowledge"
