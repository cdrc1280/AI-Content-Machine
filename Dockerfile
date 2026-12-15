FROM node:22-slim AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-inter curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1000 app && mkdir /data /music && chown app:app /data
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
USER app
RUN curl -fsSL https://claude.ai/install.sh | bash
ENV PATH="/app/.venv/bin:/home/app/.local/bin:$PATH" PYTHONUNBUFFERED=1 DISABLE_AUTOUPDATER=1 HF_HUB_DISABLE_TELEMETRY=1 \
    ACM_DATA_DIR=/data ACM_MUSIC_DIR=/music ACM_AGENTS_DIR=/agents ACM_STATIC_DIR=/app/static
COPY agents /agents
COPY backend/app ./app

# Runs the tests with the same FFmpeg the app uses: docker build --target test .
FROM backend AS test
USER root
RUN uv sync --frozen
COPY backend/tests ./tests
RUN pytest -q -p no:cacheprovider

FROM backend AS app
COPY --from=frontend /src/dist ./static
EXPOSE 8765
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765"]
