# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/index.html web/tsconfig.json web/vite.config.ts ./
COPY web/src ./src
RUN npm run build

FROM python:3.13-slim-bookworm
WORKDIR /app

# The OpenCV wheels link to GL and GLib on Linux.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PYTHON_DOWNLOADS=never \
    PORT=8080

COPY pyproject.toml uv.lock ./
RUN --mount=from=ghcr.io/astral-sh/uv:0.13.1,source=/uv,target=/usr/local/bin/uv \
    uv sync --locked --no-dev --no-install-project --no-cache

COPY sudoku_checker ./sudoku_checker
COPY --from=frontend /build/dist ./web/dist

USER 10001:10001
RUN python -c "from sudoku_checker.digits import model; from sudoku_checker.main import app; model()"

EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn sudoku_checker.main:app --host 0.0.0.0 --port \"$PORT\""]
