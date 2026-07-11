"""PII-safe logging.

Policy (see docs/governance-protocol.md): log *about* data, never log data.
Loggers obtained here pass every record through a redaction filter that
scrubs phone-number- and national-ID-shaped substrings as defense in depth,
so even a mistaken ``logger.info(row)`` cannot leak a usable identifier.
"""

from __future__ import annotations

import logging
import os
import re

_PHONE_RE = re.compile(r"(?:\+?254|0)[17]\d{8}")
_ID_RE = re.compile(r"\b\d{7,8}\b")


class PIIRedactionFilter(logging.Filter):
    """Scrub identifier-shaped substrings from log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        scrubbed = _PHONE_RE.sub("[PHONE-REDACTED]", message)
        scrubbed = _ID_RE.sub("[ID-REDACTED]", scrubbed)
        if scrubbed != message:
            record.msg = scrubbed
            record.args = ()
        return True


def get_logger(name: str) -> logging.Logger:
    """Return a logger wired with the PII redaction filter."""
    logger = logging.getLogger(name)
    if not any(isinstance(f, PIIRedactionFilter) for f in logger.filters):
        logger.addFilter(PIIRedactionFilter())
    if not logging.getLogger().handlers and not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    return logger
