#!/usr/bin/env bash
# Applies the Prisma migrations and the RBAC seed, which stay in the NestJS repo
# (the schema's source of truth). The API image has no Prisma, so this runs a
# throwaway Node container against a checkout of recruitment-platform-be, with
# the same .env (Prisma and the API read the same DATABASE_URL).
#
#   sudo /opt/recruitment-api/migrate.sh /opt/recruitment-platform-be
#
# Run it before deploying code that needs a new migration. Both steps are
# idempotent (migrate deploy skips applied migrations; the seed upserts).
set -euo pipefail

BE_DIR="${1:?usage: migrate.sh <path-to-recruitment-platform-be checkout>}"
APP_DIR="${APP_DIR:-/opt/recruitment-api}"

if [ ! -f "$BE_DIR/prisma/schema.prisma" ]; then
  echo "$BE_DIR is not a recruitment-platform-be checkout" >&2
  exit 1
fi

docker run --rm \
  --env-file "$APP_DIR/.env" \
  -v "$BE_DIR":/src \
  -w /src \
  node:24-alpine \
  sh -c "npm ci --no-audit --no-fund && npx prisma generate && npx prisma migrate deploy && npm run db:seed"
