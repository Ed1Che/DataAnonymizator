"""Optional spaCy NER adapter.

spaCy has no Swahili model and its English models miss most Sheng entities,
so statistical NER is a *supplement* for English-heavy narratives, never the
core control. The adapter degrades gracefully: if spaCy or the model is not
installed, ``SpacyNerRecognizer.is_available()`` is False and the pipeline
simply runs the deterministic stack.

Enable with::

    pip install spacy && python -m spacy download en_core_web_sm

    redactor = TextRedactor(rules, extra_recognizers=[SpacyNerRecognizer()])
"""

from __future__ import annotations

from typing import Any

from dataanonymizator.text_processing.spans import Span

_ENTITY_LABEL_MAP = {
    "PERSON": "person",
    "GPE": "location",
    "LOC": "location",
    "FAC": "landmark",
    "ORG": "business",
    "MONEY": "amount",
    "DATE": "date",
}


class SpacyNerRecognizer:
    """Wraps a spaCy pipeline as a Recognizer (see recognizers.Recognizer)."""

    label = "spacy_ner"

    def __init__(self, model: str = "en_core_web_sm") -> None:
        self._nlp: Any = None
        self._model = model

    @staticmethod
    def is_available(model: str = "en_core_web_sm") -> bool:
        try:
            import spacy.util
        except ImportError:
            return False
        return bool(spacy.util.is_package(model))

    def _load(self) -> Any:
        if self._nlp is None:
            import spacy

            self._nlp = spacy.load(self._model)
        return self._nlp

    def analyze(self, text: str, priority: int) -> list[Span]:
        doc = self._load()(text)
        return [
            Span(ent.start_char, ent.end_char, _ENTITY_LABEL_MAP[ent.label_], priority)
            for ent in doc.ents
            if ent.label_ in _ENTITY_LABEL_MAP
        ]
