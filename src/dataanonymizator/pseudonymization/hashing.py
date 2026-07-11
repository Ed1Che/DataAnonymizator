"""Salted SHA-256 hashing of low-entropy identifiers.

National IDs are short numeric strings: unsalted SHA-256 would fall to a
trivial brute-force of the ~10^8 ID space. An installation-specific salt
(``HASH_SALT``) makes precomputation useless outside this installation.
The result is a *pseudonym*, not anonymous data — the salt holder could
re-compute — which is why the salt lives only in the environment.
"""

from __future__ import annotations

import hashlib
import hmac


def hash_identifier(value: str | None, salt: str) -> str:
    """Return the hex HMAC-SHA-256 of ``value`` under ``salt``.

    HMAC is used instead of naive concatenation to rule out length-extension
    ambiguity between salt and value.
    """
    if not salt:
        raise ValueError("Refusing to hash with an empty salt (see .env.example, HASH_SALT)")
    if value is None or value == "":
        return ""
    normalized = value.strip()
    return hmac.new(salt.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256).hexdigest()
