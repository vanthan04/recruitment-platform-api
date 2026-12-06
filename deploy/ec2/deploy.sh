#!/usr/bin/env bash
# Runs on the EC2 host (CI calls it through SSM Run Command, or run it by hand):
#
#   sudo /opt/recruitment-api/deploy.sh <ecr-image-uri>:<tag>
#
# Pulls the image, restarts only the API container, waits for it to be healthy
# and keeps the previous image tag in .last-image for a manual rollback:
#
#   sudo /opt/recruitment-api/deploy.sh "$(cat /opt/recruitment-api/.last-image)"
set -euo pipefail

IMAGE="${1:?usage: deploy.sh <image-uri>:<tag>}"
APP_DIR="${APP_DIR:-/opt/recruitment-api}"
HEALTH_TIMEOUT_SECONDS="${HEALTH_TIMEOUT_SECONDS:-120}"

cd "$APP_DIR"

# ECR login with the instance role (no stored AWS keys on the host).
REGISTRY="${IMAGE%%/*}"
REGION="$(echo "$REGISTRY" | cut -d. -f4)"
aws ecr get-login-password --region "$REGION" \
  | docker login --username AWS --password-stdin "$REGISTRY"

if [ -f .current-image ]; then
  cp .current-image .last-image
fi

export API_IMAGE="$IMAGE"
docker compose pull api
docker compose up -d --remove-orphans

echo "Waiting for the API to become healthy..."
deadline=$(( $(date +%s) + HEALTH_TIMEOUT_SECONDS ))
while true; do
  container="$(docker compose ps -q api)"
  status="$(docker inspect --format '{{.State.Health.Status}}' "$container" 2>/dev/null || echo starting)"
  if [ "$status" = "healthy" ]; then
    break
  fi
  if [ "$(date +%s)" -ge "$deadline" ]; then
    echo "API did not become healthy within ${HEALTH_TIMEOUT_SECONDS}s (status: $status)." >&2
    docker compose logs --tail 100 api >&2
    exit 1
  fi
  sleep 5
done

echo "$IMAGE" > .current-image
docker image prune -f >/dev/null
echo "Deployed $IMAGE"
