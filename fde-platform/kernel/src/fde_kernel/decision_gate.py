"""Slot 6b: Generic Decision Gate enforcing certified human approval authority."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fde_kernel.audit_logger import AuditLogger
from fde_kernel.config import load_spec_data
from fde_kernel.storage import GovernanceStorage


class DecisionGateError(Exception):
    """Raised when an uncertified actor attempts to bypass or approve a Decision Gate."""


class DecisionGateManager:
    """Manages human approval gates (DG-*) driven by actor/gate specs."""

    def __init__(
        self,
        actors: list[dict[str, Any]],
        gates: list[dict[str, Any]],
        storage: GovernanceStorage,
        audit: AuditLogger,
    ) -> None:
        self.actors: dict[str, dict[str, Any]] = {a["role_code"]: a for a in actors}
        self.gates: dict[str, dict[str, Any]] = {g["gate_id"]: g for g in gates}
        self.storage = storage
        self.audit = audit

    @classmethod
    def from_spec_file(
        cls,
        spec_path: Path,
        storage: GovernanceStorage,
        audit: AuditLogger,
    ) -> DecisionGateManager:
        data = load_spec_data(spec_path)
        return cls(
            actors=list(data.get("actors", [])),
            gates=list(data.get("decision_gates", [])),
            storage=storage,
            audit=audit,
        )

    def evaluate_threshold_gate(
        self,
        *,
        gate_id: str,
        amount_cents: int,
        threshold_cents: int,
        default_approver_role: str = "APPROVER",
    ) -> dict[str, Any] | None:
        """Return gate metadata if amount_cents >= threshold_cents, else None."""
        if amount_cents < threshold_cents:
            return None
        return self.gates.get(
            gate_id,
            {
                "gate_id": gate_id,
                "gate_name": "High-Value Threshold Approval Gate",
                "approver_role_code": default_approver_role,
                "blocked_status": "STATUS_PENDING_APPROVAL",
            },
        )

    def create_pending_approval(
        self,
        *,
        gate: dict[str, Any],
        entity_id: str,
        subject_id: str,
        amount_cents: int,
        trace_id: str,
        session_id: str,
        tool_name: str,
        tenant_id: str = "default",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        approval_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        now = datetime.now(timezone.utc).isoformat()
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        self.storage.execute(
            """
            INSERT INTO approval_requests (
                approval_id, gate_id, entity_id, subject_id, tenant_id,
                amount_cents, approver_role_code, status, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'STATUS_PENDING_APPROVAL', ?, ?)
            """,
            (
                approval_id,
                gate["gate_id"],
                entity_id,
                subject_id,
                tenant_id,
                amount_cents,
                gate["approver_role_code"],
                meta_json,
                now,
            ),
        )
        self.audit.log_event(
            trace_id=trace_id,
            session_id=session_id,
            actor_role="AI_AGENT",
            event_type="DECISION_GATE_TRIGGERED",
            tool_name=tool_name,
            subject_id=subject_id,
            tenant_id=tenant_id,
            target_id=entity_id,
            outcome="STATUS_PENDING_APPROVAL",
            details={
                "approval_id": approval_id,
                "gate_id": gate["gate_id"],
                "approver_role_code": gate["approver_role_code"],
                "amount_cents": amount_cents,
            },
        )
        return approval_id

    def decide_approval(
        self,
        *,
        approval_id: str,
        approver_role_code: str,
        employee_id: str,
        approved: bool,
        note: str,
        trace_id: str,
        on_decision: Callable[[dict[str, Any], str], None] | None = None,
    ) -> dict[str, Any]:
        """Certified human approval or rejection with strict role & employee ID enforcement."""
        actor = self.actors.get(approver_role_code)
        if not actor or actor.get("actor_type") != "certified_human" or not employee_id.strip():
            raise DecisionGateError("无持证人工角色或工号缺失，禁止执行 Decision Gate 终审！")

        req = self.storage.query_one(
            "SELECT * FROM approval_requests WHERE approval_id = ?",
            (approval_id,),
        )
        if not req:
            raise DecisionGateError(f"未找到审批单 {approval_id}")

        if req["approver_role_code"] != approver_role_code:
            raise DecisionGateError(
                f"越权审批拦截：该闸口要求 {req['approver_role_code']}，当前角色为 {approver_role_code}"
            )

        new_status = "APPROVED" if approved else "REJECTED"
        now = datetime.now(timezone.utc).isoformat()
        self.storage.execute(
            """
            UPDATE approval_requests
            SET status = ?, approved_by_employee_id = ?, decision_note = ?, decided_at = ?
            WHERE approval_id = ?
            """,
            (new_status, employee_id, note, now, approval_id),
        )
        if on_decision is not None:
            on_decision(req, new_status)

        self.audit.log_event(
            trace_id=trace_id,
            session_id="HUMAN_APPROVAL_CONSOLE",
            actor_role=f"{approver_role_code}:{employee_id}",
            event_type="DECISION_GATE_DECIDED",
            subject_id=req["subject_id"],
            tenant_id=req["tenant_id"],
            target_id=req["entity_id"],
            outcome=new_status,
            details={"approval_id": approval_id, "note": note},
        )
        return {
            "approval_id": approval_id,
            "entity_id": req["entity_id"],
            "status": new_status,
        }
