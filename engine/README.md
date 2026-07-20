# Engine — warstwa silnika wyszukiwania

Skrypty operacyjne wokół silnika **Meilisearch**: konfiguracja indeksu i pomiar
jakości wyszukiwania. To **nie jest serwis** (brak Dockerfile) — to narzędzia
uruchamiane z hosta, czytające `.env`.

> Nazwa `engine` celowo abstrahuje od konkretnego silnika. Dziś to Meilisearch;
> gdyby przyszła migracja na OpenSearch (patrz [`plan.md`](../plan.md)), ten folder
> dostaje nowy provider, a warstwa embeddingu (`vectorizer/`) zostaje nietknięta.

## Struktura

| Podfolder | Opis |
|-----------|------|
| [`meili/`](./meili/) | Konfiguracja indeksu produktów — idempotentny setup + ustawienia (searchable/filterable/sortable + embedder) |
| [`eval/`](./eval/)   | Ewaluacja jakości: hybrid vs keyword na zapytaniach PL |

## Szybki start

```bash
make meili-setup   # utworzenie indeksu + ustawienia (idempotentne)
make meili-show    # podgląd aktualnych ustawień
make eval          # porównanie hybrid vs keyword (wymaga zapełnionego indeksu)
```

Szczegóły w README podfolderów.
