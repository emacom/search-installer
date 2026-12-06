#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

HEALTH_TIMEOUT=120

fail() {
    echo "ERROR: $1" >&2
    exit 1
}

generate_value() {
    if [ "$1" = "INSTANCE_ID" ]; then
        cat /proc/sys/kernel/random/uuid
    else
        head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'
    fi
}

command -v docker >/dev/null || fail "docker is not installed"
docker compose version >/dev/null 2>&1 || fail "docker compose v2 is not installed"

touch .env
while IFS='=' read -r key value; do
    [ -z "$key" ] && continue
    grep -q "^${key}=" .env && continue
    [ -z "$value" ] && value="$(generate_value "$key")"
    echo "${key}=${value}" >> .env
    echo "Added ${key} to .env"
done < .env.example

docker compose run --rm gateway migrate || fail "database migration failed"
docker compose up -d

for _ in $(seq "$HEALTH_TIMEOUT"); do
    if [ "$(docker compose ps --format '{{.Health}}' gateway)" = "healthy" ]; then
        echo "gateway: healthy"
        exit 0
    fi
    sleep 1
done

docker compose logs --tail 20 gateway
fail "gateway not healthy after ${HEALTH_TIMEOUT}s"
