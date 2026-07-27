# Panel — panel klienta (jeszcze nie zaimplementowany)

Warstwa, która różnicuje produkt od „samego API": konfiguracja wyszukiwania,
merchandising i analityka per merchant. Pełny projekt: [`plan.md`](./plan.md) (dawna Faza 4).

> Folder celowo pusty (placeholder na serwis — patrz [`plan.md`](./plan.md)).

## Zarys (z planu)

- **Konfiguracja wyszukiwania** — suwak alfa (`semanticRatio`) per merchant, słownik
  **synonimów** (domenowy, per-indeks), reguły rankingowe, profil mapowania.
- **Merchandising** — pin / boost / hide per fraza (reranking po stronie gatewaya;
  Meili nie ma reguł per-fraza tak bogatych jak OpenSearch).
- **Analityka** — logowanie zapytań, **zero-result queries**, top frazy, dashboard.
- **Rygorystyczna ewaluacja jakości** — precision@k / nDCG / sweep alfy (dług
  z Fazy 1), **per-domena**.

Auth panelu (sesje / JWT) oddzielony od kluczy API merchanta.

## Planowany stack

Frontend panelu (logowanie merchanta, layout) + API konfiguracyjne. Stack frontu do
ustalenia; spójność z resztą (FastAPI po stronie API) preferowana.
