"""Domain Storage Adapter Template extending fde_kernel.GovernanceStorage."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fde_kernel import GovernanceStorage

DOMAIN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS domain_records (
    record_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL DEFAULT 'default',
    amount_cents INTEGER NOT NULL DEFAULT 0,
    current_status TEXT NOT NULL DEFAULT 'DRAFT',
    created_at TEXT NOT NULL
);
"""


class DomainStorageAdapter:
    """Connects 20% domain business tables onto the 80% GovernanceStorage kernel."""

    def __init__(self, storage: GovernanceStorage) -> None:
        self.storage = storage

    def init_all(self, csv_seed_map: dict[str, Path] | None = None) -> None:
        self.storage.init_governance_schema()
        self.storage.register_domain_schema(DOMAIN_SCHEMA_SQL)
        for table_name, csv_path in (csv_seed_map or {}).items():
            if csv_path.is_file():
                self.storage.seed_table_from_csv(table_name, csv_path)

    def get_record(self, record_id: str) -> dict[str, Any] | None:
        return self.storage.query_one(
            "SELECT * FROM domain_records WHERE record_id = ?",
            (record_id,),
        )
