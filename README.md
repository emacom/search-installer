# Semantic Search — silnik wyszukiwania hybrydowego dla e-commerce

Hybrydowa wyszukiwarka (**keyword + wektory**) jako SaaS, targetowana na niszę
**Magento 2 / Hyva** (B2B). Pełny plan wdrożenia, faza po fazie: [`plan.md`](./plan.md).

Stack rdzenia: **Meilisearch** (hybrid + facety) · **FastAPI** · **MiniLM / ONNX
Runtime** (embeddingi na CPU) · **Redis** · **PostgreSQL**.

> **Obecny etap: Faza 2 w toku (multi-tenancy + auth).** Faza 1 ukończona i zwalidowana
> (pełen rdzeń: Vectorizer MiniLM/ONNX, indeks Meilisearch hybrid/user-provided, gateway
> `/search` z alfą i bramkami; realny katalog Ceneo **89 086 produktów**, jakość PL
> akceptowalna przy `semanticRatio=0.2`). W Fazie 2 działa już: **indeks-per-merchant**,
> **auth kluczem API** (`/search` routuje po kluczu), **admin onboarding**
> (`POST /admin/merchants`) i **walidacja zapytań**. Izolacja merchantów zweryfikowana
> (`make verify-isolation`). Świadomie **bez rate limitingu** — patrz `plan.md`.

---

## Architektura (jak to działa)

```
                      ┌──────────────────────────────────────────────┐
   klient  ──/search──►│  GATEWAY (FastAPI)  — jedyny publiczny punkt   │
                      │  bramki keyword/hybrid + alfa (semanticRatio)  │
                      └───────┬───────────────────────────┬───────────┘
                              │ POST /embed/query          │ hybrid search
                              ▼                            ▼
                   ┌────────────────────┐      ┌───────────────────────┐
                   │  VECTORIZER (API)  │      │   MEILISEARCH          │
                   │  tekst → wektor384 │      │   keyword + wektory    │
                   │  MiniLM / ONNX     │      │   (user-provided vec.) │
                   └────────────────────┘      └───────────────────────┘
                              ▲                            ▲
                              │ POST /embed/batch          │ upsert dokumentów
                              └──────────┬─────────────────┘
                                         │
                              ┌──────────────────────────┐
                              │  INDEXER (Faza 3, planowany)│  feed → wektory → Meili
                              └──────────────────────────┘
```

