from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from dataanonymizator.utils.audit import AuditLogger
from dataanonymizator.utils.dictionaries import (
    all_person_names,
    all_place_names,
    load_education_groups,
    load_occupation_categories,
)
from dataanonymizator.utils.logging_utils import PIIRedactionFilter, get_logger


class TestAuditLogger:
    def test_writes_jsonl_with_run_id(self, tmp_path: Path) -> None:
        audit = AuditLogger(tmp_path / "audit.log", run_id="testrun")
        audit.log("stage_a", "did_thing", records=10)
        audit.log("stage_b", "did_other", records=9)
        lines = (tmp_path / "audit.log").read_text().strip().splitlines()
        assert len(lines) == 2
        first = json.loads(lines[0])
        assert first["run_id"] == "testrun"
        assert first["stage"] == "stage_a"
        assert first["details"] == {"records": 10}

    def test_append_only_across_instances(self, tmp_path: Path) -> None:
        path = tmp_path / "audit.log"
        AuditLogger(path).log("s", "e1")
        AuditLogger(path).log("s", "e2")
        assert len(path.read_text().strip().splitlines()) == 2

    def test_rejects_value_like_detail_keys(self, tmp_path: Path) -> None:
        audit = AuditLogger(tmp_path / "audit.log")
        with pytest.raises(ValueError, match="aggregates"):
            audit.log("stage", "oops", national_id="23456789")


class TestPIISafeLogging:
    def test_phone_numbers_scrubbed(self, caplog: pytest.LogCaptureFixture) -> None:
        logger = get_logger("test.pii.phone")
        with caplog.at_level(logging.INFO, logger="test.pii.phone"):
            logger.info("participant phone is 0712345678 ok")
        assert "0712345678" not in caplog.text
        assert "[PHONE-REDACTED]" in caplog.text

    def test_id_numbers_scrubbed(self, caplog: pytest.LogCaptureFixture) -> None:
        logger = get_logger("test.pii.id")
        with caplog.at_level(logging.INFO, logger="test.pii.id"):
            logger.info("id 23456789 seen")
        assert "23456789" not in caplog.text

    def test_clean_messages_untouched(self) -> None:
        record = logging.LogRecord("n", logging.INFO, "p", 1, "processed 42 records", (), None)
        assert PIIRedactionFilter().filter(record) is True
        assert record.getMessage() == "processed 42 records"


class TestDictionaries:
    def test_person_names_loaded(self) -> None:
        names = all_person_names()
        assert "Wanjiku" in names
        assert len(names) > 80

    def test_place_names_include_all_levels(self) -> None:
        places = all_place_names()
        assert {"Nairobi", "Kibra", "Lindi", "Kibera Soweto"} <= set(places)

    def test_mappings_are_total_enough(self) -> None:
        occupations = load_occupation_categories()
        assert occupations["Fish monger"] == "Informal trade"
        education = load_education_groups()
        assert set(education.values()) == {"Primary or less", "Secondary", "Tertiary"}
