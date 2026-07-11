from __future__ import annotations

from pathlib import Path

import pytest

from dataanonymizator.config import AnonymizationRules, ConfigError, Settings


class TestSettings:
    def test_placeholder_salt_refused(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("HASH_SALT", "change-me-to-a-long-random-value")
        with pytest.raises(ConfigError, match="HASH_SALT"):
            Settings.from_env()

    def test_placeholder_salt_allowed_when_explicit(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("HASH_SALT", "")
        settings = Settings.from_env(allow_insecure_salt=True)
        assert settings.hash_salt == ""

    def test_env_values_respected(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("HASH_SALT", "a-proper-salt")
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/x.db")
        monkeypatch.setenv("LINKAGE_STORE_PATH", str(tmp_path / "link.json"))
        settings = Settings.from_env()
        assert settings.database_url.endswith("x.db")
        assert settings.linkage_store_path == tmp_path / "link.json"


class TestAnonymizationRules:
    def test_loads_default_policy_with_hash(self) -> None:
        rules = AnonymizationRules.load()
        assert rules.fields["phone_number"]["technique"] == "mask_phone"
        assert len(rules.policy_hash) == 64
        assert rules.k_anonymity["k"] >= 2

    def test_policy_hash_tracks_content(self, tmp_path: Path) -> None:
        source = AnonymizationRules.load()
        copy_path = tmp_path / "rules.yaml"
        copy_path.write_bytes(source.source_path.read_bytes())
        assert AnonymizationRules.load(copy_path).policy_hash == source.policy_hash
        copy_path.write_text(copy_path.read_text() + "\n# tweak\n")
        assert AnonymizationRules.load(copy_path).policy_hash != source.policy_hash

    def test_missing_section_rejected(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.yaml"
        bad.write_text("version: 1\nfields: {}\n")
        with pytest.raises(ConfigError, match="missing section"):
            AnonymizationRules.load(bad)