Kluczowa zasada: **embeddingi liczymy sami** (tryb „user-provided"), a Meilisearch
dostaje gotowe wektory 384-wym. Dzięki temu sam silnik wyszukiwania jest wymienny
(np. migracja na OpenSearch) bez ruszania warstwy embeddingu.

---

## Co jest w folderach

| Folder        | Faza | Status | Co zawiera |
|---------------|------|--------|------------|
| [`vectorizer/`](./vectorizer/) | 1 | ✅ działa | **Vectorizer** — FastAPI, zamienia tekst na wektor 384-wym. (MiniLM, ONNX) |
| [`gateway/`](./gateway/) | 1–2 | ✅ działa | **Search Gateway** — publiczne API `/search` (bramki + alfa) + control-plane `/admin/*` (merchanci, klucze, indeks-per-merchant) |
| [`engine/`](./engine/)   | 1 | ✅ działa | Warstwa silnika: konfiguracja indeksu Meili + ewaluacja jakości |
| `indexer/`    | 3 | ⏳ pusty | **Sync Worker** (Redis + RQ) — self-service indexing feedów |
| `panel/`      | 4 | ⏳ pusty | Panel klienta — konfiguracja, merchandising, analityka |

### `vectorizer/` — Vectorizer (Faza 1) ✅

Bezstanowy serwis FastAPI; jedno zadanie: **tekst → wektor 384-wym.** Skaluje się
poziomo (repliki). Inference **wyłącznie na ONNX Runtime** dla obu ścieżek — PyTorch
jest używany *tylko przy budowie obrazu* (eksport do ONNX), nie w runtime. Szczegóły:
[`vectorizer/README.md`](./vectorizer/README.md).

```
vectorizer/
├── app/
│   ├── main.py        # FastAPI: /embed/query, /embed/batch, /health (lifespan = warm-up)
│   ├── model.py       # Embedder: ONNX Runtime + tokenizer + mean pooling + norm. L2 (numpy)
│   ├── schemas.py     # Pydantic: Query/Batch request/response, Health
│   └── config.py      # ustawienia z env (dim, max_seq, max_batch, wątki ORT)
├── scripts/
│   ├── export_onnx.py # BUILD-TIME: eksport MiniLM → ONNX (optimum + torch)
│   └── bench.py       # pomiar latencji p50/p95/p99 (osiągnięto p50 ≈ 7 ms na CPU)
├── Dockerfile         # multi-stage: builder (torch+optimum) → runtime (tylko onnxruntime)
├── requirements.txt        # runtime: onnxruntime, transformers, numpy, fastapi
└── requirements-build.txt  # build-time: torch (CPU), optimum
```

- Endpointy: `POST /embed/query` (gorąca ścieżka, woła gateway) · `POST /embed/batch`
  (zimna ścieżka, docelowo woła indexer z Fazy 3) · `GET /health` (sonda gotowości).
- Ścieżki API celowo zostają `/embed/*` — to nazwa *operacji* (embedding), niezależna
  od nazwy serwisu.
- Model `paraphrase-multilingual-MiniLM-L12-v2` jest **wbudowany w obraz** podczas
  budowy → runtime działa offline.

### `gateway/` — Search Gateway (Faza 1) ✅

Jedyny publiczny punkt wejścia. Spina Vectorizer i Meilisearch w jedno API
`/search` z parametrem alfa i bramkami keyword/hybrid. Klient nie widzi, jaki silnik
stoi pod spodem (warstwa abstrakcji). Szczegóły: [`gateway/README.md`](./gateway/README.md).

```
gateway/
├── app/
│   ├── main.py        # FastAPI: POST /search (bramki→embed→hybrid→czysty JSON), /health
│   ├── gates.py       # bramki decyzyjne: SKU/EAN i <3 słowa → keyword-only
│   │                  #   (rozróżnia kody od wymiarów: "90x90", "156mm", "1/2" to NIE kody)
│   ├── clients.py     # klienci httpx do Vectorizera i Meilisearch
│   ├── schemas.py     # Pydantic: SearchRequest (walidacja+whitelist filtrów), SearchResponse…
│   ├── config.py      # ustawienia z env (URL-e zależności, alfa, próg słów, ADMIN_API_KEY)
│   │                  # --- Faza 2 (multi-tenancy + auth) ---
│   ├── admin.py       # control-plane /admin/*: onboarding merchantów, wydawanie kluczy
│   ├── auth.py        # klucz API → merchant (routing /search po merchant.index_uid)
│   ├── merchants.py   # cykl życia: create/delete merchanta, issue_api_key
│   ├── provisioning.py# tworzenie/kasowanie indeksu-per-merchant w Meili
│   ├── models.py      # SQLAlchemy: Merchant, ApiKey
│   ├── keys.py        # generowanie + hash (SHA-256) kluczy API
│   └── db.py          # async PostgreSQL (asyncpg)
├── Dockerfile
└── requirements.txt   # fastapi, httpx, sqlalchemy, asyncpg
```

- `score` jest znormalizowane, `_vectors`/`_rankingScore` odcięte — klient dostaje
  czysty `ProductHit`.
- Embed zapytania wołany **tylko** gdy `semantic_ratio > 0` (oszczędność latencji;
  keyword działa nawet, gdy Vectorizer jest niedostępny).
- **Faza 2:** każdy merchant ma własny indeks (`merchant_{id}_products`); `/search`
  wymaga klucza API i routuje po nim do właściwego indeksu (pełna izolacja danych).
  Walidacja `SearchRequest` (Pydantic): `query` przycinane/niepuste/≤512 znaków,
  górny `limit`, whitelist pól filtra — nieprawidłowe żądanie → `422`. **Bez** rate
  limitingu (świadoma decyzja).

### `engine/` — warstwa silnika wyszukiwania (Faza 1) ✅

Skrypty wokół silnika Meilisearch: konfiguracja indeksu i pomiar jakości.
Czyste skrypty (głównie biblioteka standardowa), uruchamiane z hosta, czytają `.env`.

```
engine/
├── meili/
│   ├── setup_index.py  # idempotentnie tworzy indeks `products` + ustawienia
│   ├── settings.json   # deklaratywne ustawienia: searchable/filterable/sortable + embedder
│   └── README.md       # schemat dokumentu + przykład zapytania hybrid
└── eval/
    ├── queries.py      # 52 zapytania testowe PL w 5 kategoriach
    └── run_eval.py     # porównanie hybrid vs keyword obok siebie (ocena ręczna)
```

- `engine/meili/` — konfiguracja indeksu: `searchableAttributes` (title > description),
  `filterableAttributes` (brand, category, price, availability), `sortableAttributes`
  (price), embedder w trybie „user-provided" (384 wym.).
- `engine/eval/` — ewaluacja **jakościowa** (na oko). Rygorystyczne metryki
  (precision@k, nDCG, sweep alfy) to dług przeniesiony do Fazy 4.

> **Initial import katalogu** robił wcześniej jednorazowy loader (`load_ceneo.py`),
> od tego czasu usunięty. Produkcyjny ingest feedów (parse → batch-embed → upsert)
> powstanie jako worker w `indexer/` (Faza 3).

---

## Wymagania

- Docker Engine + `docker compose` (plugin v2)
- ~3–4 GB RAM dostępne dla Dockera (Meilisearch jest lekki)
- Python 3 na hoście (do skryptów `engine/`: setup indeksu, eval)
- (opcjonalnie) `make` dla skrótów

## Jak odpalić lokalnie

```bash
# 1. Skonfiguruj sekrety
cp .env.example .env
# uzupełnij MEILI_MASTER_KEY, POSTGRES_USER, POSTGRES_PASSWORD
# master key:  openssl rand -base64 32

# 2. Zbuduj obrazy (pierwszy build vectorizera pobiera i eksportuje model do ONNX — chwilę trwa)
make build

# 3. Wstań środowisko
make up           # albo: docker compose up -d

# 4. Skonfiguruj indeks Meilisearch
make meili-setup

# 5. Status
make ps
```

> **Ładowanie katalogu:** jednorazowy loader został usunięty — produkcyjny ingest
> feedów powstanie jako worker w `indexer/` (Faza 3). Do czasu jego implementacji
> przykłady wyszukiwania poniżej zakładają **już zapełniony indeks**.

## Szybka weryfikacja

```bash
# Meilisearch:
curl -s http://localhost:7700/health                 # -> {"status":"available"}
# Redis:
docker compose exec redis redis-cli ping             # -> PONG
# Postgres:
docker compose exec postgres pg_isready              # -> accepting connections

# Vectorizer — model załadowany?
curl -s http://localhost:8081/health                 # -> {"status":"ok","model_loaded":true,"dim":384}

# Gateway — wyszukiwanie hybrid (fraza opisowa ≥3 słowa):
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

Skrypt (`engine/verify_isolation.py`) zakłada drugiego merchanta na **świeżym**
indeksie, zasila go produktami z **innej domeny** (rowery/narzędzia/AGD, z prawdziwymi
wektorami z Vectorizera) i krzyżowo sprawdza, że **klucz A nigdy nie zwraca produktów
B ani odwrotnie** — ten sam string daje rozłączne zbiory wyników per klucz. Na końcu
sprząta drugiego merchanta (kasuje tylko jego własny indeks, nie współdzielony `products`).

## Komendy

| Komenda            | Opis                                              |
|--------------------|---------------------------------------------------|
| `make build`       | Zbuduj obrazy (vectorizer eksportuje model do ONNX) |
| `make up`          | Wstań serwisy w tle                               |
| `make down`        | Zatrzymaj serwisy (wolumeny zostają)              |
| `make logs`        | Podążaj za logami                                 |
| `make ps`          | Status serwisów                                   |
| `make health`      | Status healthchecków                              |
| `make meili-setup` | Skonfiguruj indeks Meilisearch (idempotentne)     |
| `make meili-show`  | Pokaż aktualne ustawienia indeksu                 |
| `make eval`        | Ewaluacja jakości: hybrid vs keyword na zapytaniach PL |
| `make verify-isolation` | Weryfikacja izolacji multi-merchant (Faza 2)  |
| `make reset`       | **Skasuj wolumeny** (czysty start od zera)        |

## Porty (wszystkie tylko `127.0.0.1`)

| Serwis      | Port  | Uwaga                                        |
|-------------|-------|----------------------------------------------|
| gateway     | 8080  | jedyny docelowo publiczny punkt wejścia      |
| vectorizer  | 8081  | wystawiony lokalnie tylko do testów/benchmarku |
| meilisearch | 7700  | nigdy nie wystawiany publicznie              |
| redis       | 6379  | —                                            |
| postgres    | 5432  | —                                            |

## Bezpieczeństwo

- Porty bindowane wyłącznie do `127.0.0.1` — nic nie wychodzi na zewnątrz hosta.
- Meilisearch nigdy nie jest wystawiany publicznie — jedyny publiczny punkt
  (docelowo) to API Gateway.
- Sekrety tylko w `.env` (ignorowane przez Git).
