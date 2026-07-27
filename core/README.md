# search-core — rdzeń: jeden obraz, wiele ról

Cały rdzeń Pythonowy w **jednym obrazie** (`search-core`), uruchamianym w trzech
rolach. Rolę wybiera argument uruchomienia, obsługiwany przez
[`entrypoint.sh`](./entrypoint.sh):

| Rola      | Co robi                                                | Uruchomienie                          | HTTP |
|-----------|--------------------------------------------------------|---------------------------------------|------|
| `gateway` | publiczne API `/search` + control-plane `/admin/*`     | `uvicorn app.gateway.main:app --proxy-headers` | 8000 |
| `embed`   | tekst → wektor 384-wym. (MiniLM, ONNX Runtime)         | `uvicorn app.embed.main:app`          | 8000 |
| `worker`  | konsument kolejki ingestu (Faza 3)                     | `rq worker`                           | —    |

```bash
docker run search-core gateway
docker run search-core embed
docker run search-core worker
docker run search-core sh        # powłoka do diagnostyki
```

**Dlaczego jeden obraz:** wszystkie role jadą pod tym samym tagiem `vX.Y.Z`, więc
u klienta nie ma jak rozjechać się wersjami gatewaya i workera (wzorzec „one image,
many roles" à la Sentry). Koszt: model ONNX (~0,5 GB) leży w obrazie także dla ról,
które go nie ładują.

**Model siedzi w RAM tylko w roli `embed`.** Gateway (gorąca ścieżka zapytań)
i worker (batch przy indeksowaniu) wołają ją **po sieci** (`EMBED_URL`), nie
in-process — jedna kopia modelu na instalację i niezależne skalowanie inferencji.

## Struktura

```
core/
├── app/
│   ├── config.py       # JEDEN Settings dla wszystkich ról (nazwy pól = nazwy zmiennych env)
│   ├── clients.py      # klienci httpx: rola `embed` i Meilisearch (gateway + worker)
│   ├── models.py       # SQLAlchemy: Merchant, ApiKey
│   ├── keys.py         # generowanie + hash (SHA-256) kluczy API
│   ├── db.py           # async PostgreSQL (asyncpg)
│   ├── merchants.py    # cykl życia: create/delete merchanta, issue_api_key
│   ├── provisioning.py # tworzenie/kasowanie indeksu-per-merchant w Meili
│   ├── gateway/        # ── ROLA gateway ──
│   │   ├── main.py     #   FastAPI: POST /search (bramki→embed→hybrid→czysty JSON), /health
│   │   ├── gates.py    #   bramki: SKU/EAN i <3 słowa → keyword-only
│   │   │               #     (rozróżnia kody od wymiarów: "90x90", "156mm", "1/2" to NIE kody)
│   │   ├── auth.py     #   klucz API → merchant (routing /search po merchant.index_uid)
│   │   ├── admin.py    #   control-plane /admin/*: onboarding merchantów, wydawanie kluczy
│   │   └── schemas.py  #   Pydantic: SearchRequest (walidacja + whitelist filtrów), SearchResponse…
│   └── embed/          # ── ROLA embed ──
│       ├── main.py     #   FastAPI: /embed/query, /embed/batch, /health (lifespan = warm-up)
│       ├── model.py    #   Embedder: ONNX Runtime + tokenizer + mean pooling + norm. L2 (numpy)
│       └── schemas.py  #   Pydantic: Query/Batch request/response, Health
├── tools/              # narzędzia dev/QA (eval, bench, verify_isolation)
│                       #   NIE wchodzą do obrazu (.dockerignore)
├── scripts/
│   └── export_onnx.py  # BUILD-TIME: eksport MiniLM → ONNX (optimum + torch)
│                       #   jedyny skrypt wołany z Dockerfile'a (stage builder)
├── entrypoint.sh       # dispatch ról + miejsce na wspólny pre-flight
├── Dockerfile          # multi-stage: builder (torch+optimum) → runtime (bez torcha)
├── .flake8             # config flake8 dla całego kodu Pythona (`make lint`)
├── requirements.txt        # runtime, wspólny dla ról
└── requirements-build.txt  # build-time: torch (CPU), optimum
```

> Rola `worker` nie ma jeszcze własnego modułu — `entrypoint.sh` uruchamia `rq worker`,
> a joby ingestu (mapowanie → batch-embed → upsert) dojdą w Fazie 3.

## Rola `gateway` — publiczne API

| Metoda | Ścieżka   | Opis                                          |
|--------|-----------|-----------------------------------------------|
| `POST` | `/search` | wyszukiwanie hybrid/keyword + filtry (wymaga klucza API merchanta) |
| `GET`  | `/health` | sprawdza dostępność roli `embed` + Meili       |
| `POST` | `/admin/merchants` … | control-plane (nagłówek `X-Admin-Key`) |

```jsonc
{
  "query": "ciepłe obuwie na zimę",   // wymagane, ≤512 znaków
  "limit": 20,                         // opcjonalne (domyślnie 20, max 100)
  "filters": { "brand": "Alpina" },    // opcjonalne, równość po polach filterable
  "semantic_ratio": 0.5,               // opcjonalne, nadpisuje alfę domyślną
  "apply_gates": true                  // opcjonalne, false = wyłącz bramki (do ewaluacji)
}
```

Odpowiedź:

```jsonc
{
  "query": "ciepłe obuwie na zimę",
  "mode": "hybrid",          // lub "keyword"
  "semantic_ratio": 0.5,
  "gate": "default",         // "short_query" | "sku_ean" | "default" | "gates_off"
  "total": 5,
  "hits": [ { "id": 1, "title": "...", "price": 399.0, "score": 0.81, ... } ]
}
```

### Logika (alfa + bramki)

- **alfa = `semanticRatio`**: `0.0` = czysto keyword, `1.0` = czysto wektory.
  Domyślna z `DEFAULT_SEMANTIC_RATIO`, nadpisywalna per żądanie.
- **Bramka `sku_ean`**: token wyglądający na kod (EAN 8–14 cyfr, SKU typu
  `GR-1024`, mieszanka liter+cyfr) → keyword only. `sku`/`ean` są przeszukiwalne.
- **Bramka `short_query`**: < `MIN_WORDS_FOR_SEMANTIC` słów → keyword only.
- Embed zapytania wołany **tylko** gdy `semantic_ratio > 0` (oszczędność latencji;
  keyword działa nawet gdy rola `embed` jest niedostępna).

### Znane ograniczenia

- SKU wewnątrz dłuższej frazy (np. „obudowa do GR-1024") potrafi zwrócić 0
  wyników przez strategię dopasowania `last` Meilisearcha — sam kod działa.

## Rola `embed` — tekst → wektor

| Metoda | Ścieżka         | Kto woła         | Opis                                  |
|--------|-----------------|------------------|---------------------------------------|
| `POST` | `/embed/query`  | gateway          | jeden tekst → jeden wektor (gorąca)   |
| `POST` | `/embed/batch`  | worker (Faza 3)  | lista tekstów → lista wektorów        |
| `GET`  | `/health`       | compose          | czy model załadowany (sonda gotowości)|

```bash
curl -s localhost:8081/embed/query \
  -H 'content-type: application/json' \
  -d '{"text":"czarne buty skórzane"}' | jq '.dim'
# -> 384
```

- Model: `paraphrase-multilingual-MiniLM-L12-v2` (rozumie polski), **wbudowany
  w obraz** w stage'u builder → runtime działa offline.
- Inference: **wyłącznie ONNX Runtime**. PyTorch żyje tylko w stage'u builder
  (eksport do ONNX) i nie trafia do runtime — ~0,5 GB RAM zamiast ~2 GB.
- Ścieżki API i zmienne celowo zostają `/embed/*` i `EMBED_*` — to nazwa *operacji*.

```bash
make bench     # p50/p95/p99 (cel Fazy 1: p50 15–30 ms na CPU; osiągnięto ≈7 ms)
```

## Architektura obrazu (multi-stage)

```
builder (PyTorch + optimum)  ──eksport──►  /export/model.onnx + tokenizer
        │
        └─► COPY --from=builder ─►  runtime (onnxruntime + fastapi + sqlalchemy + rq)
                                    BEZ PyTorcha, ENTRYPOINT = entrypoint.sh
```

Obraz **nie definiuje `HEALTHCHECK`** — role serwujące HTTP mają różny
`start_period` (rola `embed` ładuje model), a `worker` nie wystawia nic. Sonda
należy więc do warstwy uruchomienia (compose / k8s).

## Konfiguracja (env)

Jeden obraz = jedna powierzchnia konfiguracji ([`app/config.py`](./app/config.py)).
Rola czyta tylko swoją część; nadmiarowe zmienne są nieszkodliwe.

| Zmienna                    | Domyślnie                  | Rola     | Opis                          |
|----------------------------|----------------------------|----------|-------------------------------|
| `EMBED_URL`                | `http://embed:8000`        | gw, wk   | rola `embed` (sieć ssnet)     |
| `MEILI_URL`                | `http://meilisearch:7700`  | gw, wk   | Meilisearch (sieć ssnet)      |
| `MEILI_MASTER_KEY`         | —                          | gw, wk   | klucz Meilisearch             |
| `EMBED_DIM`                | `384`                      | wszystkie| wymiarowość wektora           |
| `EMBED_MODEL_DIR`          | `/app/model`               | embed    | katalog modelu ONNX           |
| `EMBED_MAX_SEQ_LENGTH`     | `256`                      | embed    | maks. długość sekwencji       |
| `EMBED_MAX_BATCH_SIZE`     | `256`                      | embed    | limit rozmiaru batcha         |
| `EMBED_ONNX_INTRA_THREADS` | `0`                        | embed    | wątki intra-op ORT (0 = auto) |
| `DEFAULT_SEMANTIC_RATIO`   | `0.2`                      | gateway  | domyślna alfa (keyword-first) |
| `MIN_WORDS_FOR_SEMANTIC`   | `3`                        | gateway  | próg bramki krótkich fraz     |
| `SEARCH_DEFAULT_LIMIT`     | `20`                       | gateway  | domyślna liczba wyników       |
| `SEARCH_MAX_LIMIT`         | `100`                      | gateway  | górny limit (`422` powyżej)   |
| `ADMIN_API_KEY`            | — (pusty = `503`)          | gateway  | klucz control-plane `/admin/*`|
| `POSTGRES_*` / `DATABASE_URL` | —                       | gw, wk   | baza merchantów i kluczy      |
| `REDIS_URL`                | `redis://redis:6379/0`     | worker   | broker kolejki RQ             |
| `WORKER_QUEUES`            | `ingest`                   | worker   | kolejki (rozdzielone spacjami)|

`PORT` (domyślnie `8000`) nadpisuje port nasłuchu ról HTTP.
