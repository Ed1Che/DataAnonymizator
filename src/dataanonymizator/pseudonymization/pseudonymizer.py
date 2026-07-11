"""Deterministic participant pseudonyms with a separated linkage store.

``Mary Wanjiku`` (participant ``P-0042``) becomes ``Participant_00042``.
The mapping original-id -> pseudonym is the *linkage store*: it is written
under ``data/raw`` (never exported, never committed) so that authorized
staff can re-link under governance, which is exactly what distinguishes
pseudonymization from anonymization under Kenya's DPA and the GDPR.
"""

from __future__ import annotations

import json
from pathlib import Path


class Pseudonymizer:
    """Assigns stable ``Participant_NNNNN`` pseudonyms keyed by original ID."""

    def __init__(self, store_path: Path | None = None) -> None:
        self._store_path = store_path
        self._mapping: dict[str, str] = {}
        if store_path is not None and store_path.exists():
            self._mapping = json.loads(store_path.read_text(encoding="utf-8"))

    def pseudonym_for(self, original_id: str) -> str:
        """Return the pseudonym for ``original_id``, allocating one if new."""
        if not original_id:
            raise ValueError("original_id must be non-empty")
        existing = self._mapping.get(original_id)
        if existing is not None:
            return existing
        pseudonym = f"Participant_{len(self._mapping) + 1:05d}"
        self._mapping[original_id] = pseudonym
        return pseudonym

    def save(self) -> None:
        """Persist the linkage store (0600: owner read/write only)."""
        if self._store_path is None:
            raise ValueError("Pseudonymizer was created without a store path")
        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        self._store_path.write_text(
            json.dumps(self._mapping, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self._store_path.chmod(0o600)

    def __len__(self) -> int:
        return len(self._mapping)
