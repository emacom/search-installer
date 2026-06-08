# Semantic Search — silnik wyszukiwania hybrydowego dla e-commerce

Hybrydowa wyszukiwarka (keyword + wektory) jako SaaS, targetowana na niszę
**Magento 2 / Hyva** (B2B). Pełny plan wdrożenia: [`plan.md`](./plan.md).

Stack rdzenia: **Meilisearch** · **FastAPI** · **sentence-transformers (MiniLM, CPU)** · **Redis** · **PostgreSQL**.

> Obecny etap: **Faza 0 — fundament lokalny**. Działa sama infrastruktura
> (Meilisearch, Redis, Postgres). Serwisy aplikacyjne dojdą w kolejnych fazach.

## Wymagania

- Docker Engine + `docker compose` (plugin v2)
- ~3–4 GB RAM dostępne dla Dockera (Meilisearch jest lekki)
- (opcjonalnie) `make` dla skrótów

## Jak odpalić lokalnie

```bash
# 1. Skonfiguruj sekrety
cp .env.example .env
# uzupełnij MEILI_MASTER_KEY, POSTGRES_USER, POSTGRES_PASSWORD
# master key:  openssl rand -base64 32

# 2. Wstań środowisko
make up          # albo: docker compose up -d

# 3. Sprawdź status
make ps
```

## Weryfikacja (kryteria Fazy 0)

```bash
# Meilisearch odpowiada (wymaga master key):
curl -s http://localhost:7700/health
# -> {"status":"available"}

# Redis odpowiada:
docker compose exec redis redis-cli ping
# -> PONG

# Postgres odpowiada:
docker compose exec postgres pg_isready
# -> accepting connections
```

## Komendy

| Komenda      | Opis                                            |
|--------------|-------------------------------------------------|
| `make up`    | Wstań serwisy w tle                             |
| `make down`  | Zatrzymaj serwisy (wolumeny zostają)            |
| `make logs`  | Podążaj za logami                               |
| `make ps`    | Status serwisów                                 |
| `make reset` | **Skasuj wolumeny** (czysty start od zera)      |

## Struktura repo

```
.
├── docker-compose.yml   # Faza 0: meilisearch + redis + postgres
├── .env.example         # szablon zmiennych (sekrety w .env, nie commitowane)
├── Makefile             # skróty up/down/logs/reset
├── gateway/             # API Gateway (FastAPI) — Faza 1
├── embed/               # Embed Service (MiniLM/ONNX) — Faza 1
├── indexer/             # Sync Worker (Redis+RQ) — Faza 3
├── panel/               # Panel klienta — Faza 4
└── infra/               # konfiguracja infrastruktury
```

## Bezpieczeństwo

- Porty bindowane wyłącznie do `127.0.0.1` — nic nie wychodzi na zewnątrz hosta.
- Meilisearch nigdy nie jest wystawiany publicznie — jedyny publiczny punkt
  (docelowo) to API Gateway.
- Sekrety tylko w `.env` (ignorowane przez Git).
