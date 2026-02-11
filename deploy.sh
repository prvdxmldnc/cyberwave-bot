#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="cyberwave"
DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"

if [[ ! -f "docker-compose.yml" || ! -d ".git" ]]; then
  echo "[ERROR] Run this script from repository root." >&2
  exit 1
fi

if [[ ! -f ".env" ]]; then
  echo "[ERROR] Missing .env file. Create it from .env.example" >&2
  exit 1
fi

git fetch --all --tags --prune
if git show-ref --verify --quiet "refs/heads/${DEPLOY_BRANCH}"; then
  git checkout "${DEPLOY_BRANCH}"
else
  git checkout -b "${DEPLOY_BRANCH}" "origin/${DEPLOY_BRANCH}"
fi
git pull --ff-only origin "${DEPLOY_BRANCH}"

docker compose -p "${PROJECT_NAME}" up -d --build
docker compose -p "${PROJECT_NAME}" run --rm bot alembic upgrade head

for attempt in $(seq 1 60); do
  all_running=1
  while IFS= read -r cid; do
    [[ -z "${cid}" ]] && continue
    state="$(docker inspect -f '{{.State.Status}}' "${cid}")"
    if [[ "${state}" != "running" ]]; then
      all_running=0
      break
    fi
  done < <(docker compose -p "${PROJECT_NAME}" ps -q)
  [[ ${all_running} -eq 1 ]] && break
  [[ ${attempt} -eq 60 ]] && { echo "[ERROR] containers not running"; exit 1; }
  sleep 2
done

echo "[OK] Deploy commit: $(git rev-parse --short HEAD)"
docker compose -p "${PROJECT_NAME}" ps
echo "Logs: docker compose -p ${PROJECT_NAME} logs -f"
