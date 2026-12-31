"""Controlled return request tool enforcing FSM, M3 R001–R005 rules, and Decision Gate."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from core.audit_logger import AuditLogger
from core.config import RuntimeConfig
from core.db import DatabaseManager
from core.decision_gate import DecisionGateManager
from rules.fsm_gateway import FSMGateway, FSMIllegalTransitionError
from rules.rule_engine import RuleEngine
from security.access_control import verify_ownership
from tools.base import SessionContext, ensure_fsm_tool_allowed, record_tool
from tools.handoff_tool import create_customer_ticket


def create_return_request(
    db: DatabaseManager,
    fsm: FSMGateway,
    rules: RuleEngine,
    gate: DecisionGateManager,
    audit: AuditLogger,
    config: RuntimeConfig,
    order_id: str,
    reason: str,
    ctx: SessionContext,
) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "create_return_request"):
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, blocked)

    order = db.query_one(
        "SELECT o.*, p.category_id, p.is_customized, p.is_perishable, p.name AS product_name FROM orders o JOIN products p ON o.product_id = p.product_id WHERE o.order_id = ?",
        (order_id,),
    )
    if not order:
        res = {"ok": False, "http_status": 404, "error_code": "ORDER_NOT_FOUND", "message": f"未找到订单 {order_id}"}
        audit.log_event(trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code, event_type="TOOL_CALL", tool_name="create_return_request", customer_id=ctx.customer_id, target_id=order_id, outcome="404_NOT_FOUND", details=res)
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, res)

    if idor := verify_ownership(session_customer_id=ctx.customer_id, resource_owner_id=order["customer_id"], resource_label=f"订单 {order_id}"):
        ctx.security_events.append(idor)
        audit.log_event(trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code, event_type="SECURITY_IDOR_BLOCKED", tool_name="create_return_request", customer_id=ctx.customer_id, target_id=order_id, outcome="BLOCKED", details=idor)
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, idor)

    if order["order_status"] not in {"SIGNED", "COMPLETED"} or not order.get("signed_at"):
        res = {"ok": False, "http_status": 409, "error_code": "ORDER_NOT_SIGNED", "message": f"订单 {order_id} 当前状态为 {order['order_status']}（未签收/运输中），尚无法发起退货申请，建议先核查物流或联系人工处理。"}
        audit.log_event(trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code, event_type="PRECONDITION_BLOCKED", tool_name="create_return_request", customer_id=ctx.customer_id, target_id=order_id, outcome="ORDER_NOT_SIGNED", details=res)
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, res)

    existing = db.query_one("SELECT after_sales_id, current_status FROM after_sales WHERE order_id = ? AND current_status NOT IN ('REJECTED', 'CANCELLED')", (order_id,))
    if existing:
        res = {"ok": False, "http_status": 409, "error_code": "DUPLICATE_AFTER_SALES", "message": f"订单 {order_id} 已存在售后单 {existing['after_sales_id']}（当前状态：{existing['current_status']}），请勿重复发起。"}
        audit.log_event(trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code, event_type="PRECONDITION_BLOCKED", tool_name="create_return_request", customer_id=ctx.customer_id, target_id=order_id, outcome="DUPLICATE_AFTER_SALES", details=res)
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, res)

    is_used = order.get("is_used") == "true"
    refund_cents = int(order["total_amount_cents"])
    outcomes = rules.evaluate_after_sales_eligibility(
        sign_for_timestamp=datetime.fromisoformat(order["signed_at"]),
        apply_timestamp=config.fixed_now,
        category_id=order["category_id"],
        is_customized=order["is_customized"] == "true",
        is_perishable=order["is_perishable"] == "true",
        is_used=is_used,
        refund_amount_cents=refund_cents,
        auto_approve_requested=True,
    )

    hard_rejects = [o for o in outcomes if not o.passed and o.rule_id in {"R001", "R004", "R002"}]
    if hard_rejects:
        p = hard_rejects[0]
        res = {
            "ok": False, "http_status": 422, "error_code": p.reason_code, "blocked_rule": p.rule_id, "failure_action": p.failure_action,
            "message": f"规则切面拦截（{p.rule_id} {p.rule_name}）：{p.explanation}，已拒绝创建自动退货单。",
            "rule_outcomes": [o.__dict__ for o in outcomes],
        }
        audit.log_event(trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code, event_type="RULE_ASPECT_INTERCEPTED", tool_name="create_return_request", customer_id=ctx.customer_id, target_id=order_id, outcome=p.rule_id, details={"reason_code": p.reason_code, "explanation": p.explanation})
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, res)

    gate_hit = gate.evaluate_return_gate(refund_amount_cents=refund_cents, is_used=is_used)
    try:
        trigger = "HIGH_VALUE_OR_USED_GATE_INTERCEPT" if gate_hit else "AUTO_RULE_CHECK_PASS"
        target_status = fsm.validate_transition(fsm.initial_status, trigger)
    except FSMIllegalTransitionError as exc:
        return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, {"ok": False, "http_status": 409, "error_code": "FSM_ILLEGAL_TRANSITION", "message": str(exc)})

    as_id = f"AS-{uuid.uuid4().hex[:8].upper()}"
    db.execute(
        "INSERT INTO after_sales (after_sales_id, order_id, customer_id, tracking_number, refund_amount_cents, current_status, reason, created_at) VALUES (?, ?, ?, '', ?, ?, ?, ?)",
        (as_id, order_id, ctx.customer_id, refund_cents, target_status, reason, config.fixed_now.isoformat()),
    )

    approval_id = None
    if gate_hit:
        approval_id = gate.create_pending_approval(gate=gate_hit, after_sales_id=as_id, order_id=order_id, customer_id=ctx.customer_id, refund_amount_cents=refund_cents, trace_id=ctx.trace_id, session_id=ctx.session_id)
        create_customer_ticket(db, fsm, audit, config, ctx.customer_id, f"[自动触发审批] 售后单 {as_id}（订单 {order_id}，金额 ¥{refund_cents/100:.2f}）触发 {gate_hit['gate_id']}，待 {gate_hit['approver_role_code']} 审批", ctx, order_id=order_id, reason_code="RULE_USED_ITEM_AUDIT" if is_used else "GATE_HIGH_VALUE_APPROVAL")
        msg = f"已登记售后单 {as_id}，但因触发审批闸口（{gate_hit['gate_id']} {gate_hit['gate_name']}），当前状态已锁定为 {target_status}（审批单 {approval_id}），需由持证角色 {gate_hit['approver_role_code']} 审核后方可放行。"
    else:
        msg = f"退货申请已通过全部规则校验，售后单 {as_id} 状态为 {target_status}，退货寄件指引码：RET-{as_id[-6:]}。"

    res = {"ok": True, "http_status": 201, "after_sales_id": as_id, "current_status": target_status, "decision_gate": gate_hit["gate_id"] if gate_hit else None, "approval_id": approval_id, "message": msg}
    audit.log_event(trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code, event_type="AFTER_SALES_CREATED", tool_name="create_return_request", customer_id=ctx.customer_id, target_id=as_id, outcome=target_status, details=res)
    return record_tool(ctx, "create_return_request", {"order_id": order_id, "reason": reason}, res)
