"""Slot 6a: Tamper-evident Audit Logger generating Trace IDs and SHA-256 log hashes."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fde_kernel.storage import GovernanceStorage


def new_trace_id() -> str:
    return f"tr-{uuid.uuid4().hex[:12]}"


def _compute_log_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


class AuditLogger:
    """Writes structured, SHA-256 hashed audit events into GovernanceStorage."""

    def __init__(self, storage: GovernanceStorage) -> None:
        self.storage = storage

    def log_event(
        self,
        *,
        trace_id: str,
        session_id: str,
        actor_role: str,
        event_type: str,
        outcome: str,
        tool_name: str | None = None,
        subject_id: str | None = None,
        tenant_id: str = "default",
        target_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        clean_details = details or {}
        payload = {
            "trace_id": trace_id,
            "session_id": session_id,
            "actor_role": actor_role,
            "event_type": event_type,
            "tool_name": tool_name,
            "subject_id": subject_id,
            "tenant_id": tenant_id,
            "target_id": target_id,
            "outcome": outcome,
            "details": clean_details,
            "created_at": ts,
        }
        log_hash = _compute_log_hash(payload)
        self.storage.execute(
            """
            INSERT INTO audit_logs (
                trace_id, session_id, actor_role, event_type, tool_name,
                subject_id, tenant_id, target_id, outcome, details_json, log_hash, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trace_id,
                session_id,
                actor_role,
                event_type,
                tool_name,
                subject_id,
                tenant_id,
                target_id,
                outcome,
                json.dumps(clean_details, ensure_ascii=False),
                log_hash,
                ts,
            ),
        )
        return log_hash

    def get_logs_by_trace(self, trace_id: str) -> list[dict[str, Any]]:
        return self.storage.query_all(
            "SELECT * FROM audit_logs WHERE trace_id = ? ORDER BY id ASC",
            (trace_id,),
        )

    def verify_trace_integrity(self, trace_id: str) -> bool:
        """Recompute SHA-256 hash of every audit record for trace_id and verify zero tampering."""
        rows = self.get_logs_by_trace(trace_id)
        if not rows:
            return False
        for row in rows:
            payload = {
                "trace_id": row["trace_id"],
                "session_id": row["session_id"],
                "actor_role": row["actor_role"],
                "event_type": row["event_type"],
                "tool_name": row["tool_name"],
                "subject_id": row["subject_id"],
                "tenant_id": row["tenant_id"],
                "target_id": row["target_id"],
                "outcome": row["outcome"],
                "details": json.loads(row["details_json"]),
                "created_at": row["created_at"],
            }
            if _compute_log_hash(payload) != row["log_hash"]:
                return False
        return True
