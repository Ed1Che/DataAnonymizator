"""Loader for the shared entity dictionaries under ``data/dictionaries``.

The same vocabularies drive both synthesis (seeding fake records) and
recognition (redacting narratives), which guarantees recall on every entity
the generator can emit; regex and rule-based recognizers cover unseen ones.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from dataanonymizator.utils.paths import DICTIONARIES_DIR


def _load(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    data.pop("_comment", None)
    return data


@cache
def load_names(base_dir: Path = DICTIONARIES_DIR) -> dict[str, list[str]]:
    return _load(base_dir / "names.json")


@cache
def load_geography(base_dir: Path = DICTIONARIES_DIR) -> dict[str, Any]:
    return _load(base_dir / "geography.json")


@cache
def load_organizations(base_dir: Path = DICTIONARIES_DIR) -> dict[str, list[str]]:
    return _load(base_dir / "organizations.json")


@cache
def load_occupation_categories(base_dir: Path = DICTIONARIES_DIR) -> dict[str, str]:
    return _load(base_dir / "occupation_categories.json")


@cache
def load_education_groups(base_dir: Path = DICTIONARIES_DIR) -> dict[str, str]:
    return _load(base_dir / "education_groups.json")


def all_person_names(base_dir: Path = DICTIONARIES_DIR) -> list[str]:
    names = load_names(base_dir)
    return sorted(
        set(names["female_first_names"]) | set(names["male_first_names"]) | set(names["surnames"])
    )


def all_place_names(base_dir: Path = DICTIONARIES_DIR) -> list[str]:
    geo = load_geography(base_dir)
    places: set[str] = set(geo["settlements"]) | set(geo["streets"])
    for county, sub_counties in geo["counties"].items():
        places.add(county)
        for sub_county, wards in sub_counties.items():
            places.add(sub_county)
            places.update(wards)
    return sorted(places)
