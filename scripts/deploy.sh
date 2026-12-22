#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

git pull --ff-only
docker compose -f docker-compose.prod.yml up --build --detach --remove-orphans
docker image prune --force
