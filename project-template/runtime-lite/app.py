"""Minimal CLI / Webhook entry point for Lite production deployment."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from domain.handler import handle_lite_turn


def main() -> None:
    mode = os.getenv("OPERATION_MODE", "auto")
    print(f"FDE Lite Runtime ready (OPERATION_MODE={mode}). Type 'quit' to exit.")
    while True:
        try:
            query = input("\nUser> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not query or query.lower() in {"quit", "exit"}:
            break
        res = handle_lite_turn(query, mode=mode)
        print(f"Agent> {res.reply} (blocked={res.blocked}, approval={res.requires_approval})")


if __name__ == "__main__":
    main()
