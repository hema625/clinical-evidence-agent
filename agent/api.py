"""FastAPI application.

M0 scaffold: `GET /health` plus the static trace viewer. The endpoint exists this early
so that "the app still starts" is a mechanically checkable milestone gate — and so the
container has a real health probe for compose/Fly from day one.

`POST /query` (SSE), `GET /runs/{run_id}`, and `POST /runs/{run_id}/resume` land in M2
and M5; the result contract for those is frozen in README.md.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent import __version__
from agent.config import ConfigError, get_config, get_settings
from agent.observability import configure_logging, get_logger

UI_DIR = Path(__file__).resolve().parent.parent / "ui"

log = get_logger(__name__)


class HealthResponse(BaseModel):
    """Health payload.

    Reports the config fingerprint rather than just "ok": in a deployed environment the
    most common silent failure is running against a stale or unexpected model registry,
    and this makes that visible without shell access.
    """

    status: str
    version: str
    environment: str
    config_fingerprint: str | None = None
    detail: str | None = None


def create_app() -> FastAPI:
    """Build the app.

    A factory (not a module-level singleton) so tests can construct isolated instances
    with different settings; `app` below is the uvicorn entry point.
    """
    configure_logging()
    settings = get_settings()

    application = FastAPI(
        title="Clinical Evidence Research Assistant",
        version=__version__,
        description=(
            "Multi-agent, citation-grounded clinical evidence summaries. "
            "Research tool only — NOT medical advice."
        ),
    )

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Liveness + config sanity.

        Config problems are reported as a degraded status rather than a 500 so an
        operator polling /health learns *what* is wrong instead of just that it is down.
        """
        try:
            cfg = get_config()
        except ConfigError as exc:
            log.error("health.config_invalid", error=str(exc))
            return HealthResponse(
                status="degraded",
                version=__version__,
                environment=settings.environment,
                detail=str(exc),
            )
        return HealthResponse(
            status="ok",
            version=__version__,
            environment=settings.environment,
            config_fingerprint=cfg.fingerprint,
        )

    if UI_DIR.is_dir():
        application.mount("/static", StaticFiles(directory=UI_DIR), name="static")

        @application.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(UI_DIR / "index.html")

    return application


app = create_app()
