# Vectorizer

Liczy wektory semantyczne (embeddingi) dla wyszukiwania hybrid. Bezstanowy
serwis FastAPI — jedno zadanie: **tekst → wektor 384-wym.**

> Serwis nazywa się `vectorizer`, ale ścieżki API i zmienne zostają `/embed/*`
> i `EMBED_*` — to nazwa *operacji* (embedding), niezależna od nazwy serwisu.

- Model: `paraphrase-multilingual-MiniLM-L12-v2` (rozumie polski).
- Inference: **wyłącznie ONNX Runtime** dla obu ścieżek (query i batch).
- PyTorch używany **tylko przy budowie obrazu** (eksport do ONNX), nie w runtime.

## Endpointy

| Metoda | Ścieżka         | Kto woła | Opis                                  |
|--------|-----------------|----------|---------------------------------------|
| `POST` | `/embed/query`  | gateway  | jeden tekst → jeden wektor (gorąca)   |
| `POST` | `/embed/batch`  | indexer  | lista tekstów → lista wektorów        |
| `GET`  | `/health`       | compose  | czy model załadowany (sonda gotowości)|

```bash
curl -s localhost:8081/embed/query \
  -H 'content-type: application/json' \
  -d '{"text":"czarne buty skórzane"}' | jq '.dim'
# -> 384
```

## Architektura obrazu (multi-stage)

```
builder (PyTorch + optimum)  ──eksport──►  /export/model.onnx + tokenizer
        │
        └─► COPY --from=builder ─►  runtime (onnxruntime + transformers + numpy)
                                    BEZ PyTorcha — lekki obraz
```

Model jest **wbudowany w obraz** podczas budowy (pobierany z Hugging Face
w stage'u builder), więc runtime działa offline.

## Pomiar latencji (kryterium Fazy 1)

```bash
python scripts/bench.py http://localhost:8081 200
# Cel: p50 w przedziale 15–30 ms (CPU, ONNX)
```

## Konfiguracja (zmienne środowiskowe)

| Zmienna                    | Domyślnie | Opis                              |
|----------------------------|-----------|-----------------------------------|
| `EMBED_MODEL_DIR`          | `/app/model` | katalog modelu ONNX            |
| `EMBED_DIM`                | `384`     | oczekiwana wymiarowość wektora    |
| `EMBED_MAX_SEQ_LENGTH`     | `256`     | maks. długość sekwencji (tokeny)  |
| `EMBED_MAX_BATCH_SIZE`     | `256`     | limit rozmiaru batcha             |
| `EMBED_ONNX_INTRA_THREADS` | `0`       | wątki intra-op ORT (0 = auto)     |
