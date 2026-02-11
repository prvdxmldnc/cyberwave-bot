#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="cyberwave"
TARGET_REF="${1:-}"

if [[ -z "${TARGET_REF}" ]]; then
  echo "Usage: $0 <commit-hash-or-tag>" >&2
  exit 1
fi

if [[ ! -f "docker-compose.yml" || ! -d ".git" ]]; then
  echo "[ERROR] Run this script from repository root." >&2
  exit 1
fi

if [[ ! -f ".env" ]]; then
  echo "[ERROR] Missing .env file. Create it from .env.example before rollback." >&2
  exit 1
fi

echo "[INFO] Fetching git refs..."
git fetch --all --tags --prune

if ! git rev-parse --verify --quiet "${TARGET_REF}^{commit}" >/dev/null; then
  echo "[ERROR] Target ref not found: ${TARGET_REF}" >&2
  exit 1
fi

CURRENT_REF="$(git rev-parse --abbrev-ref HEAD || true)"
CURRENT_SHA="$(git rev-parse --short HEAD)"
TARGET_SHA="$(git rev-parse --short "${TARGET_REF}^{commit}")"

if [[ -n "$(git status --porcelain)" ]]; then
  echo "[ERROR] Working tree is dirty. Commit/stash changes before rollback." >&2
  exit 1
fi

echo "[INFO] Checking out ${TARGET_REF} (${TARGET_SHA}) in detached HEAD mode..."
git checkout --detach "${TARGET_REF}"

echo "[INFO] Building and starting containers for rollback target..."
docker compose -p "${PROJECT_NAME}" up -d --build

echo "[INFO] Applying forward-only migrations at rollback target..."
docker compose -p "${PROJECT_NAME}" run --rm web alembic upgrade head

echo "[WARN] Automatic database downgrade is intentionally NOT performed."
echo "[WARN] If schema is newer than this revision, rollback compatibility depends on app code."

echo "[OK] Rollback deploy completed to ${TARGET_SHA}."
echo "[INFO] To return to previous branch/commit (${CURRENT_REF} @ ${CURRENT_SHA}):"
echo "       git checkout ${CURRENT_REF}"
echo "       ./deploy.sh"

echo "[INFO] Current containers:"
docker compose -p "${PROJECT_NAME}" ps
