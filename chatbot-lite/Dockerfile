# FAQ retrieval service. Entrypoint serves the HTTP API with uvicorn on :8000.
#
# Dependencies are managed with uv from pyproject.toml + uv.lock (NOT pip /
# requirements.txt), so the image matches the locked local environment. Only the
# base deps are installed (`--no-dev`).
FROM python:3.11-slim AS deps

# Install uv via pip rather than `COPY --from=ghcr.io/astral-sh/uv` — avoids the
# multi-arch image-store export bug under Colima (see message_classifier/Dockerfile).
RUN pip install --no-cache-dir uv

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_NATIVE_TLS=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Third-party dependencies only: this layer depends on pyproject.toml + uv.lock, not on the app code, so
# editing code never re-downloads the packages.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# --- embedding-pull: the only stage that downloads the embedding model. `task vendor.embedding` runs it once and
# exports the files into ./vendor/embedding-models; the `base` stage copies them from there.
FROM deps AS embedding-pull
COPY faq_retrieval/ ./faq_retrieval/
ENV FAQ_MODEL_DIR=/app/models
RUN python -c "from faq_retrieval.embeddings import download_model; download_model()"

FROM scratch AS embedding-export
COPY --from=embedding-pull /app/models /embedding-models

# --- base: deps + app code + the vendored embedding model (no network needed) ------
FROM deps AS base
# README.md is referenced by pyproject's `readme`, so it must be present to install the project itself.
COPY README.md ./
COPY faq_retrieval/ ./faq_retrieval/
RUN uv sync --frozen --no-dev
ENV FAQ_MODEL_DIR=/app/models
COPY vendor/embedding-models/ /app/models/

# --- db: build the SQLite vector DB from every hotel in hotel_source/ -------------
FROM base AS db
COPY hotel_source/ ./hotel_source/
ENV FAQ_DB_PATH=/app/faq.db
RUN python -m faq_retrieval.pipeline

# --- test: dev deps + tests; `task test` builds and runs this ---------------------
FROM base AS test
RUN uv sync --frozen --extra dev
COPY hotel_source/ ./hotel_source/
COPY conftest.py ./
COPY tests/ ./tests/
CMD ["pytest", "-q"]

# --- final image (default target): the API + Ollama, with the DB baked in --------
# Ollama and the LLM come from the base image built by `task base.build` (see Dockerfile.base); the app
# (venv, code, embedding model) is copied in from the `base` stage above.
FROM faq_retrieval-ollama:latest AS final

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    FAQ_MODEL_DIR=/app/models \
    FAQ_DB_PATH=/app/faq.db
WORKDIR /app
COPY --from=base /app /app
COPY --from=db /app/faq.db /app/faq.db
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
# Strip CRLF (Windows checkouts) so the `#!/bin/sh` shebang resolves, and make sure the script is executable.
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod +x /app/docker-entrypoint.sh
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
