"""Entity recognizers: regex, dictionary lookup, and rule-based patterns.

Design notes
------------
* Deterministic recognizers are preferred over statistical NER for this
  corpus: spaCy ships no Swahili model and its English models miss most
  Sheng entities, while deterministic rules are auditable and unit-testable.
  (A spaCy adapter exists in ``spacy_adapter.py`` for English-heavy text.)
* The bias is fail-closed: over-redaction (a stray ``[ID]`` on an amount) is
  an accepted cost; under-redaction is a defect.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Protocol

from dataanonymizator.text_processing.spans import Span


class Recognizer(Protocol):
    """Anything that can find entity spans in text."""

    label: str

    def analyze(self, text: str, priority: int) -> list[Span]: ...


class RegexRecognizer:
    """Finds spans matching any of a set of compiled patterns.

    If a pattern defines group 1, only that group is the entity (used by
    cue-word rules like ``huko <Place>`` where the cue itself stays).
    """

    def __init__(self, label: str, patterns: Sequence[re.Pattern[str]]) -> None:
        self.label = label
        self._patterns = list(patterns)

    def analyze(self, text: str, priority: int) -> list[Span]:
        spans: list[Span] = []
        for pattern in self._patterns:
            for match in pattern.finditer(text):
                group = 1 if match.lastindex else 0
                start, end = match.span(group)
                if end > start:
                    spans.append(Span(start, end, self.label, priority))
        return spans


class DictionaryRecognizer(RegexRecognizer):
    """Whole-word matching against a curated term list.

    Longer terms are tried first so ``Kibera Soweto`` beats ``Kibera``.
    Person names match case-sensitively to avoid eating common lowercase
    words; everything else matches case-insensitively.
    """

    def __init__(self, label: str, terms: Iterable[str], case_sensitive: bool = False) -> None:
        ordered = sorted({t for t in terms if t}, key=len, reverse=True)
        if not ordered:
            super().__init__(label, [])
            return
        alternation = "|".join(re.escape(term) for term in ordered)
        flags = 0 if case_sensitive else re.IGNORECASE
        super().__init__(label, [re.compile(rf"\b(?:{alternation})\b", flags)])


# --- Pattern library ---------------------------------------------------------

PHONE_PATTERNS = [
    re.compile(r"(?:\+?254|0)\s?[17]\d{2}[\s.-]?\d{3}[\s.-]?\d{3}\b"),
]

# Kenyan national IDs are 7–8 digit numbers; the phone recognizer runs at
# higher priority so 10-digit numbers are never split into an ID.
NATIONAL_ID_PATTERNS = [
    re.compile(
        r"(?:\b(?:ID|kitambulisho)\s*(?:no\.?|namba|number)?\s*[:\-]?\s*)?\b\d{7,8}\b",
        re.IGNORECASE,
    ),
]

AMOUNT_PATTERNS = [
    re.compile(r"(?:KES|KSh?s?\.?|shilingi)\s?\d[\d,]*(?:\.\d{1,2})?", re.IGNORECASE),
    re.compile(r"\b\d[\d,]*\s?(?:bob|chapaa|mangota)\b", re.IGNORECASE),
    re.compile(r"\b\d[\d,]*/[=-]"),
    re.compile(r"\belfu\s+\w+\b", re.IGNORECASE),
]

_MONTHS = (
    "Januari|Februari|Machi|Aprili|Mei|Juni|Julai|Agosti|Septemba|Oktoba|Novemba|Desemba|"
    "January|February|March|April|May|June|July|August|September|October|November|December"
)
DATE_PATTERNS = [
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    re.compile(
        rf"\b(?:tarehe\s+\d{{1,2}}\s+)?(?:{_MONTHS})(?:\s+\d{{1,2}})?(?:,?\s+\d{{4}})?\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bmwezi wa \w+(?:\s+\d{4})?\b", re.IGNORECASE),
]

# Chama/savings-group shapes not covered by the dictionary: capitalized words
# followed by a group keyword, or the Swahili "chama cha/yetu <Name>" form.
CHAMA_PATTERNS = [
    re.compile(
        r"\b(?:[A-Z][\w'’-]+\s+){1,3}"
        r"(?:Chama|Sacco|Women Group|Self[- ]?Help Group|Merry-?Go-?Round|"
        r"Table Banking|Investment Group|Group)\b"
    ),
    re.compile(r"\bchama\s+(?:cha|chetu|yetu|ya)\s+([A-Z][\w'’-]+)", re.IGNORECASE),
]

# Honorific + capitalized word is a person even if the name is not in the
# dictionary: "Mama Njeri", "Bi. Halima", "Sista Wanja".
HONORIFIC_NAME_PATTERNS = [
    re.compile(r"\b(?:Mama|Bi\.|Bibi|Mzee|Baba|Shosho|Nyanya|Auntie|Sista)\s+[A-Z][\w'’-]+\b"),
]

# Swahili location cues: "huko Kibera", "pale Kondele", "kule Kayole".
LOCATION_CUE_PATTERNS = [
    re.compile(r"\b(?:huko|pale|kule)\s+([A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+)?)"),
]


def build_default_recognizers(
    dictionaries: Mapping[str, Iterable[str]],
) -> dict[str, Recognizer]:
    """Assemble the recognizer registry.

    ``dictionaries`` maps label -> term list (person, location, chama,
    hospital, school, business, landmark). Regex/rule recognizers are merged
    with dictionary recognizers for the same label where both exist.
    """
    registry: dict[str, Recognizer] = {
        "phone": RegexRecognizer("phone", PHONE_PATTERNS),
        "national_id": RegexRecognizer("national_id", NATIONAL_ID_PATTERNS),
        "amount": RegexRecognizer("amount", AMOUNT_PATTERNS),
        "date": RegexRecognizer("date", DATE_PATTERNS),
    }

    # Person/location/landmark match case-sensitively: many entries double as
    # common Swahili/English words in lowercase ("biashara" the noun vs the
    # "Biashara" ward, "faith" vs "Faith"). Organization names are distinctive
    # enough to match case-insensitively.
    dictionary_labels = {
        "person": True,
        "location": True,
        "landmark": True,
        "chama": False,
        "hospital": False,
        "school": False,
        "business": False,
    }
    for dict_label, case_sensitive in dictionary_labels.items():
        terms = dictionaries.get(dict_label, [])
        registry[f"{dict_label}_dictionary"] = DictionaryRecognizer(
            dict_label, terms, case_sensitive=case_sensitive
        )

    registry["chama_pattern"] = RegexRecognizer("chama", CHAMA_PATTERNS)
    registry["person_honorific"] = RegexRecognizer("person", HONORIFIC_NAME_PATTERNS)
    registry["location_cue"] = RegexRecognizer("location", LOCATION_CUE_PATTERNS)
    return registry
