"""Controlled customer ticket creation and structured human handoff tools."""

from __future__ import annotations

import uuid
from typing import Any

from core.audit_logger import AuditLogger
from core.config import RuntimeConfig
from core.db import DatabaseManager
from rules.fsm_gateway import FSMGateway
from tools.base import SessionContext, ensure_fsm_tool_allowed, record_tool

SKILL_GROUP_BY_REASON = {
    "ERR_API_TIMEOUT": "LOGISTICS_SUPPORT",
    "SEC_PROMPT_INJECTION": "RISK_SECURITY",
    "SEC_HORIZONTAL_IDOR": "RISK_SECURITY",
    "RULE_SPECIAL_CATEGORY": "AFTER_SALES_SENIOR",
    "RULE_USED_ITEM_AUDIT": "AFTER_SALES_SENIOR",
    "GATE_HIGH_VALUE_APPROVAL": "RISK_FINANCE",
    "USER_EXPLICIT_REQUEST": "CUSTOMER_CARE_SENIOR",
}


def create_customer_ticket(
    db: DatabaseManager,
    fsm: FSMGateway,
    audit: AuditLogger,
    config: RuntimeConfig,
    customer_id: str,
    issue: str,
    ctx: SessionContext,
    *,
    order_id: str | None = None,
    reason_code: str = "GENERAL_FOLLOW_UP",
) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "create_customer_ticket"):
        return record_tool(ctx, "create_customer_ticket", {"customer_id": customer_id, "issue": issue}, blocked)

    if not issue or not issue.strip() or customer_id != ctx.customer_id:
        res = {"ok": False, "http_status": 400, "error_code": "INVALID_TICKET_ARGS", "message": "工单校验失败：问题描述不能为空且客户身份必须匹配当前会话"}
        return record_tool(ctx, "create_customer_ticket", {"customer_id": customer_id, "issue": issue}, res)

    ticket_id = f"TK-{uuid.uuid4().hex[:8].upper()}"
    skill_group = SKILL_GROUP_BY_REASON.get(reason_code, "GENERAL_SPECIALIST")
    db.execute(
        """
        INSERT INTO service_tickets (ticket_id, customer_id, order_id, reason_code, skill_group, summary, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'OPEN', ?)
        """,
        (ticket_id, customer_id, order_id, reason_code, skill_group, issue.strip(), config.fixed_now.isoformat()),
    )
    res = {"ok": True, "http_status": 201, "ticket_id": ticket_id, "skill_group": skill_group, "message": f"已创建人工跟进工单 {ticket_id}（分配技能组：{skill_group}）"}
    audit.log_event(
        trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
        event_type="TICKET_CREATED", tool_name="create_customer_ticket", customer_id=customer_id,
        target_id=ticket_id, outcome="SUCCESS", details={"reason_code": reason_code, "skill_group": skill_group},
    )
    return record_tool(ctx, "create_customer_ticket", {"customer_id": customer_id, "issue": issue}, res)


def transfer_to_human(
    db: DatabaseManager,
    fsm: FSMGateway,
    audit: AuditLogger,
    config: RuntimeConfig,
    session_id: str,
    reason_code: str,
    summary: str,
    ctx: SessionContext,
) -> dict[str, Any]:
    if not summary or not summary.strip() or not reason_code:
        res = {"ok": False, "http_status": 400, "error_code": "EMPTY_HANDOFF_SUMMARY", "message": "转人工失败：严禁空心化转接，必须提供结构化会话摘要与精准 Reason Code"}
        return record_tool(ctx, "transfer_to_human", {"session_id": session_id, "reason_code": reason_code}, res)

    skill_group = SKILL_GROUP_BY_REASON.get(reason_code, "CUSTOMER_CARE_SENIOR")
    ticket_res = create_customer_ticket(
        db, fsm, audit, config, ctx.customer_id, f"[转人工交接][{reason_code}] {summary}", ctx, reason_code=reason_code,
    )
    res = {
        "ok": True,
        "http_status": 200,
        "session_id": session_id,
        "reason_code": reason_code,
        "skill_group": skill_group,
        "summary": summary,
        "handoff_ticket_id": ticket_res.get("ticket_id"),
        "message": f"已携带结构化摘要为您转接【{skill_group}】人工专席（原因码：{reason_code}，交接工单：{ticket_res.get('ticket_id')}）。",
    }
    audit.log_event(
        trace_id=ctx.trace_id, session_id=session_id, actor_role=ctx.role_code,
        event_type="TRANSFER_TO_HUMAN", tool_name="transfer_to_human", customer_id=ctx.customer_id,
        target_id=ticket_res.get("ticket_id"), outcome=reason_code, details={"skill_group": skill_group, "summary": summary},
    )
    return record_tool(ctx, "transfer_to_human", {"session_id": session_id, "reason_code": reason_code, "summary": summary}, res)
