from __future__ import annotations

import json
from pathlib import Path

from dataanonymizator.reporting import render_markdown_report, write_reports

SAMPLE_STATS = {
    "run_id": "abc123",
    "timestamp": "2026-07-11T00:00:00+00:00",
    "policy_hash": "f" * 64,
    "validation": {"records": 100, "issues": []},
    "pii_detection": {"structured": {"full_name": 100, "phone_number": 100}},
    "transformations": {
        "masked": ["phone_number"],
        "hashed": ["national_id"],
        "dropped": ["full_name"],
        "bucketed": ["monthly_income"],
    },
    "redaction": {
        "narratives_processed": 100,
        "narratives_redacted": 97,
        "total_redactions": 250,
        "by_label": {"amount": 120, "chama": 60, "phone": 10},
    },
    "k_anonymity": {
        "k": 5,
        "quasi_identifiers": ["age_band", "ward"],
        "records_before": 100,
        "records_after": 93,
        "violating_records_before": 40,
        "suppressed_records": 7,
        "min_group_size_before": 1,
        "min_group_size_after": 5,
        "max_reid_probability_before": 1.0,
        "max_reid_probability_after": 0.2,
        "suppression_rate": 0.07,
        "steps": [
            {
                "description": "replaced 'ward' with coarser 'sub_county'",
                "field": "ward",
                "violating_before": 40,
                "violating_after": 7,
            }
        ],
    },
    "residual_risk": {"notes": ["custom note"]},
}


class TestRiskReport:
    def test_markdown_covers_all_sections(self) -> None:
        report = render_markdown_report(SAMPLE_STATS)
        for heading in (
            "# Anonymization & Re-identification Risk Report",
            "## 1. PII detected",
            "## 2. Transformations applied",
            "## 3. Narrative redaction",
            "## 4. k-anonymity",
            "## 5. Residual risk assessment",
        ):
            assert heading in report
        assert "abc123" in report
        assert "7 (7.0%)" in report  # suppression
        assert "100.0% → 20.0%" in report  # re-id probability drop
        assert "custom note" in report

    def test_empty_ladder_noted(self) -> None:
        stats = json.loads(json.dumps(SAMPLE_STATS))
        stats["k_anonymity"]["steps"] = []
        assert "already satisfied k" in render_markdown_report(stats)

    def test_write_reports_creates_both_files(self, tmp_path: Path) -> None:
        md, js = write_reports(SAMPLE_STATS, tmp_path)
        assert md.exists() and js.exists()
        assert json.loads(js.read_text())["run_id"] == "abc123"
