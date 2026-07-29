"""Shared test fixtures — and the guardrail that keeps the suite hermetic.

The single most important property of this suite is that it needs no secrets and no
network. That is a security property (CI never holds an API key) and a determinism one
(a flaky gate gets ignored, and an ignored gate is no gate). Rather than trusting every
future test to mock its I/O, the block is enforced here at the socket layer: a test that
forgets to mock fails loudly with a pointer to the rule.
"""

from __future__ import annotations

import socket
from collections.abc import Iterator
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# Loopback stays open: Postgres/SQLite integration tests and TestClient talk to it, and
# it is never an external dependency.
_ALLOWED_HOSTS = {"127.0.0.1", "::1", "localhost", ""}


class NetworkAccessDenied(RuntimeError):
    """Raised when a test tries to open an outbound connection."""


def _denied(address: object) -> NetworkAccessDenied:
    return NetworkAccessDenied(
        f"outbound network access to {address!r} is blocked in tests. "
        "Mock the client (see agent/tools/llm.py) or use a recorded fixture in "
        "tests/fixtures/ — the suite must run with no secrets and no network."
    )


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    real_connect = socket.socket.connect
    real_create_connection = socket.create_connection

    def guarded_connect(self: socket.socket, address, *args, **kwargs):  # type: ignore[no-untyped-def]
        if isinstance(address, tuple) and str(address[0]) in _ALLOWED_HOSTS:
            return real_connect(self, address, *args, **kwargs)
        if isinstance(address, (str, bytes)):  # AF_UNIX — local by definition
            return real_connect(self, address, *args, **kwargs)
        raise _denied(address)

    def guarded_create_connection(address, *args, **kwargs):  # type: ignore[no-untyped-def]
        if isinstance(address, tuple) and str(address[0]) in _ALLOWED_HOSTS:
            return real_create_connection(address, *args, **kwargs)
        raise _denied(address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)
    yield


@pytest.fixture(autouse=True)
def _clean_config_cache() -> Iterator[None]:
    """Drop the process-wide config/settings caches around every test.

    Both loaders are `lru_cache`d for production; without this, one test's CONFIG_PATH
    override would leak into the next and make failures order-dependent.
    """
    from agent.config import get_config, get_settings

    get_config.cache_clear()
    get_settings.cache_clear()
    yield
    get_config.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES
