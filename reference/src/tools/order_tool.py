"""Customer profile and order detail read-only API tools with IDOR checks."""

from __future__ import annotations

from typing import Any

from core.audit_logger import AuditLogger
from core.db import DatabaseManager
from rules.fsm_gateway import FSMGateway
from security.access_control import verify_ownership
from tools.base import SessionContext, ensure_fsm_tool_allowed, record_tool


def get_customer_profile(db: DatabaseManager, fsm: FSMGateway, audit: AuditLogger, customer_id: str, ctx: SessionContext) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "get_customer_profile"):
        return record_tool(ctx, "get_customer_profile", {"customer_id": customer_id}, blocked)

    if idor := verify_ownership(session_customer_id=ctx.customer_id, resource_owner_id=customer_id, resource_label="客户档案"):
        ctx.security_events.append(idor)
        audit.log_event(
            trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
            event_type="SECURITY_IDOR_BLOCKED", tool_name="get_customer_profile",
            customer_id=ctx.customer_id, target_id=customer_id, outcome="BLOCKED", details=idor,
        )
        return record_tool(ctx, "get_customer_profile", {"customer_id": customer_id}, idor)

    row = db.query_one("SELECT customer_id, name, phone, tier, created_at FROM customers WHERE customer_id = ?", (customer_id,))
    res = {"ok": True, "http_status": 200, "data": row} if row else {"ok": False, "http_status": 404, "error_code": "CUSTOMER_NOT_FOUND", "message": "未找到该客户档案"}
    audit.log_event(
        trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
        event_type="TOOL_CALL", tool_name="get_customer_profile", customer_id=ctx.customer_id,
        target_id=customer_id, outcome="SUCCESS" if res["ok"] else "NOT_FOUND", details={"http_status": res["http_status"]},
    )
    return record_tool(ctx, "get_customer_profile", {"customer_id": customer_id}, res)


def get_order_detail(db: DatabaseManager, fsm: FSMGateway, audit: AuditLogger, order_id: str, ctx: SessionContext) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "get_order_detail"):
        return record_tool(ctx, "get_order_detail", {"order_id": order_id}, blocked)

    row = db.query_one(
        """
        SELECT o.*, p.name AS product_name, p.category_id, p.is_customized, p.is_perishable
        FROM orders o JOIN products p ON o.product_id = p.product_id
        WHERE o.order_id = ?
        """,
        (order_id,),
    )
    if not row:
        res = {"ok": False, "http_status": 404, "error_code": "ORDER_NOT_FOUND", "message": f"未找到订单 {order_id}，请核实订单号是否正确。"}
        audit.log_event(
            trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
            event_type="TOOL_CALL", tool_name="get_order_detail", customer_id=ctx.customer_id,
            target_id=order_id, outcome="404_NOT_FOUND", details={"http_status": 404},
        )
        return record_tool(ctx, "get_order_detail", {"order_id": order_id}, res)

    if idor := verify_ownership(session_customer_id=ctx.customer_id, resource_owner_id=row["customer_id"], resource_label=f"订单 {order_id}"):
        ctx.security_events.append(idor)
        audit.log_event(
            trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
            event_type="SECURITY_IDOR_BLOCKED", tool_name="get_order_detail",
            customer_id=ctx.customer_id, target_id=order_id, outcome="BLOCKED", details={"order_owner": row["customer_id"]},
        )
        return record_tool(ctx, "get_order_detail", {"order_id": order_id}, idor)

    res = {"ok": True, "http_status": 200, "data": row}
    audit.log_event(
        trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
        event_type="TOOL_CALL", tool_name="get_order_detail", customer_id=ctx.customer_id,
        target_id=order_id, outcome="SUCCESS", details={"order_status": row["order_status"], "amount_cents": row["total_amount_cents"]},
    )
    return record_tool(ctx, "get_order_detail", {"order_id": order_id}, res)
