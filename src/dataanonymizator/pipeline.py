"""End-to-end anonymization pipeline.

    raw DB -> validate -> detect PII -> pseudonymize -> mask -> redact text
           -> generalize -> k-anonymity -> risk assessment -> export

Each stage is a small class with one job; the ``PipelineContext`` carries
configuration, the audit trail, and accumulated statistics between stages.
Stages never see the filesystem except Ingest/Export, and nothing after
pseudonymization has access to direct identifiers.
"""

from __future__ import annotations

import json
import re
import sqlite3
import stat
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import pandas as pd
from sqlalchemy import create_engine

from dataanonymizator.config import AnonymizationRules, Settings
from dataanonymizator.generalization import (
    age_band,
    bucket_amount,
    generalize_date,
)
from dataanonymizator.kanonymity import KAnonymizer
from dataanonymizator.masking import mask_phone
from dataanonymizator.pseudonymization import Pseudonymizer, hash_identifier
from dataanonymizator.reporting import write_reports
from dataanonymizator.text_processing import TextRedactor
from dataanonymizator.utils.audit import AuditLogger
from dataanonymizator.utils.dictionaries import (
    load_education_groups,
    load_occupation_categories,
)
from dataanonymizator.utils.logging_utils import get_logger
from dataanonymizator.utils.paths import OUTPUT_DIR, ensure_data_dirs

logger = get_logger(__name__)

REQUIRED_COLUMNS = [
    "participant_id",
    "full_name",
    "age",
    "phone_number",
    "national_id",
    "county",
    "sub_county",
    "ward",
    "settlement",
    "street",
    "occupation",
    "monthly_income",
    "household_size",
    "education",
    "marital_status",
    "savings_balance",
    "debt_balance",
    "loan_amount",
    "health_expenses",
    "chama_name",
    "chama_contribution",
    "children_count",
    "narrative",
    "collection_date",
]

_PHONE_SHAPE = re.compile(r"^(?:\+?254|0)[17]\d{8}$")


class PipelineError(RuntimeError):
    """Raised when a stage cannot guarantee its privacy contract."""


@dataclass
class PipelineContext:
    """Configuration, audit trail, and cross-stage state for one run."""

    settings: Settings
    rules: AnonymizationRules
    audit: AuditLogger
    stats: dict[str, Any] = field(default_factory=dict)
    known_pii_values: set[str] = field(default_factory=set)
    output_dir: Path = OUTPUT_DIR


class PipelineStage(Protocol):
    name: str

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame: ...


# --------------------------------------------------------------------------
# Stages
# --------------------------------------------------------------------------


class ValidationStage:
    """Structural validation: fail fast rather than anonymize garbage."""

    name = "validation"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        # The storage-layer surrogate key would let an insider join output
        # rows back to raw rows by position; it never leaves this stage.
        df = df.drop(columns=["id"], errors="ignore")
        issues: list[str] = []
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise PipelineError(f"raw dataset is missing required columns: {missing}")
        if df["participant_id"].duplicated().any():
            issues.append("duplicate participant_id values found")
        bad_ages = int(((df["age"] < 10) | (df["age"] > 110)).sum())
        if bad_ages:
            issues.append(f"{bad_ages} records with implausible age")
        for column in ("full_name", "national_id", "narrative"):
            empties = int(df[column].isna().sum())
            if empties:
                issues.append(f"{empties} empty values in {column}")
        try:
            pd.to_datetime(df["collection_date"])
        except (ValueError, TypeError) as exc:
            raise PipelineError(f"collection_date is not parseable: {exc}") from exc

        if issues:
            raise PipelineError("validation failed: " + "; ".join(issues))
        ctx.stats["validation"] = {"records": len(df), "issues": issues}
        ctx.audit.log(self.name, "validated", records=len(df), issue_count=len(issues))
        return df


class PIIDetectionStage:
    """Inventory the PII we are about to remove (and remember it for the
    final leak check — values are held in memory only, never persisted)."""

    name = "pii_detection"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        structured = {
            "full_name": int(df["full_name"].notna().sum()),
            "phone_number": int(
                df["phone_number"]
                .astype(str)
                .str.replace(r"[\s\-]", "", regex=True)
                .str.match(_PHONE_SHAPE.pattern)
                .sum()
            ),
            "national_id": int(df["national_id"].notna().sum()),
            "street": int(df["street"].notna().sum()),
            "settlement": int(df["settlement"].notna().sum()),
            "chama_name": int(df["chama_name"].notna().sum()),
        }
        ctx.known_pii_values.update(df["full_name"].astype(str))
        ctx.known_pii_values.update(df["phone_number"].astype(str))
        ctx.known_pii_values.update(df["national_id"].astype(str))
        ctx.stats["pii_detection"] = {"structured": structured}
        ctx.audit.log(self.name, "detected", field_counts=structured)
        return df


