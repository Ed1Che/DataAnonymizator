"""Append-only audit trail.

Every pipeline run writes one JSONL line per event to ``logs/audit.log``:
run id, stage, event name, and *aggregate* details (counts, config hash).
Values from the dataset are never written — the audit log must not become a
secondary PII store.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dataanonymizator.utils.paths import LOGS_DIR

_FORBIDDEN_DETAIL_KEYS = {"value", "name", "phone", "national_id", "narrative", "row"}


class AuditLogger:
    """Writes structured, PII-free audit events for one pipeline run."""

    def __init__(self, log_path: Path | None = None, run_id: str | None = None) -> None:
        self.log_path = log_path or (LOGS_DIR / "audit.log")
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, stage: str, event: str, **details: Any) -> None:
        """Append one audit event. Rejects detail keys that suggest raw values."""
        leaked = _FORBIDDEN_DETAIL_KEYS.intersection(details)
        if leaked:
            raise ValueError(
                f"Audit details must be aggregates, not data values; got keys {sorted(leaked)}"
            )
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": self.run_id,
            "stage": stage,
            "event": event,
            "details": details,
        }
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
