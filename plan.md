# Plan wdrożenia — silnik wyszukiwania hybrydowego dla e-commerce (PL)
 
> Dokument roboczy. Wdrożenie zaczyna się **lokalnie** (Docker / docker-compose), faza po fazie.
> Nisza docelowa: **Magento 2 / Hyva**, segment B2B. Wyróżnik: jakość hybrid PL + merchandising + self-service onboarding.
> Integracja po stronie klienta przez API — moduł Magento i komponent Hyva są **poza zakresem** (patrz „Fazy 5 i 6 — USUNIĘTE").
> Stack rdzenia: **Meilisearch** (hybrid keyword + wektory, embeddery „user-provided") · **FastAPI** · **sentence-transformers (MiniLM, CPU)** · **Redis** · **PostgreSQL**.
>
> **Uwaga o wyborze silnika:** na start jedziemy na Meilisearch (Rust, lekki, ułamek RAM OpenSearcha, hybrid + facety out-of-the-box). Świadomie rezygnujemy z głębokiego tuningu fuzji i zaawansowanego merchandisingu, które daje OpenSearch. **Bramka decyzyjna po Fazie 1 / pracach nad panelem:** jeśli jakość lub potrzeby merchandisingu przerosną Meilisearch → migracja na OpenSearch. Embeddingi liczymy sami (rola `embed` + ONNX), Meilisearch dostaje gotowe wektory — dzięki temu sam silnik jest wymienny bez ruszania warstwy embeddingu.
 
---
 
## Gdzie jest co (plan jest rozdzielony)

Ten plik trzyma **zasady przekrojowe** (obowiązują wszędzie), wątek dem/GTM i notatki
techniczne. Roadmapy trzech obszarów mieszkają przy kodzie, który opisują:

| Plan | Zakres | Dawniej |
|------|--------|---------|
| [`core/plan.md`](./core/plan.md) | Rdzeń: środowisko lokalne, silnik hybrid, multi-merchant, ingest, jakość wyszukiwania | Fazy 0–3 |
| [`panel/plan.md`](./panel/plan.md) | Panel klienta: konfiguracja wyszukiwania, merchandising, analityka | Faza 4 |
| [`infra/plan.md`](./infra/plan.md) | Dystrybucja obrazów, CI/release, `install.sh`, operacje produkcyjne | Faza 7 |

Zasady przekrojowe poniżej **obowiązują we wszystkich trzech** — decyzje bazowe (dwa obrazy /
jedna wersja, monorepo, rejestr, model biznesowy, tryby wdrożenia) zostają tutaj, ich wykonanie
jest w tamtych plikach.

---

## Zasady przekrojowe (obowiązują we wszystkich fazach)
 
- [ ] Cała praca lokalnie w kontenerach — nic nie instalujemy „na goło" na hoście poza Dockerem
- [ ] Jeden plik `.env` na sekrety, nigdy nie commitowany (dodać do `.gitignore`)
- [ ] Każdy serwis = osobny katalog + własny `Dockerfile`
- [ ] Kod w repo Git od pierwszego commita, sensowne commity per checkbox/grupa
- [ ] Nigdy nie wystawiamy Meilisearcha publicznie — jedyny publiczny punkt to API Gateway
- [ ] SKU/EAN i krótkie zapytania (<3 słowa) → ścieżka keyword-only (bramki w gateway)
- [ ] **Rdzeń domenowo-agnostyczny**: system obsługuje dowolne katalogi (buty, AGD/RTV, narzędzia, meble, kartony…), nie tylko jedną branżę. Każdy merchant ma **własny indeks i własne pola własne (custom fields)** — schemat atrybutów różni się per klient. Żadnych założeń o domenie w kodzie rdzenia
- [ ] **Konfiguracja zależna od domeny jest per-merchant, nie globalna**: pola własne, słownik synonimów (Meili per-indeks), reguły `bucket`, alfa (`semanticRatio`) i zestawy ewaluacyjne — definiowane per merchant/preset, liczone z profilu mapowania

### Model dystrybucji i architektura obrazów (decyzja przekrojowa)
> Ustalenia z sesji dystrybucyjnej. Dotyczą całego projektu; ich wykonanie w [`infra/plan.md`](./infra/plan.md).

- [ ] **Dwa obrazy, jedna wersja.** `search-core` (rdzeń Python: role `gateway` + `embed` + `worker` z **jednego** obrazu, wzorzec „one image, many roles" à la Sentry) i `search-panel` (PHP/Symfony, osobny obraz — inny runtime). Oba wydawane pod **tym samym tagiem** `vX.Y.Z`. Odrzucone: jeden gruby obraz Python+PHP (anti-pattern), all-in-one z supervisorem (tylko ewentualnie osobny build na demo/PoC).
- [x] **Meili / Redis / Postgres = oficjalne obrazy** — nigdy nie pakujemy ich do siebie (już tak jest w compose).
- [x] **Repozytorium: monorepo** `core/` + `panel/` + `infra/` z twardą granicą katalogów (zrobione: `gateway/` + `vectorizer/` scalone w `core/`, folder `indexer/` zniknął — worker jest rolą rdzenia). `core/` scala dzisiejsze `gateway/` + `vectorizer/` + worker (Faza 3 — [`core/plan.md`](./core/plan.md)). `infra/` = warstwa deploymentu (compose produkcyjny, `install.sh`, `.env.example`, bloki proxy, backupy), przygotowana pod przyszły `git subtree split` do publicznego repo instalatora — **bez kodu aplikacji**.
- [x] **Podział `engine/`:** `setup_index.py` + `settings.json` (init Meili = krok deploymentu) → `infra/meili/`; `eval/` + `verify_isolation.py` (narzędzia dev/QA, nie jadą do klienta) → `core/tools/` (w planie było `core/engine/`; nazwa `engine` po rozcięciu przestała cokolwiek znaczyć, bo część meilisearchowa wyszła do `infra/`).
- [ ] **Sieć: bez naszego proxy w pakiecie.** Aplikacja binduje porty na `127.0.0.1`; TLS + routing należą do klienta (nginx / Cloudflare / Traefik — jego wybór). Jedna domena, dwie ścieżki: `/api` → gateway:8000, `/panel` → panel:8001 (eliminuje CORS). Do zrobienia po naszej stronie: gateway z `--proxy-headers`, gotowe bloki proxy w README.
- [x] **`image: ${REGISTRY}/...` jako zmienna, nie hardcode** — od teraz (dev compose: `${REGISTRY:-local}/search-core:${VERSION:-dev}`). Migracja rejestru = jedna linijka. Compose produkcyjny robi `pull`; `build:` zostaje w `docker-compose.override.yml` (dev).
- [ ] **Rejestr: start GHCR** (kod na GitHubie, obraz obok, CI pushuje natywnie, dostęp per klient przez token). Brak płatności → unieważnienie tokenu → klient nie pobierze nowej wersji. Migracja na **Harbor** dopiero gdy zarządzanie dostępem per klient zaboli (robotic accounts).
- [ ] **Model biznesowy: płatność za dostęp do aktualizacji, nie za prawo działania.** Świadoma rezygnacja z licencji runtime (rejestr egzekwuje tylko „rok aktualizacji", nie „rok działania" — obraz raz pobrany działa wiecznie). Klient bez odnowienia = zamrożony na ostatnim obrazie. Ochrona = **prywatny rejestr (bramka pobrania) + EULA (bramka prawna)**. Licencję runtime dokładamy dopiero, gdy nadużycia realnie zabolą.
- [ ] **Dwa tryby wdrożenia:** **SaaS** (my hostujemy — klient dostaje klucz API i woła `/search` z własnej integracji, instalatora nie dotyka) i **self-hosted** (klient hostuje — repo, `install.sh`, własne proxy, dostęp do rejestru). Roadmapa techniczna obsługuje oba; różnice deploymentowe rozdzielone jawnie.
---
 
## Fazy 5 i 6 — USUNIĘTE (decyzja 2026-07-27)

> **Nie robimy modułów ani pluginów** (moduł Magento 2, komponent Hyva, push API jako
> ich fundament) — *na razie*; temat może wrócić, treść jest w historii gita
> (`git show 80eeeff^:plan.md`). **Rezygnujemy z billingu** (płatności, plany, trial,
> faktury) — to decyzja, nie odłożenie.
>
> Co z tych faz **przeżyło i gdzie jest**: operacje produkcyjne (backupy Meili/PG,
> monitoring, TLS + serwer w trybie SaaS) → [`infra/plan.md`](./infra/plan.md); strona
> produktowa i onboarding pierwszego klienta → **Dema i materiały GTM** (niżej). Push API z Fazy 5 skasowane jako
> zbędne — `POST /ingest` z Fazy 3 ([`core/plan.md`](./core/plan.md)) pokrywa upsert i usuwanie paczek.
>
> Numeracja pozostałych faz **bez zmian** — jest cytowana w README, commitach i notatkach;
> przenumerowanie kosztowałoby więcej niż luka. Fazy 0–4 i 7 nie zniknęły, tylko wyprowadziły
> się do własnych plików (patrz „Gdzie jest co" na początku).

---

## Dema i materiały GTM (wątek równoległy, nieblokujący roadmapy)

**Cel:** materiały sprzedażowe/lead-magnety pokazujące przewagę silnika. Wątek **równoległy** do
roadmapy technicznej — nie blokuje faz, ale ma zależności od nich. Dwa różne narzędzia o różnym
celu, koszcie i momencie w czasie — świadomie rozdzielone.

> **⚠️ Zasada (cały projekt, nie tylko dema): NIE komplikujemy. BEZ rate limitingu.**
> Żadnego throttlingu per klucz/IP, kwot zapytań ani limitów miesięcznych — ani w gatewayu,
> ani w publicznym sandboxie. Jedyne „limity" jakie zostają to twarde zabezpieczenia przed
> awarią (rozmiar pliku/paczki → OOM, „pierwsze N ofert" w demie → CPU) oraz TTL indeksu
> demo. To są ochrony przed zasobami, nie miarkowanie ruchu. Jeśli kiedyś realnie zaboli
> abuse — wrócimy do tematu, nie wcześniej.

### Demo A — film porównawczy: natywne Magento/PrestaShop vs nasz silnik
> Asset **sprzedażowy**, nie produkt. Film, bo: uczciwe live-demo wymaga postawienia realnych
> instancji z tym samym katalogiem (kruche), a film pozwala uczciwie dobrać reprezentatywne
> zapytania. **Można nagrać już teraz** — silnik działa na realnym katalogu Ceneo 89k, nie
> wymaga Fazy 3 ani panelu.
- [ ] Postawić PrestaShop/Magento demo z katalogiem zbliżonym do Ceneo (armatura) — ten sam zbiór produktów po obu stronach
- [ ] Dobrać zestaw zapytań pokazujących przewagę: synonimy, literówki/brak diakrytyków, intencyjne (np. „gdzie usiąść w toalecie"→deska sedesowa — zwalidowane w Fazie 1)
- [ ] **Uczciwość porównania = warunek konieczny**: ten sam katalog, natywne wyszukiwarki w konfiguracji domyślnej, jawnie powiedziane jakie. Ustawka wykryta = utrata wiarygodności
- [ ] Nagranie side-by-side + montaż; wersja krótka (social) + dłuższa (strona produktowa)

### Demo B — interaktywny sandbox „wrzuć swój XML, testuj na swoich danych"
> Najsilniejszy lead-magnet w niszy (klient widzi **własny** katalog). Technicznie **to jest
> Faza 3** (mapowanie + ingest + indeks-per-merchant) z cienką publiczną skórką — **nie budować
> jako jednorazówki**. Wymagania niefunkcjonalne wpięte w projekt Fazy 3 (patrz nota tam).
- [ ] Publiczny endpoint upload XML (bez konta) → preset mapowania (Ceneo/Google) → indeks **efemeryczny z TTL**
- [ ] Limit „pierwsze N ofert" (np. 500–1000) — embedding całego feedu na każde wrzucenie zabije CPU
- [ ] Limit rozmiaru pliku (ochrona przed OOM) — **bez** rate limitingu po IP (świadomie, patrz zasada na początku tej sekcji)
- [ ] Auto-kasowanie indeksu demo po TTL (koszt + RODO na cudzych danych)
- [ ] Minimalne UI: pole wyszukiwania + wyniki (reużycie ścieżki `/search`)
- [ ] (Opcjonalnie) suwak alfa na żywo, by pokazać hybrid vs keyword na własnych danych

### Materiały i pierwszy klient
> Przeniesione z usuniętej Fazy 6 (część go-to-market, nie billing).
- [ ] Strona produktowa z naciskiem na niszę Magento/Hyva
- [ ] Dokumentacja integracji: jak podłączyć `/search` bez naszego modułu (klucz API, przykłady zapytań)
- [ ] Onboarding pierwszego płacącego klienta

### Sekwencja
- Demo A → możliwe **teraz**, równolegle do Fazy 2.
- Demo B → **po Fazie 3** (wyrasta z niej; nie budować przed nią, by nie pisać logiki ingestu dwa razy).

---

## Kolejność krytyczna (podsumowanie ryzyk)
 
| Faza | Rodzaj ryzyka | Co walidujesz | Plan |
|------|---------------|---------------|------|
| **1** | Produktowe | Czy hybrid PL na Meilisearch jest dość dobry? (zwalidowane) | [`core/plan.md`](./core/plan.md) |
| **3** | Operacyjne | Czy onboarding skaluje się bez Ciebie? | [`core/plan.md`](./core/plan.md) |
| 2 | Inżynieryjne | Wykonalne, znasz wzorce (zrobione) | [`core/plan.md`](./core/plan.md) |
| panel | Inżynieryjne | Wykonalne, znasz wzorce | [`panel/plan.md`](./panel/plan.md) |
| infra | Inżynieryjne/operacyjne | Instalacja i update u klienta | [`infra/plan.md`](./infra/plan.md) |
 
> Fazy 1 i 3 zwaliduj najwcześniej. Reszta to inżynieria, którą umiesz zrobić.
 
---
 
## Notatki techniczne do zapamiętania
 
- Meilisearch: lekki (Rust), brak JVM/heapu — ułamek RAM OpenSearcha; brak wymogu `vm.max_map_count`
- Meilisearch trzyma dane na dysku (LMDB) — liczy się szybki SSD/NVMe, nie ogromny RAM
- Embeddingi liczymy sami (tryb „user-provided") — Meilisearch dostaje gotowe wektory 384-wym.
- Model MiniLM: ~0,5 GB RAM na proces roli `embed` (ONNX Runtime, bez overheadu PyTorcha w runtime)
- ONNX Runtime dla obu ścieżek (`/embed/query` i `/embed/batch`) — jeden silnik; PyTorch tylko build-time do eksportu `.onnx`
- Embedding skaluje się poziomo (serwis bezstanowy) — repliki przy wzroście ruchu
- Reindeks NIGDY w ścieżce zapytania — zawsze przez kolejkę
- Lokalnie wystarczy 3–4 GB RAM dla Dockera (Meilisearch + Embed + Redis + Postgres)
- **Granica Meilisearch:** głęboki tuning fuzji i merchandising per fraza są płytsze niż w OpenSearch — gdy zaczną uwierać, to sygnał do migracji
- Warstwa embeddingu jest niezależna od silnika → ewentualna migracja Meilisearch → OpenSearch nie rusza roli `embed`
