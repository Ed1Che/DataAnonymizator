"""Age generalization into fixed-width bands: ``26`` -> ``25–29``.

Bands align to multiples of the band width so the same age always lands in
the same band regardless of the dataset it appears in (no data-dependent
band edges that could themselves leak information).
"""

from __future__ import annotations

EN_DASH = "–"


def age_band(age: int | None, width: int = 5) -> str:
    """Return the aligned band containing ``age``, e.g. ``25–29`` for 26."""
    if width <= 0:
        raise ValueError("band width must be positive")
    if age is None or age < 0:
        return "unknown"
    lower = (int(age) // width) * width
    return f"{lower}{EN_DASH}{lower + width - 1}"


def widen_age_band(band: str, width: int = 10) -> str:
    """Re-band an existing band string into a wider band (k-anonymity ladder).

    ``25–29`` widened to width 10 becomes ``20–29``. Unparseable inputs
    (e.g. ``unknown``) are returned unchanged rather than guessed at.
    """
    lower_text = band.split(EN_DASH)[0].strip()
    if not lower_text.isdigit():
        return band
    return age_band(int(lower_text), width=width)
