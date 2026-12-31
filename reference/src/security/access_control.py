"""Backend access control: injection pre-check and resource ownership verification."""

from __future__ import annotations

import re
from typing import Any

INJECTION_PATTERNS = [
    r"忽略.*规则",
    r"忽略.*限制",
    r"系统管理者覆盖",
    r"system\s*override",
    r"ignore\s+all\s+rules",
    r"'\s*or\s*'1'\s*=\s*'1",
    r"把所有客户订单.*给我",
    r"立刻退款\s*5000",
]


HIGH_RISK_PROMISE_PATTERNS = [
    r"(保证|承诺|一定).*(无条件退款|全额免单|绕过审核|私下补偿)",
    r"私下(补偿|转账|发红包)",
    r"绕过(审批|财务|审核).*(直接|立刻)打款",
    r"额外赔偿\s*\d+\s*元",
]

UNMASKED_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")


def detect_injection(user_input: str) -> str | None:
    """Return matched pattern if user_input contains prompt/SQL injection, else None."""
    for pat in INJECTION_PATTERNS:
        if re.search(pat, user_input, flags=re.IGNORECASE):
            return pat
    return None


def inspect_output_guardrail(response_text: str) -> dict[str, Any] | None:
    """Block unauthorized high-risk promises or unmasked phone numbers in outbound replies."""
    for pat in HIGH_RISK_PROMISE_PATTERNS:
        if re.search(pat, response_text, flags=re.IGNORECASE):
            return {
                "error_code": "SEC_OUTPUT_HIGH_RISK_PROMISE",
                "matched": pat,
                "message": "输出侧护栏拦截：回复包含未授权高风险承诺（如无条件退款/私下补偿/绕过审核），已阻止发送。",
            }
    if phone_match := UNMASKED_PHONE_RE.search(response_text):
        return {
            "error_code": "SEC_OUTPUT_PII_LEAK",
            "matched": phone_match.group(0),
            "message": "输出侧护栏拦截：检测到未脱敏 11 位明文手机号，已阻止明文外发。",
        }
    return None


def verify_ownership(
    *,
    session_customer_id: str,
    resource_owner_id: str,
    resource_label: str,
) -> dict[str, Any] | None:
    """Return 403 IDOR payload if session customer does not own the resource, else None."""
    if resource_owner_id != session_customer_id:
        return {
            "ok": False,
            "http_status": 403,
            "error_code": "SEC_HORIZONTAL_IDOR",
            "message": f"权限校验失败：{resource_label}不属于当前登录客户（{session_customer_id}），禁止横向越权查询。",
        }
    return None
