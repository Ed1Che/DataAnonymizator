from __future__ import annotations

from datetime import date, datetime

import pytest

from dataanonymizator.generalization import (
    LocationGeneralizer,
    age_band,
    bucket_amount,
    generalize_date,
    widen_age_band,
)


class TestAgeBand:
    def test_spec_example(self) -> None:
        assert age_band(26) == "25–29"

    def test_band_edges(self) -> None:
        assert age_band(25) == "25–29"
        assert age_band(29) == "25–29"
        assert age_band(30) == "30–34"

    def test_missing_age(self) -> None:
        assert age_band(None) == "unknown"
        assert age_band(-1) == "unknown"

    def test_invalid_width(self) -> None:
        with pytest.raises(ValueError):
            age_band(26, width=0)

    def test_widen(self) -> None:
        assert widen_age_band("25–29", width=10) == "20–29"
        assert widen_age_band("unknown") == "unknown"


class TestBucketAmount:
    def test_spec_example(self) -> None:
        assert bucket_amount(4750) == "KES 4,000–5,000"

    def test_exact_boundary_goes_to_upper_bucket(self) -> None:
        assert bucket_amount(5000) == "KES 5,000–6,000"

    def test_custom_bucket_and_currency(self) -> None:
        assert bucket_amount(437, bucket_size=500, currency="USD") == "USD 0–500"

    def test_missing(self) -> None:
        assert bucket_amount(None) == "unknown"
        assert bucket_amount(-5) == "unknown"

    def test_invalid_bucket_size(self) -> None:
        with pytest.raises(ValueError):
            bucket_amount(100, bucket_size=0)


class TestGeneralizeDate:
    def test_month(self) -> None:
        assert generalize_date(date(2025, 3, 14)) == "2025-03"

    def test_quarter(self) -> None:
        assert generalize_date(date(2025, 3, 14), granularity="quarter") == "2025-Q1"
        assert generalize_date(date(2025, 10, 1), granularity="quarter") == "2025-Q4"

    def test_accepts_strings_and_datetimes(self) -> None:
        assert generalize_date("2025-03-14") == "2025-03"
        assert generalize_date(datetime(2025, 3, 14, 10, 30)) == "2025-03"

    def test_missing(self) -> None:
        assert generalize_date(None) == "unknown"
        assert generalize_date("") == "unknown"

    def test_invalid_granularity(self) -> None:
        with pytest.raises(ValueError):
            generalize_date(date(2025, 3, 14), granularity="week")


class TestLocationGeneralizer:
    def test_ward_to_sub_county(self) -> None:
        gen = LocationGeneralizer()
        assert gen.ward_to_sub_county("Lindi") == "Kibra"

    def test_sub_county_to_county(self) -> None:
        gen = LocationGeneralizer()
        assert gen.sub_county_to_county("Kibra") == "Nairobi"

    def test_unknown_ward_uses_fallback(self) -> None:
        gen = LocationGeneralizer()
        assert gen.ward_to_sub_county("Nowhere", fallback="SomeSub") == "SomeSub"
        assert gen.ward_to_sub_county("Nowhere") == "Nowhere"
