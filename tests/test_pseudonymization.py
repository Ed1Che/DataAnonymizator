from __future__ import annotations

import json
from pathlib import Path

import pytest

from dataanonymizator.pseudonymization import Pseudonymizer, hash_identifier


class TestHashIdentifier:
    def test_deterministic_and_hex(self) -> None:
        digest = hash_identifier("23456789", "salt-a")
        assert digest == hash_identifier("23456789", "salt-a")
        assert len(digest) == 64
        int(digest, 16)  # valid hex

    def test_salt_changes_digest(self) -> None:
        assert hash_identifier("23456789", "salt-a") != hash_identifier("23456789", "salt-b")

    def test_original_value_not_recoverable_from_output(self) -> None:
        assert "23456789" not in hash_identifier("23456789", "salt-a")

    def test_whitespace_normalized(self) -> None:
        assert hash_identifier(" 23456789 ", "s") == hash_identifier("23456789", "s")

    def test_empty_value_yields_empty(self) -> None:
        assert hash_identifier("", "salt") == ""
        assert hash_identifier(None, "salt") == ""

    def test_empty_salt_refused(self) -> None:
        with pytest.raises(ValueError, match="empty salt"):
            hash_identifier("23456789", "")


class TestPseudonymizer:
    def test_sequential_stable_pseudonyms(self, tmp_path: Path) -> None:
        p = Pseudonymizer(tmp_path / "store.json")
        first = p.pseudonym_for("P-0001")
        second = p.pseudonym_for("P-0002")
        assert first == "Participant_00001"
        assert second == "Participant_00002"
        assert p.pseudonym_for("P-0001") == first  # idempotent

    def test_round_trip_through_store(self, tmp_path: Path) -> None:
        store = tmp_path / "store.json"
        p1 = Pseudonymizer(store)
        original = p1.pseudonym_for("P-0042")
        p1.save()
        p2 = Pseudonymizer(store)
        assert p2.pseudonym_for("P-0042") == original
        assert len(p2) == 1

    def test_store_is_owner_only(self, tmp_path: Path) -> None:
        store = tmp_path / "store.json"
        p = Pseudonymizer(store)
        p.pseudonym_for("P-0001")
        p.save()
        assert store.stat().st_mode & 0o777 == 0o600
        assert json.loads(store.read_text())["P-0001"] == "Participant_00001"

    def test_empty_id_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):
            Pseudonymizer(tmp_path / "s.json").pseudonym_for("")

    def test_save_without_store_path_rejected(self) -> None:
        with pytest.raises(ValueError):
            Pseudonymizer().save()
