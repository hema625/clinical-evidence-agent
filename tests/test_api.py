"""API scaffold tests.

Scope for M0 is deliberately narrow: the app imports and serves without any secret set,
and /health reports config trouble instead of 500-ing.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.api import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health_reports_ok_and_config_fingerprint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["config_fingerprint"]


def test_health_degrades_instead_of_crashing_on_bad_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = tmp_path / "models.yaml"
    broken.write_text("roles: {}\n")
    monkeypatch.setenv("CONFIG_PATH", str(broken))

    response = TestClient(create_app()).get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert "models.yaml" in body["detail"]


def test_ui_serves_the_medical_disclaimer(client: TestClient) -> None:
    """The disclaimer is a product requirement, so it gets a test, not just a comment."""
    body = client.get("/").text
    assert "Not medical advice" in body
