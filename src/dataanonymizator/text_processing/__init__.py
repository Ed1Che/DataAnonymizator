"""Free-text anonymization for Swahili/Sheng/English narratives."""

from dataanonymizator.text_processing.redactor import RedactionResult, TextRedactor
from dataanonymizator.text_processing.spans import Span, resolve_overlaps

__all__ = ["RedactionResult", "Span", "TextRedactor", "resolve_overlaps"]
