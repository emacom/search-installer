# Indexer — Sync Worker (Faza 3, jeszcze nie zaimplementowany)

Worker self-service indexingu: przyjmuje **paczki produktów (push)**, mapuje
**dowolny XML klienta** na nasz schemat, liczy wektory i upsertuje do indeksu
merchanta. Pełny projekt: sekcja **Faza 3** w [`plan.md`](../plan.md).

> Folder celowo pusty (placeholder na serwis Fazy 3). Initial import katalogu robił
> wcześniej jednorazowy loader (usunięty) — jego logika (parse → batch-embed →
> upsert) odrodzi się tutaj jako automatyczny worker na kolejce.

## Zarys (z planu)

- **Silnik mapowania (rdzeń)** — generyczny: profil mapowania (`item_path`, XPath
  liczony względem elementu produktu, transformacje `type`/`split`/`map`/`bucket`,
  `embed_text`). Formaty (Ceneo, Google, Magento) to **zapisane profile**, nie
  osobne parsery.
- **Pola własne (custom fields)** — dowolne atrybuty klienta → `attributes.*`,
  domyślnie searchable do wspólnego `attributes_text`. Różni klienci = różne pola
  własne = różne indeksy.
- **Push batch** — `POST /ingest/batch` (paczka XML + `mapping_id` lub gotowy JSON)
  → kolejka (Redis + RQ) → worker → upsert do indeksu merchanta;
  `GET /ingest/jobs/{id}` zwraca status + raport.
- **Podgląd mapowania** — `POST /mappings/{id}/preview` (próbka XML → zmapowane
  produkty + nierozwiązane pola), **bez dotykania indeksu**.
- **Usuwanie** — jawna paczka delete; sync token / generacja jako późniejsze
  ulepszenie.

## Planowany stack

FastAPI (API ingestu i mapowań) + Redis + RQ (kolejka) + worker konsumujący
**zmapowane rekordy (JSON wewnętrzny)**, wołający `vectorizer` (`/embed/batch`)
i Meilisearch (upsert). Ten sam rdzeń ingestu wykorzysta moduł Magento z Fazy 5.
