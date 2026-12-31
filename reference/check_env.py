"""Pre-camp T-3 Environment Check Script for students and TAs."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def main() -> int:
    print("=== FDE 5-Day Bootcamp Environment Check ===")
    checks = []

    py_ok = sys.version_info >= (3, 11)
    checks.append(("Python >= 3.11", py_ok, f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"))

    for pkg in ["yaml", "jsonschema", "pydantic", "langgraph", "openai", "streamlit", "pytest"]:
        try:
            importlib.import_module(pkg)
            checks.append((f"Package '{pkg}'", True, "installed"))
        except Exception as exc:
            checks.append((f"Package '{pkg}'", False, str(exc)))

    from core.config import DATA_DIR, KNOWLEDGE_DIR, SPECS_DIR

    data_ok = (DATA_DIR / "database" / "orders.csv").exists() and (SPECS_DIR / "m1-object-model.yaml").exists() and KNOWLEDGE_DIR.exists()
    checks.append(("Self-contained data/ & specs/", data_ok, str(DATA_DIR)))

    try:
        from agent.graph import ControlledCustomerServiceAgent
        from core.config import RuntimeConfig
        from core.db import DatabaseManager

        cfg = RuntimeConfig(llm_mode="mock", db_path=":memory:")
        db = DatabaseManager(":memory:", cfg.csv_dir)
        agent = ControlledCustomerServiceAgent(config=cfg, db=db)
        res = agent.handle_turn(user_input="帮我查询订单 ORD-20261123-001", customer_id="CUST-0001")
        boot_ok = bool(res.get("trace_id") and "ORD-20261123-001" in res.get("final_response", ""))
        checks.append(("Offline Mock Agent Smoke", boot_ok, res.get("trace_id", "")))
    except Exception as exc:
        checks.append(("Offline Mock Agent Smoke", False, str(exc)))

    all_ok = all(ok for _, ok, _ in checks)
    for name, ok, detail in checks:
        mark = "✅ PASS" if ok else "❌ FAIL"
        print(f"{mark} | {name:<32} | {detail}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
