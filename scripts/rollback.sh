#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="cyberwave"
TARGET_REF="${1:-}"
[[ -z "${TARGET_REF}" ]] && { echo "Usage: $0 <commit-or-tag>"; exit 1; }
[[ ! -f ".env" ]] && { echo "Missing .env"; exit 1; }

git fetch --all --tags --prune
git rev-parse --verify --quiet "${TARGET_REF}^{commit}" >/dev/null || { echo "Unknown ref"; exit 1; }
[[ -n "$(git status --porcelain)" ]] && { echo "Working tree dirty"; exit 1; }

CURRENT_REF="$(git rev-parse --abbrev-ref HEAD || true)"
git checkout --detach "${TARGET_REF}"
docker compose -p "${PROJECT_NAME}" up -d --build
docker compose -p "${PROJECT_NAME}" run --rm bot alembic upgrade head

echo "[WARN] DB downgrade is not automatic."
echo "Return: git checkout ${CURRENT_REF} && ./deploy.sh"
