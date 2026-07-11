"""Location generalization along the administrative hierarchy.

Street/settlement -> dropped; ward -> sub-county on demand (used by the
k-anonymity ladder); GPS never survives ingestion. The hierarchy comes from
``data/dictionaries/geography.json`` so policy and code share one source.
"""

from __future__ import annotations

from pathlib import Path

from dataanonymizator.utils.dictionaries import DICTIONARIES_DIR, load_geography


class LocationGeneralizer:
    """Maps wards up the hierarchy: ward -> sub-county -> county."""

    def __init__(self, base_dir: Path = DICTIONARIES_DIR) -> None:
        geography = load_geography(base_dir)
        self._ward_to_sub_county: dict[str, str] = {}
        self._sub_county_to_county: dict[str, str] = {}
        for county, sub_counties in geography["counties"].items():
            for sub_county, wards in sub_counties.items():
                self._sub_county_to_county[sub_county] = county
                for ward in wards:
                    self._ward_to_sub_county[ward] = sub_county

    def ward_to_sub_county(self, ward: str, fallback: str | None = None) -> str:
        """Generalize a ward to its sub-county (fallback wins over guessing)."""
        return self._ward_to_sub_county.get(ward, fallback or ward)

    def sub_county_to_county(self, sub_county: str, fallback: str | None = None) -> str:
        return self._sub_county_to_county.get(sub_county, fallback or sub_county)
