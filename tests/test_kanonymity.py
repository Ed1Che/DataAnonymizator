from __future__ import annotations

import pandas as pd
import pytest

from dataanonymizator.kanonymity import KAnonymityError, KAnonymizer


def make_frame(groups: list[tuple[str, str, int]]) -> pd.DataFrame:
    """groups: (age_band, ward, copies)"""
    rows = []
    for band, ward, copies in groups:
        rows += [{"age_band": band, "ward": ward, "education": "Primary"}] * copies
    return pd.DataFrame(rows)


class TestKAnonymizer:
    def test_already_anonymous_dataset_untouched(self) -> None:
        df = make_frame([("25–29", "Lindi", 5), ("30–34", "Makina", 6)])
        anonymizer = KAnonymizer(k=5, quasi_identifiers=["age_band", "ward"])
        result, report = anonymizer.apply(df)
        assert len(result) == 11
        assert report.suppressed_records == 0
        assert report.steps == []
        assert report.min_group_size_after == 5

    def test_small_groups_suppressed_without_ladder(self) -> None:
        df = make_frame([("25–29", "Lindi", 5), ("30–34", "Makina", 2)])
        anonymizer = KAnonymizer(
            k=5, quasi_identifiers=["age_band", "ward"], max_suppression_rate=0.5
        )
        result, report = anonymizer.apply(df)
        assert len(result) == 5
        assert report.suppressed_records == 2
        assert report.max_reid_probability_after <= 0.2

    def test_ladder_generalizes_before_suppressing(self) -> None:
        # Two wards in the same sub-county, each too small alone.
        df = make_frame([("25–29", "Lindi", 3), ("25–29", "Makina", 3)])
        df["sub_county"] = "Kibra"
        anonymizer = KAnonymizer(
            k=5,
            quasi_identifiers=["age_band", "ward"],
            generalization_ladder=[
                {"field": "ward", "action": "replace_with", "source": "sub_county"}
            ],
            max_suppression_rate=0.0,
        )
        result, report = anonymizer.apply(df)
        assert len(result) == 6
        assert report.suppressed_records == 0
        assert set(result["ward"]) == {"Kibra"}
        assert len(report.steps) == 1

    def test_map_with_and_collapse_actions(self) -> None:
        df = pd.DataFrame(
            {
                "age_band": ["25–29"] * 6,
                "occupation": ["Fish monger", "Water vendor", "Tailor / fundi wa nguo"] * 2,
            }
        )
        anonymizer = KAnonymizer(
            k=5,
            quasi_identifiers=["age_band", "occupation"],
            generalization_ladder=[
                {"field": "occupation", "action": "map_with", "dictionary": "occ"},
                {"field": "occupation", "action": "collapse", "value": "Any"},
            ],
            mappings={"occ": {"Fish monger": "Trade", "Water vendor": "Trade"}},
            max_suppression_rate=0.5,
        )
        result, report = anonymizer.apply(df)
        assert set(result["occupation"]) == {"Any"}
        assert report.suppressed_records == 0

    def test_band_action(self) -> None:
        df = pd.DataFrame({"household_size": [1, 2, 3, 4, 5, 6], "age_band": ["25–29"] * 6})
        anonymizer = KAnonymizer(
            k=3,
            quasi_identifiers=["age_band", "household_size"],
            generalization_ladder=[{"field": "household_size", "action": "band", "width": 3}],
            max_suppression_rate=0.6,
        )
        result, report = anonymizer.apply(df)
        # sizes 1..6 band to 0–2 (x2), 3–5 (x3), 6–8 (x1); only 3–5 reaches k=3
        assert set(result["household_size"]) == {"3–5"}
        assert report.records_after + report.suppressed_records == 6

    def test_widen_band_action(self) -> None:
        df = pd.DataFrame({"age_band": ["25–29", "20–24"] * 3})
        anonymizer = KAnonymizer(
            k=5,
            quasi_identifiers=["age_band"],
            generalization_ladder=[{"field": "age_band", "action": "widen_band", "width": 10}],
        )
        result, _ = anonymizer.apply(df)
        assert set(result["age_band"]) == {"20–29"}

    def test_suppression_cap_enforced(self) -> None:
        df = make_frame([(f"b{i}", f"w{i}", 1) for i in range(10)])
        anonymizer = KAnonymizer(
            k=5, quasi_identifiers=["age_band", "ward"], max_suppression_rate=0.15
        )
        with pytest.raises(KAnonymityError, match="suppress"):
            anonymizer.apply(df)

    def test_missing_quasi_identifier_rejected(self) -> None:
        with pytest.raises(KAnonymityError, match="missing"):
            KAnonymizer(k=3, quasi_identifiers=["nope"]).apply(pd.DataFrame({"a": [1]}))

    def test_unknown_action_rejected(self) -> None:
        df = make_frame([("25–29", "Lindi", 1)])
        anonymizer = KAnonymizer(
            k=5,
            quasi_identifiers=["age_band"],
            generalization_ladder=[{"field": "age_band", "action": "teleport"}],
            max_suppression_rate=0.0,
        )
        with pytest.raises(ValueError, match="teleport"):
            anonymizer.apply(df)

    def test_unknown_mapping_rejected(self) -> None:
        df = make_frame([("25–29", "Lindi", 1)])
        anonymizer = KAnonymizer(
            k=5,
            quasi_identifiers=["age_band"],
            generalization_ladder=[
                {"field": "age_band", "action": "map_with", "dictionary": "ghost"}
            ],
            max_suppression_rate=0.0,
        )
        with pytest.raises(ValueError, match="ghost"):
            anonymizer.apply(df)

    def test_invalid_k_rejected(self) -> None:
        with pytest.raises(ValueError):
            KAnonymizer(k=0, quasi_identifiers=["age_band"])

    @pytest.mark.parametrize("k", [3, 5, 10])
    def test_configurable_k_guarantee_holds(self, k: int) -> None:
        df = make_frame([("25–29", "Lindi", 12), ("30–34", "Lindi", 7), ("35–39", "Makina", 4)])
        anonymizer = KAnonymizer(
            k=k, quasi_identifiers=["age_band", "ward"], max_suppression_rate=1.0
        )
        result, report = anonymizer.apply(df)
        if len(result):
            assert result.groupby(["age_band", "ward"]).size().min() >= k
        assert report.k == k
