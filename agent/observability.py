"""structlog configuration and the small helpers every node/LLM call logs through.

Observability is a first-class deliverable here, not an afterthought: the whole point of
a supervisor graph is being able to answer "why did it route there, and what did it
cost?" after the fact. So the shape of a log line is fixed in one place rather than left
to each node.

Rendering differs by environment on purpose — JSON in prod (machine-parseable, ships to
a log aggregator), coloured console in dev (human-parseable while iterating).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import structlog

from agent.config import Settings, get_settings

_configured = False


def configure_logging(settings: Settings | None = None, *, force: bool = False) -> None:
    """Install the processor chain once per process (idempotent)."""
    global _configured
    if _configured and not force:
        return

    settings = settings or get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(format="%(message)s", level=level)

    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if (settings.log_json or settings.is_prod)
        else structlog.dev.ConsoleRenderer()
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _configured = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound logger, configuring logging lazily on first use."""
    configure_logging()
    return structlog.get_logger(name)


def bind_run(run_id: str, **extra: Any) -> None:
    """Bind `run_id` to the current context so every downstream line carries it.

    Uses contextvars rather than threading a logger through call signatures: nodes stay
    thin, and a line emitted deep inside a tool is still attributable to its run.
    """
    structlog.contextvars.bind_contextvars(run_id=run_id, **extra)


def clear_run_context() -> None:
    structlog.contextvars.clear_contextvars()


@contextmanager
def log_span(logger: structlog.stdlib.BoundLogger, event: str, **fields: Any) -> Iterator[dict]:
    """Log entry/exit around a unit of work, always emitting a `latency_ms`.

    Yields a mutable dict the caller can enrich (token counts, result sizes) before the
    exit line is written. Failures are logged and re-raised — a span never swallows.
    """
    extra: dict[str, Any] = {}
    logger.info(f"{event}.start", **fields)
    started = time.perf_counter()
    try:
        yield extra
    except Exception as exc:
        logger.error(
            f"{event}.error",
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
            error=type(exc).__name__,
            error_message=str(exc),
            **fields,
            **extra,
        )
        raise
    else:
        logger.info(
            f"{event}.end",
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
            **fields,
            **extra,
        )
