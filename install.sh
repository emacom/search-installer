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

touch .env
while IFS='=' read -r key value; do
    [ -z "$key" ] && continue
    grep -q "^${key}=" .env && continue
    [ -z "$value" ] && value="$(generate_value "$key")"
    echo "${key}=${value}" >> .env
    echo "Added ${key} to .env"
done < .env.example

env_value() {
    grep "^$1=" .env | cut -d= -f2
}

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

[ "$(env_value REGISTRY)" = "local" ] || select_version "${1:-}"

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
