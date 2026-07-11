from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from seed import generate_participants, seed_database  # database/seed.py


class TestGenerateParticipants:
    def test_reproducible_with_same_seed(self) -> None:
        a = generate_participants(20, rng_seed=1)
        b = generate_participants(20, rng_seed=1)
        assert [p.full_name for p in a] == [p.full_name for p in b]
        assert [p.narrative for p in a] == [p.narrative for p in b]

    def test_identifiers_unique_and_well_formed(self) -> None:
        people = generate_participants(200, rng_seed=2)
        ids = [p.national_id for p in people]
        phones = [p.phone_number for p in people]
        assert len(set(ids)) == len(ids)
        assert len(set(phones)) == len(phones)
        assert all(re.fullmatch(r"\d{8}", i) for i in ids)
        assert all(re.fullmatch(r"0[17]\d{8}", ph) for ph in phones)

    def test_fields_plausible(self) -> None:
        people = generate_participants(100, rng_seed=3)
        assert all(18 <= p.age <= 78 for p in people)
        assert all(p.monthly_income > 0 for p in people)
        assert all(1 <= p.household_size <= 9 for p in people)
        assert all(p.narrative.strip() for p in people)
        assert all(p.county and p.sub_county and p.ward for p in people)

    def test_narratives_mix_swahili_and_entities(self) -> None:
        people = generate_participants(150, rng_seed=4)
        blob = " ".join(p.narrative for p in people)
        # Swahili/Sheng markers
        assert any(word in blob for word in ("Nili", "chama", "mwezi", "bob"))
        # entity slots got filled with recognizable Kenyan entities
        assert "Chama" in blob or "Group" in blob or "Sacco" in blob


class TestSeedDatabase:
    def test_creates_marked_synthetic_database(self, tmp_path: Path) -> None:
        db = tmp_path / "seeded.db"
        count = seed_database(count=500, rng_seed=6, database_url=f"sqlite:///{db}")
        assert count == 500
        from contextlib import closing

        with closing(sqlite3.connect(db)) as conn:
            rows = conn.execute("SELECT COUNT(*) FROM participants_raw").fetchone()[0]
            marker = conn.execute(
                "SELECT value FROM dataset_metadata WHERE key='provenance'"
            ).fetchone()[0]
        assert rows == 500
        assert "SYNTHETIC" in marker
