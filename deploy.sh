#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="cyberwave"
DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"

if [[ ! -f "docker-compose.yml" || ! -d ".git" ]]; then
  echo "[ERROR] Run this script from the repository root (docker-compose.yml and .git must exist)." >&2
  exit 1
fi

if [[ ! -f ".env" ]]; then
  echo "[ERROR] Missing .env file. Create it from .env.example before deploy:" >&2
  echo "        cp .env.example .env" >&2
  exit 1
fi

echo "[INFO] Fetching git refs..."
git fetch --all --tags --prune

if git show-ref --verify --quiet "refs/heads/${DEPLOY_BRANCH}"; then
  echo "[INFO] Switching to local branch ${DEPLOY_BRANCH}"
  git checkout "${DEPLOY_BRANCH}"
else
  echo "[INFO] Creating local branch ${DEPLOY_BRANCH} tracking origin/${DEPLOY_BRANCH}"
  git checkout -b "${DEPLOY_BRANCH}" "origin/${DEPLOY_BRANCH}"
fi

echo "[INFO] Pulling latest changes (ff-only)..."
git pull --ff-only origin "${DEPLOY_BRANCH}"

echo "[INFO] Building and starting containers..."
docker compose -p "${PROJECT_NAME}" up -d --build

echo "[INFO] Running database migrations via web container..."
docker compose -p "${PROJECT_NAME}" run --rm web alembic upgrade head

echo "[INFO] Waiting for containers to be running..."
for attempt in $(seq 1 60); do
  not_running=0
  while IFS= read -r cid; do
    [[ -z "${cid}" ]] && continue
    state="$(docker inspect -f '{{.State.Status}}' "${cid}")"
    if [[ "${state}" != "running" ]]; then
      not_running=1
      break
    fi
  done < <(docker compose -p "${PROJECT_NAME}" ps -q)

  if [[ ${not_running} -eq 0 ]]; then
    break
  fi

  if [[ ${attempt} -eq 60 ]]; then
    echo "[ERROR] Containers are not in running state after timeout." >&2
    docker compose -p "${PROJECT_NAME}" ps
    exit 1
  fi

  sleep 2
done

echo "[INFO] Waiting for web health endpoint..."
for attempt in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:8080/health" >/dev/null; then
    break
  fi

  if [[ ${attempt} -eq 60 ]]; then
    echo "[ERROR] Web health check failed after timeout: http://127.0.0.1:8080/health" >&2
    docker compose -p "${PROJECT_NAME}" ps
    exit 1
  fi

  sleep 2
done

COMMIT_SHA="$(git rev-parse --short HEAD)"
echo "[OK] Deploy completed"
echo "[INFO] Commit: ${COMMIT_SHA}"
echo "[INFO] Containers:"
docker compose -p "${PROJECT_NAME}" ps

echo "[INFO] Logs:"
echo "       docker compose -p ${PROJECT_NAME} logs -f"
