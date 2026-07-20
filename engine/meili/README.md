# Indeks Meilisearch (Faza 1)

Konfiguracja indeksu produktów dla wyszukiwania hybrid. Single-merchant
(`products`) — w Fazie 2 dojdzie indeks-per-merchant (`merchant_{id}_products`).

## Konfiguracja

```bash
make meili-setup     # utworzenie + ustawienia (idempotentne)
make meili-show      # podgląd aktualnych ustawień
```

Skrypt czyta `.env` (`MEILI_MASTER_KEY`, `MEILI_PORT`, `MEILI_INDEX`, `EMBED_DIM`).
Ustawienia trzymane deklaratywnie w [`settings.json`](./settings.json).

## Schemat dokumentu

`primaryKey: id`. Wektor liczy **Vectorizer** (tryb „user-provided") —
Meilisearch sam nie embeduje, dostaje gotowe 384 wymiary w `_vectors.default`.

```jsonc
{
  "id": 123,                       // primaryKey
  "title": "...",                  // searchable (priorytet 1)
  "description": "...",            // searchable (priorytet 2)
  "sku": "ABC-123",                // atrybut
  "ean": "5901234123457",          // atrybut
  "brand": "Alpina",               // filterable
  "category": "obuwie",            // filterable
  "price": 399.0,                  // filterable + sortable
  "availability": "in_stock",      // filterable
  "url": "https://...",
  "image_url": "https://...",
  "_vectors": { "default": [ /* 384 floatów, L2-znormalizowane */ ] }
}
```

## Zapytanie hybrid

`semanticRatio` to nasza **alfa**: `0.0` = czysto keyword, `1.0` = czysto wektory.

```jsonc
POST /indexes/products/search
{
  "q": "ciepłe obuwie na śnieg",
  "vector": [ /* wektor zapytania z /embed/query */ ],
  "hybrid": { "semanticRatio": 0.5, "embedder": "default" },
  "limit": 20
}
```

> **Uwaga:** w Meilisearch 1.13 wyszukiwanie wektorowe jest **stabilne (GA)** —
> nie wymaga flagi `vectorStore` w `experimental-features`.

Tę logikę (embed zapytania → hybrid → kształtowanie odpowiedzi, bramki
keyword-only dla SKU/EAN i krótkich fraz) zamknie gateway w następnej sekcji
Fazy 1.
