"""Typed access to `config/models.yaml` and to environment secrets.

Two separate concerns, deliberately kept apart:

* :class:`AppConfig` — *tunables* that are committed to the repo (models, limits,
  retrieval knobs, pricing). Anything an experiment might vary lives here so that a
  change is a reviewable, zero-logic diff and the file hash can identify an eval run.
* :class:`Settings` — *secrets and deployment wiring* read from the environment. Never
  committed, never logged.

Both are validated eagerly and cached. Loud failure is the design goal: a config typo
must stop the process with a message naming the file, not degrade quietly into an
experiment measured on the wrong model.
"""

from __future__ import annotations

import hashlib
import os
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "models.yaml"


class ConfigError(RuntimeError):
    """Raised when the model registry is missing, malformed, or internally inconsistent.

    Its message always names the offending file so the fix is obvious from the traceback
    alone — the operator should never have to grep the codebase to find where a value
    came from.
    """


class AgentRole(StrEnum):
    """Every role that may issue an LLM call.

    The enum is the contract between code and config: `config/models.yaml` must define a
    block for each member, checked at load time rather than at first call, so a missing
    role fails at startup instead of ten minutes into a run.
    """

    SUPERVISOR = "supervisor"
    PLANNER = "planner"
    RETRIEVER_QUERY = "retriever_query"
    ANALYST = "analyst"
    CRITIC = "critic"
    SYNTHESIZER = "synthesizer"


class _Strict(BaseModel):
    """Base for config models: unknown keys are errors, not silently ignored.

    A typo'd key (`temperture: 0.9`) would otherwise leave the default in place and look
    like the config was applied.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, protected_namespaces=())


class Defaults(_Strict):
    provider: str
    temperature: float = Field(ge=0.0, le=2.0)
    max_tokens: int = Field(gt=0)


class RoleConfig(_Strict):
    """Resolved model settings for one agent role."""

    model: str
    temperature: float = Field(ge=0.0, le=2.0)
    max_tokens: int = Field(gt=0)


class EmbeddingConfig(_Strict):
    model: str
    dimensions: int = Field(gt=0)


class LimitsConfig(_Strict):
    max_iterations: int = Field(gt=0)
    max_critic_revisions: int = Field(ge=0)
    run_timeout_s: int = Field(gt=0)


class RetrievalConfig(_Strict):
    pubmed_max_results: int = Field(gt=0)
    vector_top_k: int = Field(gt=0)
    max_chunks_total: int = Field(gt=0)
    chunk_size_tokens: int = Field(gt=0)
    chunk_overlap_tokens: int = Field(ge=0)

    @model_validator(mode="after")
    def _overlap_fits_in_chunk(self) -> RetrievalConfig:
        if self.chunk_overlap_tokens >= self.chunk_size_tokens:
            raise ValueError("chunk_overlap_tokens must be smaller than chunk_size_tokens")
        return self


class SandboxConfig(_Strict):
    timeout_s: int = Field(gt=0)
    memory_limit_mb: int = Field(gt=0)
    network: bool


class ModelPrice(_Strict):
    input_per_1m_usd: float = Field(ge=0.0)
    output_per_1m_usd: float = Field(ge=0.0)


class AppConfig(_Strict):
    """The whole committed tunable surface, validated as one object."""

    defaults: Defaults
    roles: dict[AgentRole, RoleConfig]
    embeddings: EmbeddingConfig
    limits: LimitsConfig
    retrieval: RetrievalConfig
    sandbox: SandboxConfig
    pricing: dict[str, ModelPrice]

    # Provenance, not content: lets a run record exactly which config produced it.
    source_path: Path
    fingerprint: str

    @model_validator(mode="after")
    def _every_role_and_price_present(self) -> AppConfig:
        missing_roles = sorted(r.value for r in AgentRole if r not in self.roles)
        if missing_roles:
            raise ValueError(f"no config block for role(s): {', '.join(missing_roles)}")

        # Cost reporting is part of the frozen result contract, so an unpriced model is a
        # config error rather than a $0.00 line item nobody notices.
        named = {rc.model for rc in self.roles.values()} | {self.embeddings.model}
        unpriced = sorted(named - set(self.pricing))
        if unpriced:
            raise ValueError(f"no pricing entry for model(s): {', '.join(unpriced)}")
        return self

    def role(self, role: AgentRole | str) -> RoleConfig:
        """Return the model settings for `role`, failing loudly on an unknown role."""
        try:
            key = AgentRole(role)
        except ValueError as exc:
            known = ", ".join(r.value for r in AgentRole)
            raise ConfigError(f"unknown agent role {role!r}; known roles: {known}") from exc
        return self.roles[key]

    def price(self, model: str) -> ModelPrice:
        """Return the price card for `model`.

        Unknown models raise rather than defaulting to zero: an under-reported cost is
        worse than a failed run, because it is invisible.
        """
        try:
            return self.pricing[model]
        except KeyError as exc:
            raise ConfigError(
                f"model {model!r} has no pricing entry in {self.source_path}; "
                "add one (input_per_1m_usd / output_per_1m_usd) before using it"
            ) from exc


def load_config(path: Path | str | None = None) -> AppConfig:
    """Read, validate, and fingerprint the model registry. Uncached — see `get_config`."""
    config_path = Path(path) if path is not None else _configured_path()
    try:
        raw_bytes = config_path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"cannot read model config at {config_path}: {exc}") from exc

    try:
        data: Any = yaml.safe_load(raw_bytes)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{config_path} is not valid YAML: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"{config_path} must contain a YAML mapping at the top level")

    data["source_path"] = config_path
    data["fingerprint"] = hashlib.sha256(raw_bytes).hexdigest()[:12]

    try:
        return AppConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(f"invalid model config in {config_path}:\n{exc}") from exc


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Process-wide cached config. Call `get_config.cache_clear()` in tests."""
    return load_config()


def _configured_path() -> Path:
    """Resolve CONFIG_PATH at call time so tests can point at a fixture registry."""
    raw = os.environ.get("CONFIG_PATH")
    if not raw:
        return DEFAULT_CONFIG_PATH
    candidate = Path(raw)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


class Settings(BaseSettings):
    """Environment-provided secrets and deployment wiring.

    Secrets are optional at import time and required at *use* time: importing the app
    (as CI and `pytest` do) must never depend on a populated `.env`.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=(),
    )

    openai_api_key: str = ""
    ncbi_api_key: str = ""
    database_url: str = "postgresql://clinical:clinical@localhost:5433/clinical"

    environment: str = "dev"
    log_level: str = "INFO"
    log_json: bool = False

    @property
    def is_prod(self) -> bool:
        return self.environment.lower() in {"prod", "production"}

    def require_openai_api_key(self) -> str:
        if not self.openai_api_key:
            raise ConfigError("OPENAI_API_KEY is not set; copy .env.example to .env and fill it in")
        return self.openai_api_key


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide cached settings. Call `get_settings.cache_clear()` in tests."""
    return Settings()
