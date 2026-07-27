#!/bin/sh
# Dispatch ról obrazu `search-core` — jeden interfejs uruchomienia dla compose,
# gołego Dockera i k8s:
#
#     docker run search-core gateway            # publiczne API /search + /admin
#     docker run search-core embed              # tekst -> wektor (model w RAM)
#     docker run search-core worker             # konsument kolejki ingestu (Faza 3)
#     docker run search-core sh                 # powłoka do diagnostyki
#
# Argumenty po nazwie roli są przekazywane dalej, np.:
#     docker run search-core gateway --workers 2
set -eu

if [ "$#" -gt 0 ]; then
    ROLE="$1"
    shift
else
    ROLE="gateway"
fi

# Port jest jednakowy dla wszystkich ról serwujących HTTP — mapowanie na hosta
# robi warstwa uruchomienia, nie obraz.
PORT="${PORT:-8000}"

# Miejsce na wspólny pre-flight ról (czekanie na Postgres/Meili, migracje).
# Dziś kolejność wstawania pilnują healthchecki `depends_on` w compose; gdy
# dojdzie goły Docker/k8s, wait-for wpada tutaj — raz, dla wszystkich ról.

case "$ROLE" in
    gateway)
        # --proxy-headers: przed gatewayem stoi reverse proxy klienta (nginx /
        # Traefik / Cloudflare), więc ufamy X-Forwarded-* w kwestii schematu i IP.
        exec uvicorn app.gateway.main:app \
            --host 0.0.0.0 --port "$PORT" --proxy-headers "$@"
        ;;
    embed)
        # Bez --proxy-headers: rola jest wewnętrzna, nigdy nie wystawiana publicznie.
        exec uvicorn app.embed.main:app \
            --host 0.0.0.0 --port "$PORT" "$@"
        ;;
    worker)
        # Kolejki jako lista rozdzielona spacjami (WORKER_QUEUES="ingest reindex").
        # Celowo bez cudzysłowów przy rozwinięciu — chcemy podziału na słowa.
        # shellcheck disable=SC2086
        exec rq worker --url "${REDIS_URL:-redis://redis:6379/0}" \
            ${WORKER_QUEUES:-ingest} "$@"
        ;;
    sh|bash|shell)
        exec /bin/sh "$@"
        ;;
    *)
        echo "search-core: nieznana rola '$ROLE' (dostępne: gateway|embed|worker|sh)" >&2
        exit 64
        ;;
esac
