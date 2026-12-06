# Stage 1: Reproducible React + Vite build
FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Build Python virtualenv & pre-cache open-source embedding model
FROM python:3.11-slim AS backend-build
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends build-essential && \
    python -m venv /opt/venv && \
    rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch && \
    pip install --no-cache-dir -r backend/requirements.txt && \
    python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Stage 3: Minimal unprivileged runtime (no build tools, non-root user)
FROM python:3.11-slim
WORKDIR /app
ARG REACHMAP_GIT_SHA=unknown

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    HF_HOME=/app/.cache/huggingface \
    REACHMAP_DB_PATH=/app/runtime/reachmap.db \
    REACHMAP_PUBLIC_DEMO_MODE=1 \
    REACHMAP_GIT_SHA=${REACHMAP_GIT_SHA} \
    PORT=7860

RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser && \
    mkdir -p /app/runtime && chown -R appuser:appgroup /app/runtime

COPY --from=backend-build /opt/venv /opt/venv
COPY --from=backend-build /app/.cache/huggingface /app/.cache/huggingface
COPY --chown=appuser:appgroup data/ ./data/
COPY --chown=appuser:appgroup backend/ ./backend/
COPY --from=frontend-build --chown=appuser:appgroup /app/frontend/dist ./frontend/dist

USER appuser
EXPOSE 7860

CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
