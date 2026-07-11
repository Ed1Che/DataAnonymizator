"""Phone number masking.

Masking keeps enough shape for quality checks (prefix identifies the network,
suffix supports manual deduplication conversations) while destroying the
dialable number: ``0712345678`` -> ``0712****78``.
"""

from __future__ import annotations

import re

_NON_DIAL = re.compile(r"[\s\-().]")


def mask_phone(phone: str | None, keep_prefix: int = 4, keep_suffix: int = 2) -> str:
    """Mask the middle digits of a phone number.

    Formatting characters (spaces, dashes) are stripped before masking so the
    same number always yields the same mask. Numbers too short to retain both
    prefix and suffix are fully masked — never returned as-is.
    """
    if not phone:
        return ""
    normalized = _NON_DIAL.sub("", phone)
    if keep_prefix < 0 or keep_suffix < 0:
        raise ValueError("keep_prefix and keep_suffix must be non-negative")
    if len(normalized) <= keep_prefix + keep_suffix:
        return "*" * len(normalized)
    hidden = len(normalized) - keep_prefix - keep_suffix
    suffix = normalized[len(normalized) - keep_suffix :] if keep_suffix else ""
    return normalized[:keep_prefix] + "*" * hidden + suffix
