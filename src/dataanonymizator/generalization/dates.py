"""Date generalization to month (``2025-03``) or quarter (``2025-Q1``).

Exact collection dates can link a record to a known enumeration visit;
month or quarter granularity keeps time-series analyses possible.
"""

from __future__ import annotations

from datetime import date, datetime


def generalize_date(value: date | datetime | str | None, granularity: str = "month") -> str:
    """Generalize a date to ``month`` or ``quarter`` granularity."""
    if value is None or value == "":
        return "unknown"
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value).date()
    elif isinstance(value, datetime):
        parsed = value.date()
    else:
        parsed = value
    if granularity == "month":
        return f"{parsed.year:04d}-{parsed.month:02d}"
    if granularity == "quarter":
        return f"{parsed.year:04d}-Q{(parsed.month - 1) // 3 + 1}"
    raise ValueError(f"unsupported granularity: {granularity!r}")
