"""Runtime configuration: environment (.env) + anonymization rules (YAML).

Secrets (``HASH_SALT``, ``DATABASE_URL``) come only from the environment.
The anonymization *policy* comes from ``config/anonymization_rules.yaml`` and
is hashed on load so every audit record can name the exact policy in force.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from dataanonymizator.utils.paths import DEFAULT_RULES_PATH, PROJECT_ROOT, RAW_DIR

_INSECURE_SALTS = {"", "change-me-to-a-long-random-value"}


class ConfigError(RuntimeError):
    """Raised when configuration is missing or insecure."""


@dataclass(frozen=True)
class Settings:
    """Environment-derived settings for one run."""

    database_url: str
    hash_salt: str
    linkage_store_path: Path

    @classmethod
    def from_env(cls, *, allow_insecure_salt: bool = False) -> Settings:
        """Load settings from the process environment (reading .env first)."""
        load_dotenv(PROJECT_ROOT / ".env")
        salt = os.environ.get("HASH_SALT", "")
        if salt in _INSECURE_SALTS and not allow_insecure_salt:
            raise ConfigError(
                "HASH_SALT is unset or still the placeholder. Set a long random value in .env "
                '(python -c "import secrets; print(secrets.token_hex(32))").'
            )
        return cls(
            database_url=os.environ.get(
                "DATABASE_URL", f"sqlite:///{RAW_DIR / 'femdiginomics.db'}"
            ),
            hash_salt=salt,
            linkage_store_path=Path(
                os.environ.get("LINKAGE_STORE_PATH", str(RAW_DIR / "linkage_store.json"))
            ),
        )


@dataclass(frozen=True)
class AnonymizationRules:
    """Parsed anonymization policy plus the SHA-256 of its source file."""

    fields: dict[str, dict[str, Any]]
    text_redaction: dict[str, Any]
    k_anonymity: dict[str, Any]
    risk: dict[str, Any]
    source_path: Path
    policy_hash: str
    version: int = field(default=1)

    @classmethod
    def load(cls, path: Path | None = None) -> AnonymizationRules:
        rules_path = path or DEFAULT_RULES_PATH
        raw_bytes = rules_path.read_bytes()
        parsed = yaml.safe_load(raw_bytes)
        for section in ("fields", "text_redaction", "k_anonymity", "risk"):
            if section not in parsed:
                raise ConfigError(f"Rules file {rules_path} is missing section '{section}'")
        return cls(
            fields=parsed["fields"],
            text_redaction=parsed["text_redaction"],
            k_anonymity=parsed["k_anonymity"],
            risk=parsed["risk"],
            source_path=rules_path,
            policy_hash=hashlib.sha256(raw_bytes).hexdigest(),
            version=int(parsed.get("version", 1)),
        )
