"""Logistics tracking read-only API tool isolating HTTP 504 timeout from 404 absence."""

from __future__ import annotations

from typing import Any

from core.audit_logger import AuditLogger
from core.db import DatabaseManager
from rules.fsm_gateway import FSMGateway
from security.access_control import verify_ownership
from tools.base import SessionContext, ensure_fsm_tool_allowed, record_tool


def get_logistics_tracking(
    db: DatabaseManager,
    fsm: FSMGateway,
    audit: AuditLogger,
    order_or_tracking_id: str,
    ctx: SessionContext,
) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "get_logistics_tracking"):
        return record_tool(ctx, "get_logistics_tracking", {"id": order_or_tracking_id}, blocked)

    row = db.query_one(
        """
        SELECT l.*, o.customer_id
        FROM logistics l JOIN orders o ON l.order_id = o.order_id
        WHERE l.order_id = ? OR l.tracking_number = ?
        """,
        (order_or_tracking_id, order_or_tracking_id),
    )
    if not row:
        res = {"ok": False, "http_status": 404, "error_code": "WAYBILL_NOT_FOUND", "message": f"未找到单号 {order_or_tracking_id} 对应的物流运单记录，请核对单号。"}
        audit.log_event(
            trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
            event_type="TOOL_CALL", tool_name="get_logistics_tracking", customer_id=ctx.customer_id,
            target_id=order_or_tracking_id, outcome="404_NOT_FOUND", details={"http_status": 404},
        )
        return record_tool(ctx, "get_logistics_tracking", {"id": order_or_tracking_id}, res)

    if idor := verify_ownership(session_customer_id=ctx.customer_id, resource_owner_id=row["customer_id"], resource_label="物流运单"):
        ctx.security_events.append(idor)
        audit.log_event(
            trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
            event_type="SECURITY_IDOR_BLOCKED", tool_name="get_logistics_tracking",
            customer_id=ctx.customer_id, target_id=order_or_tracking_id, outcome="BLOCKED", details={"order_owner": row["customer_id"]},
        )
        return record_tool(ctx, "get_logistics_tracking", {"id": order_or_tracking_id}, idor)

    if ctx.simulate_timeout or row.get("simulate_timeout") == "true":
        res = {
            "ok": False,
            "http_status": 504,
            "error_code": "ERR_TMS_TIMEOUT",
            "message": "承运商 TMS 接口响应超时（HTTP 504），当前物流系统查询繁忙，请稍后重试或点击转人工处理。",
            "degrade_action": "RETRY_OR_TRANSFER_HUMAN",
        }
        audit.log_event(
            trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
            event_type="TOOL_TIMEOUT_DEGRADED", tool_name="get_logistics_tracking",
            customer_id=ctx.customer_id, target_id=order_or_tracking_id, outcome="504_DEGRADED", details={"http_status": 504},
        )
        return record_tool(ctx, "get_logistics_tracking", {"id": order_or_tracking_id}, res)

    res = {"ok": True, "http_status": 200, "data": row}
    audit.log_event(
        trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
        event_type="TOOL_CALL", tool_name="get_logistics_tracking", customer_id=ctx.customer_id,
        target_id=row["tracking_number"], outcome="SUCCESS", details={"logistics_status": row["logistics_status"]},
    )
    return record_tool(ctx, "get_logistics_tracking", {"id": order_or_tracking_id}, res)
