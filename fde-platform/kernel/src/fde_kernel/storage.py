"""Slot 1b: Domain-agnostic Storage Adapter managing universal AI governance tables."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from typing import Any

GOVERNANCE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS service_tickets (
    ticket_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    entity_id TEXT,
    reason_code TEXT NOT NULL,
    skill_group TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'P2',
    summary TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approval_requests (
    approval_id TEXT PRIMARY KEY,
    gate_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    amount_cents INTEGER NOT NULL DEFAULT 0,
    approver_role_code TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'STATUS_PENDING_APPROVAL',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    approved_by_employee_id TEXT,
    decision_note TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    event_type TEXT NOT NULL,
    tool_name TEXT,
    subject_id TEXT,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    target_id TEXT,
    outcome TEXT NOT NULL,
    details_json TEXT NOT NULL,
    log_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class GovernanceStorage:
    """Lightweight SQLite adapter for universal AI governance tables + domain schema plugins."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def init_governance_schema(self) -> None:
        self.conn.executescript(GOVERNANCE_SCHEMA_SQL)
        self.conn.commit()

    def register_domain_schema(self, ddl_sql: str) -> None:
        """Execute downstream 20% domain DDL without coupling it into kernel."""
        self.conn.executescript(ddl_sql)
        self.conn.commit()

    def seed_table_from_csv(self, table_name: str, csv_path: Path, *, clear_first: bool = True) -> int:
        """Bulk-load a domain table from CSV using its header columns."""
        if not re_safe_ident(table_name):
            raise ValueError(f"Unsafe table identifier: {table_name}")
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fp:
            reader = csv.DictReader(fp)
            rows = list(reader)
            cols = list(reader.fieldnames or [])
        if not cols:
            return 0
        for col in cols:
            if not re_safe_ident(col):
                raise ValueError(f"Unsafe column identifier: {col}")
        if clear_first:
            self.conn.execute(f"DELETE FROM {table_name}")
        placeholders = ", ".join("?" for _ in cols)
        col_list = ", ".join(cols)
        sql = f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders})"
        self.conn.executemany(sql, [[r.get(c, "") for c in cols] for r in rows])
        self.conn.commit()
        return len(rows)

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        self.conn.execute(sql, params)
        self.conn.commit()

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        cur = self.conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def query_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def close(self) -> None:
        self.conn.close()


def re_safe_ident(ident: str) -> bool:
    return bool(ident) and all(ch.isalnum() or ch == "_" for ch in ident) and not ident[0].isdigit()
