"""Canonical project paths.

The raw/processed/output separation is a security control, not a convenience:
raw data (pre-anonymization) lives only under ``data/raw`` which is gitignored
and expected to carry restrictive permissions; everything a researcher may see
lands in ``data/output``.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = DATA_DIR / "output"
DICTIONARIES_DIR = DATA_DIR / "dictionaries"
LOGS_DIR = PROJECT_ROOT / "logs"
EXAMPLES_DIR = PROJECT_ROOT / "examples"

DEFAULT_RULES_PATH = CONFIG_DIR / "anonymization_rules.yaml"


def ensure_data_dirs() -> None:
    """Create the data directories if missing (idempotent)."""
    for directory in (RAW_DIR, PROCESSED_DIR, OUTPUT_DIR, LOGS_DIR, EXAMPLES_DIR):
        directory.mkdir(parents=True, exist_ok=True)
