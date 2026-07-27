# Indeks Meilisearch — init silnika

Konfiguracja indeksu produktów dla wyszukiwania hybrid. Init silnika to **krok
deploymentu**, dlatego skrypt mieszka w `infra/`, a nie w kodzie aplikacji.

> Indeksy merchantów (`merchant_{id}_products`) provisionuje w runtime rola
> `gateway` (`core/app/provisioning.py`) — ustawienia tam są mirrorem
> [`settings.json`](./settings.json). Ten skrypt obsługuje indeks wskazany
> z linii poleceń (domyślnie seed `products` z Fazy 1).

## Konfiguracja

```bash
make meili-setup     # utworzenie + ustawienia indeksu `products` (idempotentne)
make meili-show      # podgląd aktualnych ustawień

# wskazany indeks:
python3 infra/meili/setup_index.py merchant_7_products
```

Skrypt czyta `.env` (`MEILI_MASTER_KEY`, `MEILI_PORT`, `EMBED_DIM`); nazwa indeksu
jest argumentem pozycyjnym, nie zmienną środowiskową — od Fazy 2 indeks jest per
merchant, więc jedna globalna nazwa straciła sens.

## Schemat dokumentu

`primaryKey: id`. Wektor liczy rola **`embed`** rdzenia (tryb „user-provided") —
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
keyword-only dla SKU/EAN i krótkich fraz) zamyka rola `gateway` —
patrz [`core/README.md`](../../core/README.md).