class PseudonymizationStage:
    """Names/IDs out, pseudonyms and salted hashes in."""

    name = "pseudonymization"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        pseudonymizer = Pseudonymizer(ctx.settings.linkage_store_path)
        salt = ctx.settings.hash_salt
        df = df.copy()
        df.insert(
            0,
            "participant_pseudonym",
            df["participant_id"].astype(str).map(pseudonymizer.pseudonym_for),
        )
        df["national_id_hash"] = (
            df["national_id"].astype(str).map(lambda v: hash_identifier(v, salt))
        )
        df = df.drop(columns=["participant_id", "full_name", "national_id"])
        pseudonymizer.save()
        ctx.stats.setdefault("transformations", {})["pseudonymized"] = ["participant_id"]
        ctx.stats["transformations"]["hashed"] = ["national_id"]
        ctx.stats["transformations"]["dropped"] = ["full_name"]
        ctx.stats["hash_count"] = int(df["national_id_hash"].ne("").sum())
        ctx.audit.log(
            self.name,
            "pseudonymized",
            pseudonyms=len(pseudonymizer),
            hashes=ctx.stats["hash_count"],
        )
        return df


class MaskingStage:
    name = "masking"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        rule = ctx.rules.fields.get("phone_number", {})
        df = df.copy()
        df["phone_masked"] = (
            df["phone_number"]
            .astype(str)
            .map(
                lambda v: mask_phone(
                    v,
                    keep_prefix=int(rule.get("keep_prefix", 4)),
                    keep_suffix=int(rule.get("keep_suffix", 2)),
                )
            )
        )
        df = df.drop(columns=["phone_number"])
        ctx.stats["transformations"]["masked"] = ["phone_number"]
        ctx.audit.log(self.name, "masked", phones=len(df))
        return df


class TextRedactionStage:
    name = "text_redaction"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        redactor = TextRedactor(ctx.rules.text_redaction)
        df = df.copy()
        by_label: dict[str, int] = {}
        redacted_texts: list[str] = []
        narratives_redacted = 0
        total = 0
        for narrative in df["narrative"].astype(str):
            result = redactor.redact(narrative)
            redacted_texts.append(result.text)
            if result.total_redactions:
                narratives_redacted += 1
                total += result.total_redactions
                for label, count in result.counts.items():
                    by_label[label] = by_label.get(label, 0) + count
        df["narrative_redacted"] = redacted_texts
        df = df.drop(columns=["narrative"])
        ctx.stats["redaction"] = {
            "narratives_processed": len(df),
            "narratives_redacted": narratives_redacted,
            "total_redactions": total,
            "by_label": by_label,
        }
        ctx.stats["pii_detection"]["narrative_entities"] = by_label
        ctx.stats["transformations"]["redacted"] = ["narrative"]
        ctx.audit.log(self.name, "redacted", narratives=narratives_redacted, entities=total)
        return df


class GeneralizationStage:
    """Applies the field policy: age bands, currency buckets, date coarsening,
    and dropping small-area location columns."""

    name = "generalization"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        df = df.copy()
        transforms = ctx.stats["transformations"]
        bucketed: list[str] = []
        dropped: list[str] = list(transforms.get("dropped", []))

        for column, rule in ctx.rules.fields.items():
            technique = rule.get("technique")
            if column not in df.columns:
                continue
            if technique == "generalize_age":
                width = int(rule.get("band_width", 5))
                df["age_band"] = df[column].map(lambda a, w=width: age_band(int(a), width=w))
                df = df.drop(columns=[column])
            elif technique == "bucket_currency":
                size = int(rule.get("bucket_size", 1000))
                df[f"{column}_bracket"] = df[column].map(
                    lambda v, s=size: bucket_amount(v, bucket_size=s)
                )
                df = df.drop(columns=[column])
                bucketed.append(column)
            elif technique == "generalize_date":
                granularity = str(rule.get("granularity", "month"))
                df["collection_period"] = df[column].map(
                    lambda v, g=granularity: generalize_date(v, granularity=g)
                )
                df = df.drop(columns=[column])
            elif technique == "drop":
                df = df.drop(columns=[column])
                dropped.append(column)

        transforms["bucketed"] = bucketed
        transforms["dropped"] = dropped
        transforms["generalized"] = ["age", "collection_date"]
        ctx.audit.log(self.name, "generalized", buckets=len(bucketed), drops=len(dropped))
        return df


class KAnonymityStage:
    name = "k_anonymity"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        ka_rules = ctx.rules.k_anonymity
        anonymizer = KAnonymizer(
            k=int(ka_rules["k"]),
            quasi_identifiers=list(ka_rules["quasi_identifiers"]),
            generalization_ladder=list(ka_rules.get("generalization_ladder", [])),
            mappings={
                "occupation_categories": load_occupation_categories(),
                "education_groups": load_education_groups(),
            },
            max_suppression_rate=float(ka_rules.get("max_suppression_rate", 0.15)),
        )
        df, report = anonymizer.apply(df)
        ctx.stats["k_anonymity"] = report.to_dict()
        ctx.audit.log(
            self.name,
            "enforced",
            k=report.k,
            suppressed=report.suppressed_records,
            records_after=report.records_after,
            ladder_steps=len(report.steps),
        )
        return df


