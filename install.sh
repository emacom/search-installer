#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

HEALTH_TIMEOUT=120

fail() {
    echo "ERROR: $1" >&2
    exit 1
}

generate_value() {
    if [ "$1" = "DOMAIN" ]; then
        echo ""
    elif [ "$1" = "INSTANCE_ID" ]; then
        cat /proc/sys/kernel/random/uuid
    elif [ "$1" = "PANEL_PASSWORD" ]; then
        head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n'
    else
        head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'
    fi
}

command -v docker >/dev/null || fail "docker is not installed"
docker compose version >/dev/null 2>&1 || fail "docker compose v2 is not installed"

env_value() {
    grep "^$1=" .env | cut -d= -f2
}

meili() {
    docker compose exec -T meilisearch curl -fsS -H "Authorization: Bearer $(env_value MEILI_MASTER_KEY)" "$@"
}

backup() {
    local dir file task status dump
    dir="$(mktemp -d)"
    file="backups/search-$(date +%Y%m%d-%H%M%S).tar.gz"
    mkdir -p -m 700 backups
    cp .env "$dir/"
    if [ -f license/license.json ]; then cp license/license.json "$dir/"; fi
    docker compose exec -T postgres pg_dump -U search search > "$dir/postgres.sql" || fail "postgres dump failed"
    task="$(meili -X POST http://localhost:7700/dumps | grep -o '"taskUid":[0-9]*' | cut -d: -f2)"
    while :; do
        status="$(meili "http://localhost:7700/tasks/${task}")"
        case "$status" in
            *'"status":"succeeded"'*) break ;;
            *'"status":"failed"'*) fail "meilisearch dump failed: ${status}" ;;
        esac
        sleep 2
    done
    dump="$(echo "$status" | grep -o '"dumpUid":"[^"]*"' | cut -d'"' -f4)"
    docker compose cp "meilisearch:/meili_data/dumps/${dump}.dump" "$dir/meili.dump" >/dev/null 2>&1
    docker compose exec -T meilisearch rm -f "/meili_data/dumps/${dump}.dump"
    (umask 077 && tar -czf "$file" -C "$dir" .)
    rm -rf "$dir"
    echo "Backup: ${file} ($(du -h "$file" | cut -f1))"
}

restore_data() {
    local dir="$1" name="search-meili-restore-$$"
    docker compose up -d --wait postgres
    docker compose exec -T postgres psql -U search -d postgres -v ON_ERROR_STOP=1 -q \
        -c "ALTER USER search PASSWORD '$(env_value POSTGRES_PASSWORD)'" \
        -c "DROP DATABASE IF EXISTS search WITH (FORCE)" \
        -c "CREATE DATABASE search OWNER search" || fail "postgres reset failed"
    docker compose exec -T postgres psql -U search -d search -v ON_ERROR_STOP=1 -q < "$dir/postgres.sql" >/dev/null \
        || fail "postgres restore failed"
    docker compose stop meilisearch
    docker compose run --rm --no-deps -v "$dir:/restore:ro" --entrypoint sh meilisearch \
        -c 'rm -rf /meili_data/* && cp /restore/meili.dump /meili_data/import.dump'
    docker compose run -d --no-deps --name "$name" -e MEILI_IMPORT_DUMP=/meili_data/import.dump meilisearch >/dev/null
    for _ in $(seq 900); do
        docker exec "$name" curl -fsS http://localhost:7700/health >/dev/null 2>&1 && break
        [ "$(docker inspect -f '{{.State.Running}}' "$name")" = "true" ] || { docker logs --tail 20 "$name"; fail "meilisearch restore failed"; }
        sleep 2
    done
    docker rm -f "$name" >/dev/null
    docker compose run --rm --no-deps --entrypoint rm meilisearch -f /meili_data/import.dump
    rm -rf "$dir"
    echo "Restored postgres and meilisearch"
}

version=""
restore_dir=""
case "${1:-}" in
    backup)
        backup
        exit 0
        ;;
    restore)
        [ -f "${2:-}" ] || fail "usage: ./install.sh restore <backup.tar.gz>"
        restore_dir="$(mktemp -d)"
        tar -xzf "$2" -C "$restore_dir"
        for f in .env postgres.sql meili.dump; do
            [ -f "$restore_dir/$f" ] || fail "$2 has no $f"
        done
        docker compose down --remove-orphans
        cp "$restore_dir/.env" .env
        if [ -f "$restore_dir/license.json" ]; then cp "$restore_dir/license.json" license/license.json; fi
        ;;
    *)
        version="${1:-}"
        ;;
esac

touch .env
while IFS='=' read -r key value; do
    [ -z "$key" ] && continue
    grep -q "^${key}=" .env && continue
    [ -z "$value" ] && value="$(generate_value "$key")"
    echo "${key}=${value}" >> .env
    echo "Added ${key} to .env"
done < .env.example

if [ -n "$restore_dir" ]; then restore_data "$restore_dir"; fi

as_number() {
    echo "$1" | tr -d '-'
}

tag_date() {
    local date
    date="$(git for-each-ref --format='%(taggerdate:short)' "refs/tags/$1")"
    [ -n "$date" ] || date="$(git log -1 --format=%cs "$1")"
    echo "$date"
}

last_allowed_tag() {
    local until="$1" tag
    for tag in $(git tag -l 'v*.*.*' --sort=-v:refname); do
        if [ "$(as_number "$(tag_date "$tag")")" -le "$(as_number "$until")" ]; then
            echo "$tag"
            return
        fi
    done
}

select_version() {
    local tag="${1:-}" until allowed
    git rev-parse --git-dir >/dev/null 2>&1 || fail "install.sh must run in a clone of the installer repository"
    if [ -n "$tag" ]; then
        git rev-parse -q --verify "refs/tags/${tag}" >/dev/null || fail "release ${tag} not found; run git pull"
    else
        tag="$(git tag --merged HEAD -l 'v*.*.*' --sort=-v:refname | head -n 1)"
        [ -n "$tag" ] || fail "no release tag found; run git pull"
    fi
    until=""
    [ -f license/license.json ] && until="$(sed -n 's/.*"updates_until": *"\([0-9-]*\)".*/\1/p' license/license.json)"
    if [ -n "$until" ] && [ "$(as_number "$(tag_date "$tag")")" -gt "$(as_number "$until")" ]; then
        allowed="$(last_allowed_tag "$until")"
        fail "license updates ended on ${until}; release ${tag} is from $(tag_date "$tag").${allowed:+ Install ${allowed}: ./install.sh ${allowed}}"
    fi
    sed -i "s/^VERSION=.*/VERSION=${tag}/" .env
    echo "Version: ${tag}"
}

[ "$(env_value REGISTRY)" = "local" ] || select_version "$version"

docker compose run --rm gateway migrate || fail "database migration failed"
docker compose up -d --remove-orphans

for service in gateway panel; do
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

if [ -n "$(env_value DOMAIN)" ]; then
    echo "Panel: https://$(env_value DOMAIN)/panel"
    echo "API: https://$(env_value DOMAIN)/api/search"
else
    echo "Panel: http://$(env_value HTTP_BIND)/panel"
    echo "API: http://$(env_value HTTP_BIND)/api/search"
fi
echo "Login: $(grep '^PANEL_USER=' .env | cut -d= -f2)"
echo "Password: $(grep '^PANEL_PASSWORD=' .env | cut -d= -f2)"
