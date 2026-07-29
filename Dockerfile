# Reference runtime is 3.12 — the local floor in pyproject.toml is lower only so the
# suite can run on a stock developer interpreter.
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependency layer first: source edits then rebuild in seconds instead of re-resolving
# the whole dependency tree.
COPY pyproject.toml README.md ./
RUN mkdir -p agent ingestion \
    && touch agent/__init__.py ingestion/__init__.py \
    && pip install --no-cache-dir .

COPY agent/ ./agent/
COPY ingestion/ ./ingestion/
COPY config/ ./config/
COPY ui/ ./ui/
RUN pip install --no-cache-dir --no-deps .

# Non-root: the analyst sandbox runs untrusted, model-authored code in this container.
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "agent.api:app", "--host", "0.0.0.0", "--port", "8000"]
