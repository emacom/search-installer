# Semantic Search — silnik wyszukiwania hybrydowego dla e-commerce

Hybrydowa wyszukiwarka (**keyword + wektory**) dla sklepów e-commerce z katalogami PL
(segment B2B) — **niezależna od platformy**, integrowana przez REST API. Dostępna jako SaaS
i self-hosted. Plan wdrożenia jest rozdzielony: [`plan.md`](./plan.md) (zasady
przekrojowe, dema, notatki), [`core/plan.md`](./core/plan.md) (rdzeń, fazy 0–3),
[`panel/plan.md`](./panel/plan.md) (panel klienta), [`infra/plan.md`](./infra/plan.md)
(dystrybucja i instalacja).

Stack rdzenia: **Meilisearch** (hybrid + facety) · **FastAPI** · **MiniLM / ONNX
Runtime** (embeddingi na CPU) · **Redis** · **PostgreSQL**.

> **Obecny etap: Faza 2 domknięta, rdzeń scalony w jeden obraz.** Faza 1 ukończona
> i zwalidowana (realny katalog Ceneo **89 086 produktów**, jakość PL akceptowalna przy
> `semanticRatio=0.2`). W Fazie 2 działa: **indeks-per-merchant**, **auth kluczem API**
> (`/search` routuje po kluczu), **admin onboarding** (`POST /admin/merchants`)
> i **walidacja zapytań**; izolacja merchantów zweryfikowana (`make verify-isolation`).
> Świadomie **bez rate limitingu** — patrz `plan.md`. Rdzeń Pythonowy jest teraz
> **jednym obrazem `search-core` w trzech rolach** (`gateway` | `embed` | `worker`) —
> przygotowanie pod Fazę 3 i dystrybucję self-hosted.

---

## Architektura (jak to działa)

Jeden obraz **`search-core`**, trzy role — różnią się wyłącznie argumentem
uruchomienia, nigdy wersją:

```
                      ┌────────────────────────────────────────────────┐
   klient  ──/search──►│  rola GATEWAY  — jedyny publiczny punkt        │
                      │  bramki keyword/hybrid + alfa (semanticRatio)   │
                      │  + control-plane /admin/* (merchanci, klucze)   │
                      └───────┬────────────────────────────┬───────────┘
                              │ POST /embed/query           │ hybrid search
                              ▼                             ▼
                   ┌────────────────────┐      ┌───────────────────────┐
                   │  rola EMBED        │      │   MEILISEARCH          │
                   │  tekst → wektor384 │      │   keyword + wektory    │
                   │  MiniLM / ONNX     │      │   (user-provided vec.) │
                   └────────────────────┘      └───────────────────────┘
                              ▲                             ▲
                              │ POST /embed/batch           │ upsert dokumentów
                              └───────────┬─────────────────┘
                                          │
                              ┌───────────────────────────────┐
                              │  rola WORKER (Faza 3)          │  feed → wektory → Meili
                              │  kolejka RQ na Redisie         │
                              └───────────────────────────────┘
```

Dwie kluczowe zasady:

