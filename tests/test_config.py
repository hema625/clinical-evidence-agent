"""Tests for the model registry loader.

These exist because config is the project's single point of silent failure: a bad value
here does not crash, it produces a *plausible but wrong* run. Each test pins one loud
failure the loader is supposed to raise.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from agent.config import (
    AgentRole,
    ConfigError,
    Settings,
    get_config,
    load_config,
)

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "models.yaml"


def _valid_raw() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text())


def _write(tmp_path: Path, raw: dict) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(yaml.safe_dump(raw))
    return path


def test_committed_config_loads_and_covers_every_role() -> None:
    cfg = load_config(CONFIG_PATH)
    for role in AgentRole:
        assert cfg.role(role).model, f"{role} has no model configured"
        assert cfg.role(role).max_tokens > 0


def test_limits_match_the_spec() -> None:
    cfg = load_config(CONFIG_PATH)
    assert cfg.limits.max_iterations == 12
    assert cfg.limits.max_critic_revisions == 2


def test_fingerprint_is_content_addressed(tmp_path: Path) -> None:
    raw = _valid_raw()
    first = load_config(_write(tmp_path, raw))
    raw["limits"]["max_iterations"] = 7
    second = load_config(_write(tmp_path, raw))
    assert first.fingerprint != second.fingerprint


def test_unknown_role_fails_loudly() -> None:
    cfg = load_config(CONFIG_PATH)
    with pytest.raises(ConfigError, match="unknown agent role"):
        cfg.role("librarian")


def test_missing_role_block_is_rejected(tmp_path: Path) -> None:
    raw = _valid_raw()
    del raw["roles"]["critic"]
    with pytest.raises(ConfigError, match="critic"):
        load_config(_write(tmp_path, raw))


def test_model_without_pricing_is_rejected(tmp_path: Path) -> None:
    """An unpriced model would report cost_usd too low — invisible, so fail at load."""
    raw = _valid_raw()
    raw["roles"]["planner"]["model"] = "some-unpriced-model"
    with pytest.raises(ConfigError, match="pricing"):
        load_config(_write(tmp_path, raw))


def test_unknown_key_is_rejected(tmp_path: Path) -> None:
    """A typo'd key must not silently leave the default in place."""
    raw = _valid_raw()
    raw["roles"]["planner"]["temperture"] = 0.9
    with pytest.raises(ConfigError, match="temperture"):
        load_config(_write(tmp_path, raw))


def test_chunk_overlap_must_be_smaller_than_chunk(tmp_path: Path) -> None:
    raw = _valid_raw()
    raw["retrieval"]["chunk_overlap_tokens"] = raw["retrieval"]["chunk_size_tokens"]
    with pytest.raises(ConfigError, match="chunk_overlap_tokens"):
        load_config(_write(tmp_path, raw))


def test_missing_file_names_the_path(tmp_path: Path) -> None:
    missing = tmp_path / "nope.yaml"
    with pytest.raises(ConfigError, match=str(missing)):
        load_config(missing)


def test_config_path_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    raw = _valid_raw()
    raw["limits"]["max_iterations"] = 3
    monkeypatch.setenv("CONFIG_PATH", str(_write(tmp_path, raw)))
    assert get_config().limits.max_iterations == 3


def test_price_lookup_rejects_unknown_model() -> None:
    cfg = load_config(CONFIG_PATH)
    with pytest.raises(ConfigError, match="pricing entry"):
        cfg.price("gpt-not-a-model")


def test_settings_defer_secret_requirement_to_use_time() -> None:
    """Importing the app must never require a populated .env — CI has no secrets."""
    settings = Settings(_env_file=None, openai_api_key="")
    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        settings.require_openai_api_key()
    assert Settings(_env_file=None, openai_api_key="sk-test").require_openai_api_key() == "sk-test"
