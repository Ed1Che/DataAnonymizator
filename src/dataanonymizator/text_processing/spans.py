"""Entity spans and overlap resolution.

Recognizers may disagree (a phone number is also an 8-digit-ish token; a
chama name contains a person name). Resolution is deterministic: lower
priority number wins, then the longer span, then the earlier one. The result
is a non-overlapping set safe to substitute right-to-left.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    """A detected entity occurrence in a text."""

    start: int
    end: int
    label: str
    priority: int = 100

    def overlaps(self, other: Span) -> bool:
        return self.start < other.end and other.start < self.end

    @property
    def length(self) -> int:
        return self.end - self.start


def resolve_overlaps(spans: list[Span]) -> list[Span]:
    """Return a conflict-free subset of ``spans``, ordered by position."""
    ranked = sorted(spans, key=lambda s: (s.priority, -s.length, s.start))
    kept: list[Span] = []
    for candidate in ranked:
        if not any(candidate.overlaps(existing) for existing in kept):
            kept.append(candidate)
    return sorted(kept, key=lambda s: s.start)
