"""Configurable k-anonymity.

A record is k-anonymous when at least ``k`` records share its combination of
quasi-identifier (QI) values, so an attacker who knows those attributes
cannot narrow a person to fewer than k candidates.

Strategy (global recoding, explainable on purpose):

1. Measure equivalence-class sizes over the QIs.
2. While violations remain, apply the next rung of the configured
   generalization ladder to the whole column (ward -> sub-county,
   occupation -> category, numeric banding, wider age bands).
3. Suppress (drop) records still in classes smaller than k, failing the run
   if suppression would exceed ``max_suppression_rate``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd

from dataanonymizator.generalization.age import EN_DASH, widen_age_band


class KAnonymityError(RuntimeError):
    """Raised when the dataset cannot reach k without excessive suppression."""


@dataclass
class LadderStepReport:
    """What one generalization rung changed."""

    description: str
    field: str
    violating_before: int
    violating_after: int


@dataclass
class KAnonymityReport:
    """Before/after evidence for the k-anonymity stage."""

    k: int
    quasi_identifiers: list[str]
    records_before: int
    records_after: int
    violating_records_before: int
    suppressed_records: int
    min_group_size_before: int
    min_group_size_after: int
    max_reid_probability_before: float
    max_reid_probability_after: float
    suppression_rate: float
    steps: list[LadderStepReport] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class KAnonymizer:
    """Enforces k-anonymity per the ``k_anonymity`` section of the rules."""

    def __init__(
        self,
        k: int,
        quasi_identifiers: list[str],
        generalization_ladder: list[dict[str, Any]] | None = None,
        mappings: dict[str, dict[str, str]] | None = None,
        max_suppression_rate: float = 0.15,
    ) -> None:
        if k < 1:
            raise ValueError("k must be >= 1")
        self.k = k
        self.quasi_identifiers = quasi_identifiers
        self.ladder = generalization_ladder or []
        self.mappings = mappings or {}
        self.max_suppression_rate = max_suppression_rate

    # -- measurement ----------------------------------------------------------

    def group_sizes(self, df: pd.DataFrame) -> pd.Series:
        """Equivalence-class size for each record (over the QIs)."""
        return df.groupby(self.quasi_identifiers, dropna=False)[
            self.quasi_identifiers[0]
        ].transform("size")

    def violating_count(self, df: pd.DataFrame) -> int:
        return int((self.group_sizes(df) < self.k).sum())

    # -- ladder actions ---------------------------------------------------------

    def _apply_step(self, df: pd.DataFrame, step: dict[str, Any]) -> tuple[pd.DataFrame, str]:
        column = step["field"]
        action = step["action"]
        if action == "replace_with":
            source = step["source"]
            df[column] = df[source]
            return df, f"replaced '{column}' with coarser '{source}'"
        if action == "map_with":
            mapping_name = step["dictionary"]
            mapping = self.mappings.get(mapping_name)
            if mapping is None:
                raise ValueError(f"no mapping named {mapping_name!r} was provided")
            df[column] = df[column].map(mapping).fillna("Other")
            return df, f"mapped '{column}' to broad categories ({mapping_name})"
        if action == "collapse":
            # Generalization to the root of the hierarchy: the attribute stops
            # distinguishing anyone (equivalent to removing it as a QI).
            df[column] = str(step.get("value", "Any"))
            return df, f"collapsed '{column}' to a single value"
        if action == "band":
            width = int(step["width"])
            numeric = pd.to_numeric(df[column], errors="coerce")
            lower = (numeric // width) * width
            df[column] = lower.map(
                lambda lo: "unknown" if pd.isna(lo) else f"{int(lo)}{EN_DASH}{int(lo) + width - 1}"
            )
            return df, f"banded '{column}' into width-{width} ranges"
        if action == "widen_band":
            width = int(step["width"])
            df[column] = df[column].map(lambda band: widen_age_band(str(band), width=width))
            return df, f"widened '{column}' bands to width {width}"
        raise ValueError(f"unknown ladder action: {action!r}")

    # -- main entry point ---------------------------------------------------------

    def apply(self, df: pd.DataFrame) -> tuple[pd.DataFrame, KAnonymityReport]:
        """Return the k-anonymous dataframe and the before/after report."""
        missing = [qi for qi in self.quasi_identifiers if qi not in df.columns]
        if missing:
            raise KAnonymityError(f"quasi-identifiers missing from dataset: {missing}")

        working = df.copy()
        sizes_before = self.group_sizes(working)
        records_before = len(working)
        violating_before = int((sizes_before < self.k).sum())
        min_before = int(sizes_before.min()) if records_before else 0

        # Stop climbing once the remaining violators fit inside the
        # suppression budget: suppressing a few outliers costs less utility
        # than generalizing every record another level.
        suppression_budget = int(self.max_suppression_rate * records_before)
        steps: list[LadderStepReport] = []
        for step in self.ladder:
            currently_violating = self.violating_count(working)
            if currently_violating <= suppression_budget:
                break
            working, description = self._apply_step(working, step)
            steps.append(
                LadderStepReport(
                    description=description,
                    field=step["field"],
                    violating_before=currently_violating,
                    violating_after=self.violating_count(working),
                )
            )

        final_sizes = self.group_sizes(working)
        suppressed = int((final_sizes < self.k).sum())
        suppression_rate = suppressed / records_before if records_before else 0.0
        if suppression_rate > self.max_suppression_rate:
            raise KAnonymityError(
                f"k={self.k} would suppress {suppression_rate:.1%} of records "
                f"(limit {self.max_suppression_rate:.1%}); widen the generalization "
                "ladder or lower k."
            )
        working = working[final_sizes >= self.k].reset_index(drop=True)

        sizes_after = self.group_sizes(working) if len(working) else pd.Series(dtype=int)
        min_after = int(sizes_after.min()) if len(working) else 0
        report = KAnonymityReport(
            k=self.k,
            quasi_identifiers=list(self.quasi_identifiers),
            records_before=records_before,
            records_after=len(working),
            violating_records_before=violating_before,
            suppressed_records=suppressed,
            min_group_size_before=min_before,
            min_group_size_after=min_after,
            max_reid_probability_before=(1.0 / min_before) if min_before else 1.0,
            max_reid_probability_after=(1.0 / min_after) if min_after else 0.0,
            suppression_rate=suppression_rate,
            steps=steps,
        )
        return working, report