- **Embeddingi liczymy sami** (tryb „user-provided"), a Meilisearch dostaje gotowe
  wektory 384-wym. Dzięki temu silnik wyszukiwania jest wymienny (np. migracja na
  OpenSearch) bez ruszania warstwy embeddingu.
- **Model siedzi w RAM tylko w roli `embed`.** Gateway i worker wołają ją po sieci —
  jedna kopia modelu na instalację (~0,5 GB), niezależne skalowanie inferencji.

---

## Co jest w folderach

| Folder | Faza | Status | Co zawiera |
|--------|------|--------|------------|
| [`core/`](./core/)   | 1–2 | ✅ działa | **Rdzeń** — obraz `search-core` w rolach `gateway` / `embed` / `worker` + narzędzia dev/QA (`core/tools/`) ([`core/plan.md`](./core/plan.md)) |
| [`infra/`](./infra/) | —   | ✅ działa | **Warstwa deploymentu** — init Meili; dalej `install.sh` i compose produkcyjny ([`infra/plan.md`](./infra/plan.md)) |
| `panel/` | — | ⏳ pusty | Panel klienta (PHP/Symfony, obraz `search-panel`) — konfiguracja, merchandising, analityka ([`panel/plan.md`](./panel/plan.md)) |

### `core/` — rdzeń, jeden obraz w trzech rolach ✅

| Rola | Co robi | Port |
|------|---------|------|
| `gateway` | publiczne API `/search` + control-plane `/admin/*` | 8080 → 8000 |
| `embed` | tekst → wektor 384-wym. (MiniLM, ONNX Runtime) | 8081 → 8000 |
| `worker` | konsument kolejki ingestu (Faza 3, dziś czeka na kolejce) | — |

Rolę wybiera argument uruchomienia (`docker run search-core gateway`), obsługiwany
przez `core/entrypoint.sh`. Pełny opis struktury, endpointów i zmiennych
środowiskowych: [`core/README.md`](./core/README.md).

- **Dlaczego jeden obraz:** wszystkie role jadą pod tym samym tagiem `vX.Y.Z`, więc
  u klienta nie ma jak rozjechać się wersjami gatewaya i workera (wzorzec „one image,
  many roles"). Koszt: model ONNX leży w obrazie także dla ról, które go nie ładują.
- **Faza 2:** każdy merchant ma własny indeks (`merchant_{id}_products`); `/search`
  wymaga klucza API i routuje po nim do właściwego indeksu (pełna izolacja danych).
  Walidacja `SearchRequest` (Pydantic): `query` przycinane/niepuste/≤512 znaków,
  górny `limit`, whitelist pól filtra — nieprawidłowe żądanie → `422`. **Bez** rate
  limitingu (świadoma decyzja).
- `core/tools/` — narzędzia **dev/QA** (ewaluacja jakości, benchmark latencji, weryfikacja izolacji).
  Nie wchodzą do obrazu; u klienta nie mają czego robić.

### `infra/` — warstwa deploymentu ✅

`infra/meili/` trzyma idempotentny init indeksu (`setup_index.py` + deklaratywne
`settings.json`): `searchableAttributes` (title > description),
`filterableAttributes` (brand, category, price, availability), `sortableAttributes`
(price), embedder „user-provided" (384 wym.). Nazwa indeksu jest **argumentem
pozycyjnym** — od Fazy 2 indeksy są per merchant.

Folder celowo **nie zawiera kodu aplikacji** — jest przygotowany pod `git subtree
split` do publicznego repo instalatora. Szczegóły: [`infra/README.md`](./infra/README.md),
plan: [`infra/plan.md`](./infra/plan.md).

> **Ingest katalogu:** jednorazowy loader (`load_ceneo.py`) został usunięty.
> Produkcyjny ingest feedów (mapowanie → batch-embed → upsert) powstaje w Fazie 3
> jako **rola `worker`** wspólnego obrazu — nie osobny serwis.

---

## Wymagania

- Docker Engine + `docker compose` (plugin v2)
- ~3–4 GB RAM dostępne dla Dockera (Meilisearch jest lekki)
- Python 3 na hoście (do skryptów `infra/meili/` i `core/tools/`)
- (opcjonalnie) `make` dla skrótów

## Jak odpalić lokalnie

```bash
# 1. Skonfiguruj sekrety
cp .env.example .env
# uzupełnij MEILI_MASTER_KEY, POSTGRES_USER, POSTGRES_PASSWORD, ADMIN_API_KEY
# klucze:  openssl rand -base64 32

# 2. Zbuduj obraz search-core
#    (pierwszy build pobiera i eksportuje model do ONNX — chwilę trwa)
make build

# 3. Wstań środowisko (gateway + embed + worker + Meili/Redis/Postgres)
make up

# 4. Skonfiguruj indeks Meilisearch
make meili-setup

# 5. Status
make ps
```

## Szybka weryfikacja

```bash
# Meilisearch:
curl -s http://localhost:7700/health                 # -> {"status":"available"}
# Redis:
docker compose exec redis redis-cli ping             # -> PONG
# Postgres:
docker compose exec postgres pg_isready              # -> accepting connections

# Rola embed — model załadowany?
curl -s http://localhost:8081/health                 # -> {"status":"ok","model_loaded":true,"dim":384}

# Rola gateway — wyszukiwanie hybrid (fraza opisowa ≥3 słowa):
#   UWAGA (Faza 2): /search wymaga klucza API merchanta (bez niego → 401).
#   Klucz uzyskasz przez /admin/merchants — patrz „Multi-merchant" niżej.
curl -s http://localhost:8080/search \
  -H "Authorization: Bearer sk_…" -H 'content-type: application/json' \
  -d '{"query":"bateria do umywalki z wyciąganą wylewką"}' | jq '{mode, gate, total}'
# -> {"mode":"hybrid","gate":"default","total":...}

# Bramka SKU/EAN → keyword only:
curl -s http://localhost:8080/search \
  -H "Authorization: Bearer sk_…" -H 'content-type: application/json' \
  -d '{"query":"GR-1024"}' | jq '.gate'              # -> "sku_ean"
```

## Multi-merchant: onboarding + izolacja (Faza 2)

Od Fazy 2 `/search` wymaga klucza API merchanta (bez klucza → `401`). Merchantów
zakłada się przez chroniony control-plane `/admin/*` (klucz `ADMIN_API_KEY` z `.env`,
nagłówek `X-Admin-Key`):

```bash
# Załóż merchanta wskazującego na istniejący indeks `products` (testy bez reindeksu).
# Zwraca klucz API w plaintext — pokazywany TYLKO RAZ.
curl -s -X POST http://localhost:8080/admin/merchants \
  -H "X-Admin-Key: $ADMIN_API_KEY" -H 'content-type: application/json' \
  -d '{"name":"Sklep demo","adopt_index_uid":"products"}' | jq

# Wyszukiwanie kluczem merchanta (routing do jego indeksu po kluczu):
curl -s http://localhost:8080/search \
  -H "Authorization: Bearer sk_…" -H 'content-type: application/json' \
  -d '{"query":"bateria do umywalki z wyciąganą wylewką"}' | jq '{mode, total}'
```

Pełna izolacja danych między merchantami jest weryfikowana automatycznie:

```bash
make verify-isolation
```

Skrypt (`core/tools/verify_isolation.py`) zakłada drugiego merchanta na **świeżym**
indeksie, zasila go produktami z **innej domeny** (rowery/narzędzia/AGD, z prawdziwymi
wektorami z roli `embed`) i krzyżowo sprawdza, że **klucz A nigdy nie zwraca produktów
B ani odwrotnie** — ten sam string daje rozłączne zbiory wyników per klucz. Na końcu
sprząta drugiego merchanta (kasuje tylko jego własny indeks, nie współdzielony `products`).

## Komendy

| Komenda            | Opis                                              |
|--------------------|---------------------------------------------------|
| `make build`       | Zbuduj obraz `search-core` (eksport modelu do ONNX) |
| `make up`          | Wstań serwisy w tle                               |
| `make down`        | Zatrzymaj serwisy (wolumeny zostają)              |
| `make logs`        | Podążaj za logami                                 |
| `make ps`          | Status serwisów                                   |
| `make health`      | Status healthchecków                              |
| `make meili-setup` | Skonfiguruj indeks Meilisearch (idempotentne)     |
| `make meili-show`  | Pokaż aktualne ustawienia indeksu                 |
| `make lint`        | Flake8 na kodzie Pythona (config: `core/.flake8`) |
| `make eval`        | Ewaluacja jakości: hybrid vs keyword na zapytaniach PL |
| `make bench`       | Pomiar latencji roli `embed` (p50/p95/p99)        |
| `make verify-isolation` | Weryfikacja izolacji multi-merchant (Faza 2)  |
| `make reset`       | **Skasuj wolumeny** (czysty start od zera)        |

## Porty (wszystkie tylko `127.0.0.1`)

| Serwis (rola) | Port  | Uwaga                                          |
|---------------|-------|------------------------------------------------|
| gateway       | 8080  | jedyny docelowo publiczny punkt wejścia        |
| embed         | 8081  | wystawiony lokalnie tylko do testów/benchmarku |
| worker        | —     | nie serwuje HTTP (konsument kolejki)           |
| meilisearch   | 7700  | nigdy nie wystawiany publicznie                |
| redis         | 6379  | —                                              |
| postgres      | 5432  | —                                              |

## Bezpieczeństwo

- Porty bindowane wyłącznie do `127.0.0.1` — nic nie wychodzi na zewnątrz hosta.
  W trybie self-hosted TLS i reverse proxy należą do klienta (patrz [`infra/plan.md`](./infra/plan.md)).
- Meilisearch nigdy nie jest wystawiany publicznie — jedyny publiczny punkt
  (docelowo) to rola `gateway`.
- Sekrety tylko w `.env` (ignorowane przez Git).
