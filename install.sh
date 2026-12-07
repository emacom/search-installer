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
    elif [ "$1" = "PANEL_PASSWORD" ]; then
        head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n'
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

for service in gateway panel-web; do
    healthy=0
    for _ in $(seq "$HEALTH_TIMEOUT"); do
        if [ "$(docker compose ps --format '{{.Health}}' "$service")" = "healthy" ]; then
            healthy=1
            break
        fi
        sleep 1
    done
    if [ "$healthy" -eq 0 ]; then
        docker compose logs --tail 20 "$service"
        fail "$service not healthy after ${HEALTH_TIMEOUT}s"
    fi
    echo "$service: healthy"
done

echo "Panel: http://127.0.0.1:$(grep '^PANEL_PORT=' .env | cut -d= -f2)/panel"
echo "Login: $(grep '^PANEL_USER=' .env | cut -d= -f2)"
echo "Password: $(grep '^PANEL_PASSWORD=' .env | cut -d= -f2)"
