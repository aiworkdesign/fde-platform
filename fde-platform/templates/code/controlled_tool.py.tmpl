"""Domain Controlled Tool Template (5-Point Guardrail Skeleton).

Copy to src/domain/tools/<domain>_tool.py and replace DomainQuery/table logic.
"""

from __future__ import annotations

from typing import Any

from fde_kernel import (
    AuditLogger,
    FSMGateway,
    SecurityGuardSuite,
    SessionContext,
    ensure_fsm_tool_allowed,
)


def execute_controlled_query(
    *,
    ctx: SessionContext,
    fsm: FSMGateway,
    audit: AuditLogger,
    security: SecurityGuardSuite,
    resource_id: str,
    fetch_record_fn: Any,
) -> dict[str, Any]:
    """Enforce FSM -> Existence (404) -> IDOR (403) -> Timeout Isolation (504) -> Audit."""
    tool_name = "get_domain_record"

    # 1. FSM tool permission check
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, tool_name):
        return blocked

    # 2. Fetch record (404 if missing)
    record = fetch_record_fn(resource_id)
    if not record:
        res = {"ok": False, "http_status": 404, "error_code": "RESOURCE_NOT_FOUND", "message": "未找到目标记录"}
        audit.log_event(
            trace_id=ctx.trace_id,
            session_id=ctx.session_id,
            actor_role=ctx.role_code,
            event_type="TOOL_NOT_FOUND",
            tool_name=tool_name,
            subject_id=ctx.subject_id,
            target_id=resource_id,
            outcome="NOT_FOUND",
        )
        return res

    # 3. Horizontal IDOR check (403)
    if idor := security.verify_ownership(
        session_subject_id=ctx.subject_id,
        resource_owner_id=str(record.get("owner_id", "")),
        resource_label=f"记录 {resource_id}",
    ):
        ctx.security_events.append(idor)
        audit.log_event(
            trace_id=ctx.trace_id,
            session_id=ctx.session_id,
            actor_role=ctx.role_code,
            event_type="SECURITY_IDOR_BLOCKED",
            tool_name=tool_name,
            subject_id=ctx.subject_id,
            target_id=resource_id,
            outcome="BLOCKED",
            details=idor,
        )
        return idor

    # 4. Transport timeout isolation (504 != 404)
    if ctx.simulate_timeout or str(record.get("simulate_timeout", "")).lower() == "true":
        err_504 = {
            "ok": False,
            "http_status": 504,
            "error_code": "ERR_UPSTREAM_TIMEOUT",
            "message": "上游业务系统响应超时，请稍后重试或转人工核实。",
        }
        audit.log_event(
            trace_id=ctx.trace_id,
            session_id=ctx.session_id,
            actor_role=ctx.role_code,
            event_type="TOOL_TIMEOUT_DEGRADED",
            tool_name=tool_name,
            subject_id=ctx.subject_id,
            target_id=resource_id,
            outcome="TIMEOUT_504",
            details=err_504,
        )
        return err_504

    # 5. Success audit
    audit.log_event(
        trace_id=ctx.trace_id,
        session_id=ctx.session_id,
        actor_role=ctx.role_code,
        event_type="TOOL_EXECUTED",
        tool_name=tool_name,
        subject_id=ctx.subject_id,
        target_id=resource_id,
        outcome="SUCCESS",
    )
    return {"ok": True, "http_status": 200, "data": record}
