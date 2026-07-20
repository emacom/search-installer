# Search Gateway

Jedyny publiczny punkt wejścia. Spina **Vectorizer** i **Meilisearch**
w jedno API `/search`, z parametrem alfa i bramkami keyword/hybrid.
Klient nie widzi, jaki silnik stoi pod spodem (warstwa abstrakcji).

## Endpointy

| Metoda | Ścieżka   | Opis                                          |
|--------|-----------|-----------------------------------------------|
| `POST` | `/search` | wyszukiwanie hybrid/keyword + filtry          |
| `GET`  | `/health` | sprawdza dostępność embed + meili             |

## `POST /search`

```jsonc
{
  "query": "ciepłe obuwie na zimę",   // wymagane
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

## Logika (alfa + bramki)

- **alfa = `semanticRatio`**: `0.0` = czysto keyword, `1.0` = czysto wektory.
  Domyślna z `DEFAULT_SEMANTIC_RATIO`, nadpisywalna per żądanie.
- **Bramka `sku_ean`**: token wyglądający na kod (EAN 8–14 cyfr, SKU typu
  `GR-1024`, mieszanka liter+cyfr) → keyword only. `sku`/`ean` są przeszukiwalne.
- **Bramka `short_query`**: < `MIN_WORDS_FOR_SEMANTIC` słów → keyword only.
- Embed zapytania wołany **tylko** gdy `semantic_ratio > 0` (oszczędność latencji;
  keyword działa nawet gdy Vectorizer jest niedostępny).

## Konfiguracja (env)

| Zmienna                   | Domyślnie               | Opis                          |
|---------------------------|-------------------------|-------------------------------|
| `EMBED_URL`               | `http://vectorizer:8000` | Vectorizer (sieć ssnet)      |
| `MEILI_URL`               | `http://meilisearch:7700` | Meilisearch (sieć ssnet)    |
| `MEILI_MASTER_KEY`        | —                       | klucz Meilisearch             |
| `MEILI_INDEX`             | `products`              | nazwa indeksu                 |
| `DEFAULT_SEMANTIC_RATIO`  | `0.2`                   | domyślna alfa (keyword-first)  |
| `MIN_WORDS_FOR_SEMANTIC`  | `3`                     | próg bramki krótkich fraz     |

## Znane ograniczenia

- SKU wewnątrz dłuższej frazy (np. „obudowa do GR-1024") potrafi zwrócić 0
  wyników przez strategię dopasowania `last` Meilisearcha — sam kod działa.
