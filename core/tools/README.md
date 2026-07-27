# Tools — narzędzia dev/QA rdzenia

Trzy narzędzia do **oceny i weryfikacji** działającego rdzenia. To **nie jest
serwis** (brak Dockerfile) — to skrypty uruchamiane z hosta (głównie biblioteka
standardowa), czytające `.env` i strzelające po HTTP w podniesione role.
Świadomie **nie wchodzą do obrazu** (`core/.dockerignore`): u klienta
self-hosted nie mają czego robić.

| Ścieżka | Co robi |
|---------|---------|
| [`eval/`](./eval/) | Jakość wyszukiwania: 52 zapytania PL, hybrid vs keyword obok siebie (ocena ręczna) |
| [`bench.py`](./bench.py) | Latencja roli `embed`: p50 / p95 / p99 na serii zapytań |
| [`verify_isolation.py`](./verify_isolation.py) | Izolacja multi-merchant (Faza 2): klucz A nigdy nie zwraca danych B |

```bash
make eval              # wymaga zapełnionego indeksu i roli gateway
make bench             # wymaga roli embed (port z EMBED_PORT)
make verify-isolation  # powtarzalny test izolacji (sprząta po sobie)
```

## Czego tu nie ma

- **Init indeksu Meili** — to krok deploymentu, więc `setup_index.py` +
  `settings.json` żyją w [`infra/meili/`](../../infra/meili/).
- **Eksport modelu do ONNX** — to krok *build-time*, wołany ze stage'u builder
  w `Dockerfile`, więc został w [`../scripts/`](../scripts/).

> Folder nazywał się wcześniej `engine/` („warstwa silnika": konfiguracja Meili +
> ewaluacja). Po rozcięciu część meilisearchowa wyszła do `infra/`, więc nazwa
> przestała cokolwiek opisywać — zostały same narzędzia. Ewentualna migracja na
> inny silnik (patrz [`plan.md`](../../plan.md)) dotknie tego folderu
> i `app/clients.py`, a warstwa embeddingu (rola `embed`) zostanie nietknięta.
