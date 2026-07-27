# Infra — warstwa deploymentu

Wszystko, co potrzebne do **postawienia instalacji**, i **nic** z kodu aplikacji.
Folder jest przygotowany pod przyszły `git subtree split` do publicznego repo
instalatora (klient dostaje instalator + obrazy z prywatnego rejestru, nie źródła).

## Zawartość

| Ścieżka | Opis |
|---------|------|
| [`meili/`](./meili/) | Init silnika: idempotentny `setup_index.py` + deklaratywne `settings.json` |

## Co tu dojdzie (Faza 7)

- `docker-compose.yml` produkcyjny (obrazy z rejestru, bez `build:`)
- `install.sh` — idempotentny instalator (`git pull && ./install.sh`)
- `.env.example` produkcyjny, bloki reverse proxy, skrypty backupu

Szczegóły: „Faza 7 — Dystrybucja obrazów i instalacja (self-hosted)" w
[`plan.md`](../plan.md).

## Granica

Kod aplikacji jest w [`core/`](../core/) (Python, obraz `search-core`) i `panel/`
(PHP/Symfony, obraz `search-panel`). Do `infra/` **nie wkładamy** modułów
importowanych w runtime — inaczej subtree split przestanie być możliwy.
