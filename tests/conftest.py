"""Shared fixtures. All test data is synthetic."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

from dataanonymizator.config import AnonymizationRules, Settings
from dataanonymizator.utils.paths import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "database"))

TEST_SALT = "unit-test-salt-not-a-secret-0123456789abcdef"


@pytest.fixture(scope="session")
def rules() -> AnonymizationRules:
    return AnonymizationRules.load()


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'raw.db'}",
        hash_salt=TEST_SALT,
        linkage_store_path=tmp_path / "linkage_store.json",
    )


@pytest.fixture()
def raw_frame() -> pd.DataFrame:
    """A tiny raw dataset with every required column and embedded PII."""
    rows = []
    for i in range(1, 13):
        rows.append(
            {
                "participant_id": f"P-{i:04d}",
                "full_name": "Mary Wanjiku" if i % 2 else "Achieng Otieno",
                "age": 24 + (i % 3),
                "phone_number": f"07123456{i:02d}",
                "national_id": f"2345{i:04d}",
                "county": "Nairobi",
                "sub_county": "Kibra",
                "ward": "Lindi",
                "settlement": "Kibera Soweto",
                "street": "Jogoo Road",
                "occupation": "Mama mboga (vegetable vendor)",
                "monthly_income": 9500.0,
                "household_size": 4,
                "education": "Primary complete",
                "marital_status": "Married",
                "savings_balance": 4750.0,
                "debt_balance": 1200.0,
                "loan_amount": 7350.0,
                "health_expenses": 800.0,
                "chama_name": "Upendo Chama",
                "chama_contribution": 500.0,
                "children_count": 2,
                "narrative": (
                    f"Nilipewa loan ya KES 7,350 na Upendo Chama huko Kibera Soweto. "
                    f"Simu yangu ni 07123456{i:02d}, ID namba 2345{i:04d}."
                ),
                "collection_date": "2025-03-14",
            }
        )
    return pd.DataFrame(rows)