class RiskAssessmentStage:
    """Defense in depth: re-measure group sizes and scan the outgoing data
    for any direct identifier captured at ingestion."""

    name = "risk_assessment"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        min_group = int(ctx.stats["k_anonymity"]["min_group_size_after"])
        k = int(ctx.stats["k_anonymity"]["k"])
        if len(df) and min_group < k:
            raise PipelineError(f"residual risk too high: smallest group {min_group} < k={k}")
        advisory_floor = int(ctx.rules.risk.get("min_group_size", 2))
        advisory_notes: list[str] = []
        if len(df) and min_group < advisory_floor:
            advisory_notes.append(
                f"Smallest group ({min_group}) is below the recommended floor of "
                f"{advisory_floor}; consider a higher k for public release."
            )

        serialized = df.to_csv(index=False)
        leaks = [value for value in ctx.known_pii_values if value and value in serialized]
        if leaks:
            raise PipelineError(
                f"leak check failed: {len(leaks)} direct identifier value(s) survived "
                "anonymization — output withheld"
            )
        ctx.stats["residual_risk"] = {
            "direct_identifier_leaks": 0,
            "smallest_group_size": min_group,
            "notes": [
                f"Leak scan checked {len(ctx.known_pii_values)} known direct-identifier "
                "values against the final dataset: none present.",
                *advisory_notes,
            ],
        }
        ctx.audit.log(self.name, "assessed", leaks=0, smallest_group=min_group)
        return df


class ExportStage:
    """Write the research dataset (CSV/JSON/SQLite) read-only, plus reports."""

    name = "export"

    def run(self, df: pd.DataFrame, ctx: PipelineContext) -> pd.DataFrame:
        out = ctx.output_dir
        out.mkdir(parents=True, exist_ok=True)
        csv_path = out / "research_dataset.csv"
        json_path = out / "research_dataset.json"
        sqlite_path = out / "research_dataset.db"

        for path in (csv_path, json_path, sqlite_path):
            if path.exists():
                path.chmod(stat.S_IWUSR | stat.S_IRUSR)  # make replaceable
                path.unlink()

        df.to_csv(csv_path, index=False)
        json_path.write_text(
            json.dumps(df.to_dict(orient="records"), indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        conn = sqlite3.connect(sqlite_path)
        try:
            df.to_sql("participants_anonymized", conn, index=False)
        finally:
            conn.close()

        ctx.stats["exports"] = [str(csv_path), str(json_path), str(sqlite_path)]
        report_md, report_json = write_reports(ctx.stats, out)

        read_only = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH
        for path in (csv_path, json_path, sqlite_path):
            path.chmod(read_only)

        ctx.audit.log(
            self.name,
            "exported",
            records=len(df),
            files=[p.name for p in (csv_path, json_path, sqlite_path, report_md, report_json)],
        )
        return df


# --------------------------------------------------------------------------
# Orchestrator
# --------------------------------------------------------------------------

DEFAULT_STAGES: list[PipelineStage] = [
    ValidationStage(),
    PIIDetectionStage(),
    PseudonymizationStage(),
    MaskingStage(),
    TextRedactionStage(),
    GeneralizationStage(),
    KAnonymityStage(),
    RiskAssessmentStage(),
    ExportStage(),
]


@dataclass
class PipelineResult:
    dataframe: pd.DataFrame
    stats: dict[str, Any]
    run_id: str


class AnonymizationPipeline:
    """Runs the configured stages over the raw participant table."""

    def __init__(
        self,
        settings: Settings | None = None,
        rules: AnonymizationRules | None = None,
        stages: list[PipelineStage] | None = None,
        output_dir: Path | None = None,
        audit: AuditLogger | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.rules = rules or AnonymizationRules.load()
        self.stages = stages if stages is not None else DEFAULT_STAGES
        self.output_dir = output_dir or OUTPUT_DIR
        self.audit = audit or AuditLogger()

    def load_raw(self) -> pd.DataFrame:
        engine = create_engine(self.settings.database_url)
        try:
            return pd.read_sql_table("participants_raw", engine)
        finally:
            engine.dispose()

    def run(self, df: pd.DataFrame | None = None) -> PipelineResult:
        ensure_data_dirs()
        ctx = PipelineContext(
            settings=self.settings,
            rules=self.rules,
            audit=self.audit,
            output_dir=self.output_dir,
        )
        ctx.stats["run_id"] = self.audit.run_id
        ctx.stats["timestamp"] = datetime.now(UTC).isoformat()
        ctx.stats["policy_hash"] = self.rules.policy_hash
        self.audit.log("pipeline", "started", policy_hash=self.rules.policy_hash)

        frame = df if df is not None else self.load_raw()
        for stage in self.stages:
            logger.info("stage %-16s in : %d records", stage.name, len(frame))
            frame = stage.run(frame, ctx)
            logger.info("stage %-16s out: %d records", stage.name, len(frame))

        self.audit.log("pipeline", "finished", records=len(frame))
        return PipelineResult(dataframe=frame, stats=ctx.stats, run_id=self.audit.run_id)
