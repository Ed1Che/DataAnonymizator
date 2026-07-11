from __future__ import annotations

from pathlib import Path

import pytest

from dataanonymizator import cli
from dataanonymizator.config import Settings


@pytest.fixture()
def isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point every path-ish knob at a temp directory."""
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'raw.db'}")
    monkeypatch.setenv("HASH_SALT", "cli-test-salt")
    monkeypatch.setenv("LINKAGE_STORE_PATH", str(tmp_path / "linkage.json"))
    monkeypatch.setattr(cli, "OUTPUT_DIR", tmp_path / "out")
    monkeypatch.setattr(cli, "EXAMPLES_DIR", tmp_path / "examples")
    return tmp_path


class TestParser:
    def test_requires_a_command(self) -> None:
        with pytest.raises(SystemExit):
            cli.build_parser().parse_args([])

    def test_run_accepts_k_override(self) -> None:
        args = cli.build_parser().parse_args(["run", "--k", "10"])
        assert args.k == 10


class TestCommands:
    def test_report_before_any_run_fails_cleanly(self, isolated_env: Path) -> None:
        assert cli.main(["report"]) == 1

    def test_examples_before_any_run_fails_cleanly(self, isolated_env: Path) -> None:
        from seed import seed_database

        settings = Settings.from_env(allow_insecure_salt=True)
        seed_database(count=500, rng_seed=3, database_url=settings.database_url)
        assert cli.main(["examples"]) == 1

    def test_seed_run_examples_report_flow(
        self,
        isolated_env: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from dataanonymizator import pipeline as pipeline_module

        monkeypatch.setattr(pipeline_module, "OUTPUT_DIR", isolated_env / "out")
        assert cli.main(["seed", "--count", "500", "--seed", "5"]) == 0
        assert cli.main(["run", "--k", "3", "--output", str(isolated_env / "out")]) == 0
        assert cli.main(["examples", "--rows", "5"]) == 0
        assert cli.main(["report"]) == 0

        out = capsys.readouterr().out
        assert "Seeded 500" in out
        assert "k=3" in out
        assert "Anonymization & Re-identification Risk Report" in out
        assert (isolated_env / "examples" / "before.csv").exists()
        assert (isolated_env / "examples" / "after.csv").exists()
