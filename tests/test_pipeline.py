from __future__ import annotations

import dataclasses
import os
import stat
from pathlib import Path

import pandas as pd
import pytest

from dataanonymizator.config import AnonymizationRules, Settings
from dataanonymizator.pipeline import (
    AnonymizationPipeline,
    PipelineError,
    ValidationStage,
)
from dataanonymizator.utils.audit import AuditLogger


def make_pipeline(
    settings: Settings, rules: AnonymizationRules, tmp_path: Path, k: int = 3
) -> AnonymizationPipeline:
    ka = dict(rules.k_anonymity, k=k, max_suppression_rate=0.5)
    return AnonymizationPipeline(
        settings=settings,
        rules=dataclasses.replace(rules, k_anonymity=ka),
        output_dir=tmp_path / "out",
        audit=AuditLogger(tmp_path / "audit.log"),
    )


class TestPipelineEndToEnd:
    def test_full_run_produces_clean_exports(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        pipeline = make_pipeline(settings, rules, tmp_path)
        result = pipeline.run(raw_frame.copy())

        out = tmp_path / "out"
        for name in (
            "research_dataset.csv",
            "research_dataset.json",
            "research_dataset.db",
            "risk_report.md",
            "risk_report.json",
        ):
            assert (out / name).exists(), name

        df = result.dataframe
        # direct identifiers gone
        for column in (
            "full_name",
            "national_id",
            "phone_number",
            "narrative",
            "settlement",
            "street",
            "chama_name",
            "participant_id",
            "id",
        ):
            assert column not in df.columns, column
        # pseudonyms + derived columns present
        assert df["participant_pseudonym"].str.match(r"Participant_\d{5}").all()
        assert df["national_id_hash"].str.len().eq(64).all()
        assert df["phone_masked"].str.contains(r"\*").all()

    def test_no_seeded_pii_leaks(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        pipeline = make_pipeline(settings, rules, tmp_path)
        pipeline.run(raw_frame.copy())
        exported = (tmp_path / "out" / "research_dataset.csv").read_text()
        for _, row in raw_frame.iterrows():
            assert row["full_name"] not in exported
            assert row["phone_number"] not in exported
            assert row["national_id"] not in exported

    def test_outputs_are_read_only(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        make_pipeline(settings, rules, tmp_path).run(raw_frame.copy())
        mode = (tmp_path / "out" / "research_dataset.csv").stat().st_mode
        assert not mode & stat.S_IWUSR
        assert mode & stat.S_IRUSR

    def test_rerun_replaces_read_only_outputs(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        pipeline = make_pipeline(settings, rules, tmp_path)
        pipeline.run(raw_frame.copy())
        pipeline.run(raw_frame.copy())  # must not fail on chmod 444 files

    def test_audit_trail_written_without_pii(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        make_pipeline(settings, rules, tmp_path).run(raw_frame.copy())
        audit_text = (tmp_path / "audit.log").read_text()
        assert '"stage": "pipeline"' in audit_text
        assert '"event": "exported"' in audit_text
        for value in raw_frame["phone_number"].tolist() + raw_frame["national_id"].tolist():
            assert value not in audit_text

    def test_k_guarantee_in_output(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        pipeline = make_pipeline(settings, rules, tmp_path, k=3)
        result = pipeline.run(raw_frame.copy())
        qis = result.stats["k_anonymity"]["quasi_identifiers"]
        sizes = result.dataframe.groupby(qis).size()
        assert int(sizes.min()) >= 3

    def test_loads_from_database(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from seed import seed_database  # database/seed.py (conftest adds path)

        monkeypatch.setitem(os.environ, "HASH_SALT", "salt-for-seed-test")
        seed_database(count=500, rng_seed=7, database_url=settings.database_url)
        pipeline = make_pipeline(settings, rules, tmp_path, k=5)
        result = pipeline.run()
        assert result.stats["validation"]["records"] == 500
        assert len(result.dataframe) > 300  # most records survive
        assert result.stats["k_anonymity"]["min_group_size_after"] >= 5


class TestValidationStage:
    def test_missing_columns_fail(self, settings: Settings, rules: AnonymizationRules) -> None:
        from dataanonymizator.pipeline import PipelineContext

        ctx = PipelineContext(settings=settings, rules=rules, audit=AuditLogger())
        with pytest.raises(PipelineError, match="missing required columns"):
            ValidationStage().run(pd.DataFrame({"age": [1]}), ctx)

    def test_duplicate_participant_ids_fail(
        self,
        settings: Settings,
        rules: AnonymizationRules,
        raw_frame: pd.DataFrame,
        tmp_path: Path,
    ) -> None:
        from dataanonymizator.pipeline import PipelineContext

        bad = raw_frame.copy()
        bad.loc[1, "participant_id"] = bad.loc[0, "participant_id"]
        ctx = PipelineContext(settings=settings, rules=rules, audit=AuditLogger(tmp_path / "a.log"))
        with pytest.raises(PipelineError, match="duplicate"):
            ValidationStage().run(bad, ctx)
