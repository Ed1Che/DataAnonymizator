from __future__ import annotations

import pytest

from dataanonymizator.config import AnonymizationRules
from dataanonymizator.text_processing import Span, TextRedactor, resolve_overlaps
from dataanonymizator.text_processing.spacy_adapter import SpacyNerRecognizer


class TestSpanResolution:
    def test_lower_priority_number_wins(self) -> None:
        spans = [Span(0, 5, "b", priority=2), Span(0, 5, "a", priority=1)]
        assert resolve_overlaps(spans) == [Span(0, 5, "a", 1)]

    def test_longer_span_wins_at_equal_priority(self) -> None:
        spans = [Span(0, 5, "short", 1), Span(0, 12, "long", 1)]
        assert resolve_overlaps(spans) == [Span(0, 12, "long", 1)]

    def test_non_overlapping_all_kept_in_order(self) -> None:
        spans = [Span(10, 15, "b", 1), Span(0, 5, "a", 2)]
        assert resolve_overlaps(spans) == [Span(0, 5, "a", 2), Span(10, 15, "b", 1)]


@pytest.fixture(scope="module")
def redactor() -> TextRedactor:
    return TextRedactor(AnonymizationRules.load().text_redaction)


class TestTextRedactor:
    def test_spec_example(self, redactor: TextRedactor) -> None:
        result = redactor.redact("Nilipewa loan ya KES 7,350 na Upendo Chama huko Kibera Soweto.")
        assert result.text == "Nilipewa loan ya [AMOUNT] na [CHAMA] huko [LOCATION]."

    def test_phone_numbers(self, redactor: TextRedactor) -> None:
        assert redactor.redact("Piga simu 0712345678 leo.").text == "Piga simu [PHONE] leo."
        assert redactor.redact("Namba ni +254712345678.").text == "Namba ni [PHONE]."

    def test_national_id(self, redactor: TextRedactor) -> None:
        result = redactor.redact("ID namba 23456789 ilipotea.")
        assert "[ID]" in result.text
        assert "23456789" not in result.text

    def test_amounts_in_kenyan_styles(self, redactor: TextRedactor) -> None:
        for phrase in ("Ksh 500", "KES 12,000", "500 bob", "750/=", "elfu tano"):
            assert "[AMOUNT]" in redactor.redact(f"Nililipa {phrase} jana.").text, phrase

    def test_dates(self, redactor: TextRedactor) -> None:
        assert "[DATE]" in redactor.redact("Tulikutana 12/02/2025 asubuhi.").text
        assert "[DATE]" in redactor.redact("Alizaliwa Machi 2024.").text
        assert "[DATE]" in redactor.redact("Ilikuwa mwezi wa tano 2025.").text

    def test_hospital_school_business(self, redactor: TextRedactor) -> None:
        text = "Nilienda Kenyatta National Hospital kisha Olympic Primary School na Neema Salon."
        result = redactor.redact(text).text
        assert "[HOSPITAL]" in result
        assert "[SCHOOL]" in result
        assert "[BUSINESS]" in result

    def test_person_names_and_honorifics(self, redactor: TextRedactor) -> None:
        assert "[NAME]" in redactor.redact("Nilikopa kwa Mama Njeri wiki iliyopita.").text
        assert "[NAME]" in redactor.redact("Wanjiku alinisaidia sana.").text

    def test_unlisted_chama_caught_by_pattern(self, redactor: TextRedactor) -> None:
        result = redactor.redact("Nilijiunga na Mwangaza Sacco mwaka jana.")
        assert "[CHAMA]" in result.text

    def test_location_cue_catches_unlisted_place(self, redactor: TextRedactor) -> None:
        result = redactor.redact("Tunauza pale Shauri Yako kila siku.")
        assert "[LOCATION]" in result.text or "[LANDMARK]" in result.text

    def test_landmark(self, redactor: TextRedactor) -> None:
        assert "[LANDMARK]" in redactor.redact("Nauza nguo Gikomba Market kila siku.").text

    def test_swahili_common_nouns_survive(self, redactor: TextRedactor) -> None:
        # "biashara" is also a ward name; lowercase prose must not be eaten.
        result = redactor.redact("Nina biashara ndogo ya mboga na maisha ni ngumu.")
        assert result.text == "Nina biashara ndogo ya mboga na maisha ni ngumu."
        assert result.total_redactions == 0

    def test_empty_and_none(self, redactor: TextRedactor) -> None:
        assert redactor.redact("").text == ""
        assert redactor.redact(None).text == ""

    def test_counts_reported(self, redactor: TextRedactor) -> None:
        result = redactor.redact("Simu 0712345678 na simu 0733111222 za Upendo Chama.")
        assert result.counts["phone"] == 2
        assert result.counts["chama"] == 1
        assert result.total_redactions == 3


class TestSpacyAdapter:
    def test_gracefully_reports_unavailability(self) -> None:
        # In minimal environments spaCy is absent; adapter must not crash.
        available = SpacyNerRecognizer.is_available()
        assert isinstance(available, bool)

    @pytest.mark.skipif(not SpacyNerRecognizer.is_available(), reason="spaCy model not installed")
    def test_detects_english_entities(self) -> None:
        spans = SpacyNerRecognizer().analyze("Mary visited Nairobi in March.", priority=50)
        assert any(s.label == "person" for s in spans)
