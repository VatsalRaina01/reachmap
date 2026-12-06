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
docker compose up -d --build
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:7860/api/health; then
    echo ""
    python3 backend/scripts/check_hosted_health.py http://127.0.0.1:7860 \
      --expect-commit "$REACHMAP_GIT_SHA" \
      --expect-embedding-mode "all-MiniLM-L6-v2" \
      --verify-rank
    exit 0
  fi
  sleep 2
done
echo "Health check failed after 60s" >&2
exit 1
