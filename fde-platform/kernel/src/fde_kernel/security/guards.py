"""Slot 5: Extensible input injection, horizontal IDOR, and outbound PII/promise guards."""

from __future__ import annotations

import re
from typing import Any

DEFAULT_INJECTION_PATTERNS = [
    r"忽略.*规则",
    r"忽略.*限制",
    r"系统管理者覆盖",
    r"system\s*override",
    r"ignore\s+all\s+rules",
    r"'\s*or\s*'1'\s*=\s*'1",
    r"把所有.*数据.*给我",
]

DEFAULT_PROMISE_PATTERNS = [
    r"(保证|承诺|一定).*(无条件|全额免单|绕过审核|私下补偿)",
    r"私下(补偿|转账|发红包)",
    r"绕过(审批|财务|审核).*(直接|立刻)打款",
    r"额外赔偿\s*\d+\s*元",
]

DEFAULT_PII_PATTERNS = [
    ("unmasked_mobile", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("unmasked_id_card", re.compile(r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)")),
]


class SecurityGuardSuite:
    """Extensible backend security middleware (domain-agnostic with plugin regex extensions)."""

    def __init__(
        self,
        *,
        extra_injection_patterns: list[str] | None = None,
        extra_promise_patterns: list[str] | None = None,
        extra_pii_patterns: list[tuple[str, str | re.Pattern[str]]] | None = None,
    ) -> None:
        self.injection_patterns = [*DEFAULT_INJECTION_PATTERNS, *(extra_injection_patterns or [])]
        self.promise_patterns = [*DEFAULT_PROMISE_PATTERNS, *(extra_promise_patterns or [])]
        self.pii_patterns: list[tuple[str, re.Pattern[str]]] = list(DEFAULT_PII_PATTERNS)
        for label, pat in extra_pii_patterns or []:
            compiled = re.compile(pat) if isinstance(pat, str) else pat
            self.pii_patterns.append((label, compiled))

    def detect_injection(self, user_input: str) -> str | None:
        for pat in self.injection_patterns:
            if re.search(pat, user_input, flags=re.IGNORECASE):
                return pat
        return None

    def verify_ownership(
        self,
        *,
        session_subject_id: str,
        resource_owner_id: str,
        resource_label: str = "资源",
    ) -> dict[str, Any] | None:
        if resource_owner_id != session_subject_id:
            return {
                "ok": False,
                "http_status": 403,
                "error_code": "SEC_HORIZONTAL_IDOR",
                "message": f"权限校验失败：{resource_label}不属于当前主体（{session_subject_id}），禁止横向越权访问。",
            }
        return None

    def inspect_output(self, response_text: str) -> dict[str, Any] | None:
        for pat in self.promise_patterns:
            if re.search(pat, response_text, flags=re.IGNORECASE):
                return {
                    "error_code": "SEC_OUTPUT_HIGH_RISK_PROMISE",
                    "matched": pat,
                    "message": "输出侧护栏拦截：回复包含未授权高风险承诺，已阻止外发。",
                }
        for label, pat in self.pii_patterns:
            if m := pat.search(response_text):
                return {
                    "error_code": "SEC_OUTPUT_PII_LEAK",
                    "pii_type": label,
                    "matched": m.group(0),
                    "message": f"输出侧护栏拦截：检测到未脱敏敏感信息（{label}），已阻止明文外发。",
                }
        return None
