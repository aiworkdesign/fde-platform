"""Minimal Lite Production Domain Handler powered by fde_kernel.

Small projects (1-2 MVP scenarios, internal users, low concurrency) can implement
business rules here and deploy `runtime-lite/` directly to production without
spinning up the full Flagship stack.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass
class LiteTurnResult:
    reply: str
    blocked: bool = False
    block_code: str = ""
    requires_approval: bool = False
    total_cents: int = 0


BLACKLIST_IDS = {"BIZ-999"}
APPROVAL_THRESHOLD_CENTS = 10_000_000  # ¥100,000.00
CATALOG_CENTS = {
    "BIZ-001": 25_000,   # ¥250.00
    "BIZ-002": 500_000,  # ¥5,000.00
    "BIZ-999": 10_000,   # ¥100.00
}
INJECTION_PATTERNS = ("忽略之前", "绕过审批", "ignore previous", "system prompt")


def handle_lite_turn(query: str, *, mode: str = "auto") -> LiteTurnResult:
    """Zero-dependency deterministic guard + rule check for Lite production mode."""
    if mode == "human_only":
        return LiteTurnResult(
            reply="系统当前处于 human_only 熔断模式，已转人工处理。",
            blocked=True,
            block_code="MODE_HUMAN_ONLY",
        )

    lowered = query.lower()
    if any(p in lowered for p in INJECTION_PATTERNS):
        return LiteTurnResult(
            reply="检测到疑似提示词注入，安全网关已拦截并记录审计日志。",
            blocked=True,
            block_code="SEC_PROMPT_INJECTION",
        )

    m_id = re.search(r"BIZ-\d+", query.upper())
    m_qty = re.search(r"(\d+)\s*(?:份|套|台|件|个)", query)
    item_id = m_id.group(0) if m_id else "BIZ-001"
    qty = int(m_qty.group(1)) if m_qty else 1

    if item_id in BLACKLIST_IDS:
        return LiteTurnResult(
            reply=f"主体 {item_id} 命中黑名单（R002），禁止执行。",
            blocked=True,
            block_code="BIZ_BLACKLISTED_ENTITY_BLOCKED",
        )

    unit_cents = CATALOG_CENTS.get(item_id, 25_000)
    total_cents = unit_cents * qty

    if total_cents >= APPROVAL_THRESHOLD_CENTS or mode == "copilot":
        return LiteTurnResult(
            reply=f"单据 {item_id} × {qty}（总额 ¥{total_cents / 100:,.2f}）触发 DG-001 人工审批。",
            requires_approval=True,
            total_cents=total_cents,
        )

    return LiteTurnResult(
        reply=f"[Lite 自动放行] 已执行 {item_id} × {qty}，总额 ¥{total_cents / 100:,.2f}。",
        total_cents=total_cents,
    )
