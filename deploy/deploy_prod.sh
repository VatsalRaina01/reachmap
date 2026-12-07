#!/usr/bin/env bash
# Production / Docker Compose launcher that always stamps REACHMAP_GIT_SHA from HEAD.
set -euo pipefail

SHORT_SHA=$(git rev-parse --short HEAD)
if [ -z "$SHORT_SHA" ]; then
  echo "Failed to resolve git SHA" >&2
  exit 1
fi

export REACHMAP_GIT_SHA="$SHORT_SHA"
echo "Deploying ReachMap with REACHMAP_GIT_SHA=${REACHMAP_GIT_SHA}"
docker compose down --remove-orphans >/dev/null 2>&1 || true

# On 20 GB EBS hosts, reclaim previous runtime image space before unpacking a fresh image
AVAIL_KB=$(df -k --output=avail / | tail -1 | tr -d '[:space:]')
if [ "${AVAIL_KB:-0}" -lt 7340032 ]; then
  echo "Free disk < 7 GB (${AVAIL_KB} KB); pruning unused images before build..."
  docker rmi reachmap-reachmap:latest >/dev/null 2>&1 || true
  docker image prune -af >/dev/null 2>&1 || true
fi
AVAIL_KB2=$(df -k --output=avail / | tail -1 | tr -d '[:space:]')
if [ "${AVAIL_KB2:-0}" -lt 6291456 ]; then
  echo "Free disk still < 6 GB (${AVAIL_KB2} KB); pruning BuildKit cache..."
  docker builder prune -af >/dev/null 2>&1 || true
fi

docker compose up -d --build
docker image prune -f >/dev/null 2>&1 || true
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:7860/api/health; then
    echo ""
    python3 backend/scripts/check_hosted_health.py http://127.0.0.1:7860 \
      --expect-commit "$REACHMAP_GIT_SHA" \
      --expect-embedding-mode "all-MiniLM-L6-v2" \
      --verify-rank

    PUBLIC_URL="${REACHMAP_PUBLIC_URL:-https://vatsal-reachmap.13-205-173-135.sslip.io}"
    echo "Verifying public HTTPS endpoint ${PUBLIC_URL} ..."
    for j in $(seq 1 15); do
      if python3 backend/scripts/check_hosted_health.py "$PUBLIC_URL" \
        --expect-commit "$REACHMAP_GIT_SHA" \
        --expect-embedding-mode "all-MiniLM-L6-v2" \
        --verify-rank \
        --verify-live-oss; then
        exit 0
      fi
      sleep 2
    done
    echo "Public HTTPS health check failed for ${PUBLIC_URL} after deploy!" >&2
    exit 1
  fi
  sleep 2
done
echo "Health check failed after 60s" >&2
exit 1
