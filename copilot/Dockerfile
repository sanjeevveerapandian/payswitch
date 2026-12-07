# The copilot image: Python 3.12 slim, dependencies installed by uv from the lock file, run as non-root.
# Build context: copilot/ (docker compose builds it as the "copilot" service).
FROM python:3.12-slim

# uv, copied from its official image at an exact version (no curl | sh).
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first, on their own layer: reused until pyproject.toml or uv.lock change.
# --frozen: install exactly what uv.lock says (fail if it is out of date); --no-dev: no pytest/ruff.
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project

COPY app ./app

# A fixed unprivileged user, like the Java images.
RUN groupadd --system --gid 10001 copilot && useradd --system --uid 10001 --gid copilot --no-create-home copilot
USER copilot

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8090
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8090/health', timeout=2)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090", "--no-access-log"]
