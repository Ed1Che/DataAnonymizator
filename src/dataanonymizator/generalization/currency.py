"""Financial value bucketing: ``KES 4,750`` -> ``KES 4,000–5,000``.

Buckets align to multiples of the bucket size. Exact amounts are strong
quasi-identifiers (a specific loan amount can single out one woman in a
ward); buckets keep analytic value while breaking that linkage.
"""

from __future__ import annotations

EN_DASH = "–"


def bucket_amount(amount: float | None, bucket_size: int = 1000, currency: str = "KES") -> str:
    """Return the aligned bucket containing ``amount`` as a display string."""
    if bucket_size <= 0:
        raise ValueError("bucket_size must be positive")
    if amount is None or amount < 0:
        return "unknown"
    lower = (int(amount) // bucket_size) * bucket_size
    upper = lower + bucket_size
    return f"{currency} {lower:,}{EN_DASH}{upper:,}"
