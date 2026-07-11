"""The narrative redaction engine.

Runs every configured recognizer over a text, resolves conflicting spans
deterministically, and substitutes policy-defined placeholders:

    "Nilipewa loan ya KES 7,350 na Upendo Chama huko Kibera Soweto."
 -> "Nilipewa loan ya [AMOUNT] na [CHAMA] huko [LOCATION]."
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dataanonymizator.text_processing.recognizers import (
    Recognizer,
    build_default_recognizers,
)
from dataanonymizator.text_processing.spans import Span, resolve_overlaps
from dataanonymizator.utils.dictionaries import (
    DICTIONARIES_DIR,
    all_person_names,
    all_place_names,
    load_geography,
    load_organizations,
)

# Which registry entries implement each policy label, in-policy order.
_LABEL_TO_RECOGNIZERS: dict[str, tuple[str, ...]] = {
    "phone": ("phone",),
    "national_id": ("national_id",),
    "amount": ("amount",),
    "date": ("date",),
    "chama": ("chama_dictionary", "chama_pattern"),
    "hospital": ("hospital_dictionary",),
    "school": ("school_dictionary",),
    "business": ("business_dictionary",),
    "landmark": ("landmark_dictionary",),
    "location": ("location_dictionary", "location_cue"),
    "person": ("person_dictionary", "person_honorific"),
}


@dataclass
class RedactionResult:
    """Outcome of redacting one text."""

    text: str
    spans: list[Span] = field(default_factory=list)
    counts: Counter[str] = field(default_factory=Counter)

    @property
    def total_redactions(self) -> int:
        return sum(self.counts.values())


class TextRedactor:
    """Applies the configured recognizer stack to free text."""

    def __init__(
        self,
        text_redaction_rules: dict[str, Any],
        dictionaries_dir: Path = DICTIONARIES_DIR,
        extra_recognizers: list[Recognizer] | None = None,
    ) -> None:
        organizations = load_organizations(dictionaries_dir)
        geography = load_geography(dictionaries_dir)
        dictionary_terms: dict[str, list[str]] = {
            "person": all_person_names(dictionaries_dir),
            "location": all_place_names(dictionaries_dir),
            "chama": organizations["chamas"],
            "hospital": organizations["hospitals"],
            "school": organizations["schools"],
            "business": organizations["businesses"],
            "landmark": geography["landmarks"],
        }
        registry = build_default_recognizers(dictionary_terms)

        self._placeholders: dict[str, str] = dict(text_redaction_rules["placeholders"])
        self._stack: list[tuple[Recognizer, int]] = []
        for priority, label in enumerate(text_redaction_rules["recognizers"]):
            for registry_key in _LABEL_TO_RECOGNIZERS.get(label, ()):
                self._stack.append((registry[registry_key], priority))
        for recognizer in extra_recognizers or []:
            self._stack.append((recognizer, len(self._stack) + 100))

    def analyze(self, text: str) -> list[Span]:
        """Return the conflict-free entity spans found in ``text``."""
        raw_spans: list[Span] = []
        for recognizer, priority in self._stack:
            raw_spans.extend(recognizer.analyze(text, priority))
        return resolve_overlaps(raw_spans)

    def redact(self, text: str | None) -> RedactionResult:
        """Replace every detected entity with its policy placeholder."""
        if not text:
            return RedactionResult(text="")
        spans = self.analyze(text)
        counts: Counter[str] = Counter(span.label for span in spans)
        redacted = text
        for span in reversed(spans):  # right-to-left keeps earlier offsets valid
            placeholder = self._placeholders.get(span.label, f"[{span.label.upper()}]")
            redacted = redacted[: span.start] + placeholder + redacted[span.end :]
        return RedactionResult(text=redacted, spans=spans, counts=counts)
