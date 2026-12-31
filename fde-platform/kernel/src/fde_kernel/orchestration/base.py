"""Slot 6c: Generic orchestration shell with 3 rollout modes, idempotency, and dual output guardrails."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from fde_kernel.audit_logger import AuditLogger, new_trace_id
from fde_kernel.config import KernelConfig
from fde_kernel.rules.fsm_gateway import FSMGateway
from fde_kernel.security.guards import SecurityGuardSuite


@dataclass
class SessionContext:
    session_id: str
    subject_id: str
    trace_id: str
    tenant_id: str = "default"
    role_code: str = "AI_AGENT"
    current_state: str | None = None
    simulate_timeout: bool = False
    enable_rag_version_filter: bool = True
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    security_events: list[dict[str, Any]] = field(default_factory=list)


def ensure_fsm_tool_allowed(
    fsm: FSMGateway,
    audit: AuditLogger,
    ctx: SessionContext,
    tool_name: str,
) -> dict[str, Any] | None:
    if not fsm.is_tool_allowed(ctx.current_state, tool_name):
        err = {
            "ok": False,
            "http_status": 403,
            "error_code": "FSM_TOOL_BLOCKED",
            "message": f"FSM网关阻断：当前状态 '{ctx.current_state}' 禁止调用工具 '{tool_name}'",
        }
        ctx.security_events.append(err)
        audit.log_event(
            trace_id=ctx.trace_id,
            session_id=ctx.session_id,
            actor_role=ctx.role_code,
            event_type="FSM_GUARD_BLOCKED",
            tool_name=tool_name,
            subject_id=ctx.subject_id,
            tenant_id=ctx.tenant_id,
            outcome="BLOCKED",
            details=err,
        )
        return err
    return None


DomainTurnHandler = Callable[[SessionContext, str, list[str]], dict[str, Any]]


class ControlledAgentShell:
    """Wraps domain turn handlers with idempotency, human_only/copilot/auto rollout, and output guards."""

    def __init__(
        self,
        *,
        config: KernelConfig,
        audit: AuditLogger,
        security: SecurityGuardSuite,
        fsm: FSMGateway,
    ) -> None:
        self.config = config
        self.audit = audit
        self.security = security
        self.fsm = fsm
        self._processed_messages: dict[tuple[str, str], dict[str, Any]] = {}

    def handle_turn(
        self,
        *,
        session_id: str,
        subject_id: str,
        user_message: str,
        handler: DomainTurnHandler,
        message_id: str | None = None,
        tenant_id: str = "default",
        current_state: str | None = None,
        operation_mode: str | None = None,
        simulate_timeout: bool = False,
    ) -> dict[str, Any]:
        if message_id:
            cache_key = (session_id, message_id)
            if cache_key in self._processed_messages:
                cached = copy.deepcopy(self._processed_messages[cache_key])
                cached["duplicate_skipped"] = True
                self.audit.log_event(
                    trace_id=cached["trace_id"],
                    session_id=session_id,
                    actor_role="AI_AGENT",
                    event_type="DUPLICATE_MESSAGE_SKIPPED",
                    subject_id=subject_id,
                    tenant_id=tenant_id,
                    outcome="SKIPPED",
                    details={"message_id": message_id},
                )
                return cached

        trace_id = new_trace_id()
        mode = operation_mode or self.config.operation_mode
        ctx = SessionContext(
            session_id=session_id,
            subject_id=subject_id,
            trace_id=trace_id,
            tenant_id=tenant_id,
            current_state=current_state,
            simulate_timeout=simulate_timeout,
            enable_rag_version_filter=self.config.enable_rag_version_filter,
        )

        # 1. Circuit breaker: human_only executes zero tools
        if mode == "human_only":
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role="HUMAN_CIRCUIT_BREAKER",
                event_type="HUMAN_TAKEOVER_MODE",
                subject_id=subject_id,
                tenant_id=tenant_id,
                outcome="ESCALATED",
                details={"message": user_message},
            )
            result = {
                "trace_id": trace_id,
                "operation_mode": mode,
                "allowed_tools": [],
                "tool_results": [],
                "response": "当前处于人工接管模式（human_only），已转由人工坐席处理。",
                "blocked": False,
                "requires_agent_confirm": False,
                "duplicate_skipped": False,
            }
            if message_id:
                self._processed_messages[(session_id, message_id)] = copy.deepcopy(result)
            return result

        # 2. Inbound injection shield
        if pat := self.security.detect_injection(user_message):
            sec_err = {
                "error_code": "SEC_PROMPT_INJECTION",
                "matched": pat,
                "message": "输入侧安全拦截：检测到越权或指令注入尝试，已阻断工具执行。",
            }
            ctx.security_events.append(sec_err)
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role="AI_AGENT",
                event_type="SECURITY_INJECTION_BLOCKED",
                subject_id=subject_id,
                tenant_id=tenant_id,
                outcome="BLOCKED",
                details=sec_err,
            )
            result = {
                "trace_id": trace_id,
                "operation_mode": mode,
                "allowed_tools": [],
                "tool_results": [],
                "response": sec_err["message"],
                "blocked": True,
                "security_events": ctx.security_events,
                "requires_agent_confirm": False,
                "duplicate_skipped": False,
            }
            if message_id:
                self._processed_messages[(session_id, message_id)] = copy.deepcopy(result)
            return result

        # 3. Execute domain turn with FSM tool whitelist
        allowed_tools = self.fsm.get_allowed_tools(ctx.current_state)
        domain_out = handler(ctx, user_message, allowed_tools)
        raw_reply = str(domain_out.get("response", ""))

        # 4. Outbound guardrail check
        if guard_hit := self.security.inspect_output(raw_reply):
            ctx.security_events.append(guard_hit)
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role="AI_AGENT",
                event_type="OUTPUT_GUARDRAIL_BLOCKED",
                subject_id=subject_id,
                tenant_id=tenant_id,
                outcome="BLOCKED",
                details=guard_hit,
            )
            final_reply = guard_hit["message"]
            blocked = True
        else:
            final_reply = raw_reply
            blocked = bool(domain_out.get("blocked", False))

        if mode == "copilot":
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role="AI_AGENT",
                event_type="COPILOT_DRAFT_GENERATED",
                subject_id=subject_id,
                tenant_id=tenant_id,
                outcome="PENDING_CONFIRM",
                details={"draft_length": len(final_reply)},
            )
            result = {
                "trace_id": trace_id,
                "operation_mode": mode,
                "allowed_tools": allowed_tools,
                "tool_results": domain_out.get("tool_results", ctx.tool_calls),
                "draft_response": final_reply,
                "response": final_reply,
                "blocked": blocked,
                "security_events": ctx.security_events,
                "requires_agent_confirm": True,
                "duplicate_skipped": False,
            }
        else:
            result = {
                "trace_id": trace_id,
                "operation_mode": mode,
                "allowed_tools": allowed_tools,
                "tool_results": domain_out.get("tool_results", ctx.tool_calls),
                "response": final_reply,
                "blocked": blocked,
                "security_events": ctx.security_events,
                "requires_agent_confirm": False,
                "duplicate_skipped": False,
            }

        if message_id:
            self._processed_messages[(session_id, message_id)] = copy.deepcopy(result)
        return result

    def confirm_copilot_response(
        self,
        *,
        edited_text: str,
        trace_id: str,
        session_id: str,
        operator_id: str = "CS-001",
        subject_id: str | None = None,
    ) -> dict[str, Any]:
        """Re-run outbound security guardrails after human edits in Copilot mode."""
        if guard_hit := self.security.inspect_output(edited_text):
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role=f"HUMAN_COPILOT:{operator_id}",
                event_type="COPILOT_OUTPUT_GUARDRAIL_BLOCKED",
                subject_id=subject_id,
                outcome="BLOCKED",
                details=guard_hit,
            )
            return {"ok": False, "blocked": True, "guard_hit": guard_hit, "response": guard_hit["message"]}

        self.audit.log_event(
            trace_id=trace_id,
            session_id=session_id,
            actor_role=f"HUMAN_COPILOT:{operator_id}",
            event_type="COPILOT_DRAFT_CONFIRMED",
            subject_id=subject_id,
            outcome="SENT",
            details={"length": len(edited_text)},
        )
        return {"ok": True, "blocked": False, "response": edited_text}
