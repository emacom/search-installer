# Plan — dystrybucja obrazów i instalacja (dawna Faza 7)

> Wydzielone z głównego [`plan.md`](../plan.md) — roadmapa rdzenia jest w [`core/plan.md`](../core/plan.md).
> **Decyzje bazowe** (dwa obrazy / jedna wersja, monorepo, rejestr, model biznesowy,
> tryby wdrożenia) zostały w głównym planie jako **zasady przekrojowe** — tu jest ich
> **wykonanie**. Panel: [`panel/plan.md`](../panel/plan.md).

**Cel:** wydawanie dwóch obrazów pod jedną wersją i idempotentny instalator, który klient
self-hosted uruchamia i aktualizuje jedną komendą.
**Ryzyko: INŻYNIERYJNE/OPERACYJNE.**
**Zależności:** Faza 2 (Alembic — wciąż `create_all`, [`core/plan.md`](../core/plan.md)), panel jako drugi obraz ([`panel/plan.md`](../panel/plan.md)).

---

## Scalenie rdzenia w jeden obraz „core, wiele ról" (ZROBIONE — przed Fazą 3)
> Decyzja: scalamy zanim powstanie worker — worker piszemy od razu jako rolę wspólnego obrazu, nie osobny serwis.
> **Wykonane:** repo to `core/` (pakiet `app/` z podpakietami ról) + `infra/` + `panel/`; `vectorizer/`, `gateway/` i `indexer/` zniknęły. Została sama rola `worker` bez jobów — te są zakresem Fazy 3.
> **Rozstrzygnięcia #1–3 (sesja dystrybucyjna):** dispatch przez `entrypoint.sh`; nazwy obrazów `search-core`/`search-panel`; worker woła rolę `embed` po sieci (nie liczy in-process).
- [x] Multi-stage `Dockerfile` dla `search-core`: stage builder (PyTorch → eksport ONNX) → runtime z ONNX + gateway (httpx/sqlalchemy/asyncpg) + worker (RQ), wspólny `requirements.txt`, model wbudowany w obraz
- [x] Dispatch ról przez `entrypoint.sh` (`docker run search-core gateway|embed|worker`, plus `sh` do diagnostyki) — jeden interfejs w compose / gołym Dockerze / k8s, miejsce na wspólny pre-flight (czekanie na DB/Meili) oznaczone komentarzem (dziś kolejność wstawania pilnują healthchecki `depends_on`). Mapowanie: `gateway`→`uvicorn app.gateway.main:app --proxy-headers`, `embed`→`uvicorn app.embed.main:app`, `worker`→`rq worker` (pakiet w obrazie nazywa się `app`, nie `core` — folder repo `core/` + pakiet `app/`, bez podwójnego `core/core/`)
- [x] `docker-compose.yml`: trzy serwisy z **tego samego** `image: ${REGISTRY}/search-core:${VERSION}`, różniące się tylko `command:` (rolą, np. `["gateway"]`); wspólne env przez YAML-owy anchor, `HEALTHCHECK` świadomie NIE w obrazie (różny `start_period` gateway/embed, worker nie serwuje HTTP)
- [~] **Worker liczy embeddingi wołając rolę `embed` po sieci (ssnet)** — jak gateway; jedna kopia modelu w RAM, jedna powierzchnia inferencji, embed skalowalny niezależnie. Niedostępny embed → retry joba (RQ, backoff — już w Fazie 3). *Architektura gotowa: `EmbedClient` w `core/app/clients.py`, worker wstaje jako rola i czeka na kolejce `ingest`; joby (i backoff) dojdą w Fazie 3.*
- [x] Gateway startowany z `--proxy-headers` (w `entrypoint.sh`); `--forwarded-allow-ips` do dokręcenia przy realnym proxy klienta (TLS terminowany u klienta)
- [ ] Konwencja portów: gateway 8000, panel 8001 (pod `/api` i `/panel` jednej domeny)

## CI / release
- [ ] Tag `vX.Y.Z` w gicie → CI buduje i pushuje **komplet** (`search-core` + `search-panel`) pod tym samym tagiem
- [ ] Path filters (osobne ścieżki build dla `core/` i `panel/`)
- [ ] Push do GHCR; `${REGISTRY}` jako zmienna (migracja na Harbor bez zmiany kodu)

## install.sh (idempotentny — instaluje i aktualizuje tą samą komendą: `git pull && ./install.sh`)
- [ ] Walidacja środowiska (próg RAM — policzyć realny floor: Meili + 3× core + panel + PG)
- [ ] Detekcja **fresh vs update** po obecności wolumenów
- [ ] Generowanie sekretów (`MEILI_MASTER_KEY`, `ADMIN_API_KEY`, `POSTGRES_PASSWORD`, `APP_SECRET` panelu) → `.env`
- [ ] `docker compose pull` obu obrazów z prywatnego rejestru (wymaga zalogowanego tokenu klienta) + oficjalnych
- [ ] Backup przed migracją (dump Postgres + snapshot Meili) — **tylko update**
- [ ] Dwie migracje: Alembic (core) + Doctrine (panel), obie addytywne/expand-contract
- [ ] Init Meili (ustawienia indeksu z [`meili/`](./meili/))
- [ ] Założenie pierwszego tenanta — **tylko fresh**
- [ ] Update = pull nowego obrazu + nowe migracje, dane nietknięte
- [ ] Produkcyjny `docker-compose.yml` (obrazy z rejestru, bez `build:`) + produkcyjny `.env.example` + gotowe bloki reverse proxy

## Operacje produkcyjne
> Przeniesione z usuniętej Fazy 6 — nie miały nic wspólnego z billingiem.
> Dotyczy głównie trybu **SaaS** (hosting u nas); w **self-hosted** TLS i reverse
> proxy należą do klienta, a backupy robi `install.sh` + harmonogram u niego.
- [ ] Przeniesienie z lokalnego Dockera na serwer (Hetzner / OVH PL) — **tylko SaaS**
- [ ] TLS + reverse proxy (Caddy / nginx) — **tylko SaaS** (self-hosted: proxy po stronie klienta)
- [ ] Snapshoty / dumps Meilisearch kopiowane do S3-compatible (np. Backblaze B2)
- [ ] Backupy PostgreSQL (cykliczne, nie tylko przed migracją)
- [ ] Monitoring (uptime, latencja, błędy)

## Ochrona i model biznesowy (egzekwowanie)
- [ ] Prywatny rejestr jako bramka pobrania: token GHCR per klient, proces wystawiania / odnowienia / unieważnienia przy braku płatności
- [ ] EULA jako bramka prawna (treść — do przygotowania przed pierwszym płacącym self-hosted)

## Weryfikacja
- [ ] Fresh install na czystej maszynie: jedna komenda → działający stack + pierwszy tenant
- [ ] Update (`git pull && ./install.sh`): nowe obrazy + migracje, dane zachowane, backup zrobiony
- [ ] Unieważnienie tokenu → klient nie pobiera nowej wersji, ale istniejąca instalacja działa dalej

---

## Otwarte (odłożone)

- [ ] Schemat wersjonowania i kolejność update (down → migrate → up?), dyscyplina expand/contract
- [ ] Onboarding pierwszego tenanta: interaktywnie w `install.sh` czy z panelu
- [ ] Rotacja sekretów, próg RAM (liczba), proces wystawiania tokenów GHCR, treść EULA
- [ ] Harbor zamiast GHCR — dopiero gdy zarządzanie dostępem per klient zaboli
- [ ] Build all-in-one (supervisor) na demo/PoC — świadomie odłożone
