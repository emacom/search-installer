# Plan wdrożenia — silnik wyszukiwania hybrydowego dla e-commerce (PL)
 
> Dokument roboczy. Wdrożenie zaczyna się **lokalnie** (Docker / docker-compose), faza po fazie.
> Nisza docelowa: **Magento 2 / Hyva**, segment B2B. Wyróżnik: głęboka integracja Magento + hybrid + merchandising.
> Stack rdzenia: **Meilisearch** (hybrid keyword + wektory, embeddery „user-provided") · **FastAPI** · **sentence-transformers (MiniLM, CPU)** · **Redis** · **PostgreSQL**.
>
> **Uwaga o wyborze silnika:** na start jedziemy na Meilisearch (Rust, lekki, ułamek RAM OpenSearcha, hybrid + facety out-of-the-box). Świadomie rezygnujemy z głębokiego tuningu fuzji i zaawansowanego merchandisingu, które daje OpenSearch. **Bramka decyzyjna po Fazie 1/4:** jeśli jakość lub potrzeby merchandisingu przerosną Meilisearch → migracja na OpenSearch. Embeddingi liczymy sami (własny Vectorizer + ONNX), Meilisearch dostaje gotowe wektory — dzięki temu sam silnik jest wymienny bez ruszania warstwy embeddingu.
 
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
> Ustalenia z sesji dystrybucyjnej. Dotyczą całego projektu; szczegóły operacyjne w „Faza 7 — Dystrybucja i self-hosted".

- [ ] **Dwa obrazy, jedna wersja.** `search-core` (rdzeń Python: role `gateway` + `embed` + `worker` z **jednego** obrazu, wzorzec „one image, many roles" à la Sentry) i `search-panel` (PHP/Symfony, osobny obraz — inny runtime). Oba wydawane pod **tym samym tagiem** `vX.Y.Z`. Odrzucone: jeden gruby obraz Python+PHP (anti-pattern), all-in-one z supervisorem (tylko ewentualnie osobny build na demo/PoC).
- [x] **Meili / Redis / Postgres = oficjalne obrazy** — nigdy nie pakujemy ich do siebie (już tak jest w compose).
- [x] **Repozytorium: monorepo** `core/` + `panel/` + `infra/` z twardą granicą katalogów (zrobione: `gateway/` + `vectorizer/` scalone w `core/`, folder `indexer/` zniknął — worker jest rolą rdzenia). `core/` scala dzisiejsze `gateway/` + `vectorizer/` + worker (Faza 3). `infra/` = warstwa deploymentu (compose produkcyjny, `install.sh`, `.env.example`, bloki proxy, backupy), przygotowana pod przyszły `git subtree split` do publicznego repo instalatora — **bez kodu aplikacji**.
- [x] **Podział `engine/`:** `setup_index.py` + `settings.json` (init Meili = krok deploymentu) → `infra/meili/`; `eval/` + `verify_isolation.py` (narzędzia dev/QA, nie jadą do klienta) → `core/tools/` (w planie było `core/engine/`; nazwa `engine` po rozcięciu przestała cokolwiek znaczyć, bo część meilisearchowa wyszła do `infra/`).
- [ ] **Sieć: bez naszego proxy w pakiecie.** Aplikacja binduje porty na `127.0.0.1`; TLS + routing należą do klienta (nginx / Cloudflare / Traefik — jego wybór). Jedna domena, dwie ścieżki: `/api` → gateway:8000, `/panel` → panel:8001 (eliminuje CORS). Do zrobienia po naszej stronie: gateway z `--proxy-headers`, gotowe bloki proxy w README.
- [x] **`image: ${REGISTRY}/...` jako zmienna, nie hardcode** — od teraz (dev compose: `${REGISTRY:-local}/search-core:${VERSION:-dev}`). Migracja rejestru = jedna linijka. Compose produkcyjny robi `pull`; `build:` zostaje w `docker-compose.override.yml` (dev).
- [ ] **Rejestr: start GHCR** (kod na GitHubie, obraz obok, CI pushuje natywnie, dostęp per klient przez token). Brak płatności → unieważnienie tokenu → klient nie pobierze nowej wersji. Migracja na **Harbor** dopiero gdy zarządzanie dostępem per klient zaboli (robotic accounts).
- [ ] **Model biznesowy: płatność za dostęp do aktualizacji, nie za prawo działania.** Świadoma rezygnacja z licencji runtime (rejestr egzekwuje tylko „rok aktualizacji", nie „rok działania" — obraz raz pobrany działa wiecznie). Klient bez odnowienia = zamrożony na ostatnim obrazie. Ochrona = **prywatny rejestr (bramka pobrania) + EULA (bramka prawna)**. Licencję runtime dokładamy dopiero, gdy nadużycia realnie zabolą.
- [ ] **Dwa tryby wdrożenia:** **SaaS** (my hostujemy — klient dostaje klucz API, wkleja w moduł Magento, instalatora nie dotyka) i **self-hosted** (klient hostuje — repo, `install.sh`, własne proxy, dostęp do rejestru). Roadmapa techniczna obsługuje oba; różnice deploymentowe rozdzielone jawnie.
---
 
## Faza 0 — Fundament lokalny (Docker)
 
**Cel:** działające środowisko deweloperskie, w którym wszystkie serwisy wstają jednym poleceniem.
 
### Przygotowanie hosta
- [x] Zainstalować Docker Desktop / Docker Engine + docker-compose (Engine 27.3.1, Compose v2.29.7)
- [x] Sprawdzić dostępny RAM dla Dockera (Meilisearch jest lekki — wystarczy 3–4 GB na start)
  - (Brak wymogu `vm.max_map_count` — to był warunek OpenSearcha, Meilisearch go nie ma)
### Szkielet repo
- [x] Utworzyć strukturę katalogów (`gateway/`, `vectorizer/`, `indexer/`, `panel/`, `engine/`) — *zastąpione scaleniem rdzenia: dziś `core/` + `infra/` + `panel/`, patrz Faza 7*
- [x] `docker-compose.yml` z serwisami: `meilisearch`, `redis`, `postgres` (na start)
- [x] Plik `.env.example` z listą zmiennych (bez wartości)
- [x] `Makefile` / skrypt `up`, `down`, `logs`, `reset` dla wygody
- [x] `README.md` z instrukcją „jak odpalić lokalnie"
### Weryfikacja
- [x] `docker compose up` wstaje bez błędów
- [x] Meilisearch odpowiada na `localhost:7700` (z master key) — v1.13.3
- [x] Redis i Postgres odpowiadają na portach
---
 
## Faza 1 — Rdzeń wyszukiwania (single-merchant, prywatnie)
 
**Cel:** jedno API `/search` zwraca sensowne wyniki hybrid na realnym katalogu PL.
**Ryzyko: PRODUKTOWE** — to walidujemy najwcześniej. Bez dobrej jakości PL nie ma produktu.
 
### Vectorizer
- [x] Serwis FastAPI ładujący `paraphrase-multilingual-MiniLM-L12-v2` raz przy starcie (+ warm-up)
- [x] Endpoint `POST /embed/query` (pojedyncze zapytanie, runtime)
- [x] Endpoint `POST /embed/batch` (lista tekstów, dla indeksowania)
- [x] Eksport modelu do **ONNX** + **ONNX Runtime** dla **obu** ścieżek (`/embed/query` i `/embed/batch`) — jeden silnik inference, lżejszy obraz, spójne wektory query↔katalog
- [x] Runtime na czystym `onnxruntime` + tokenizer `transformers` + pooling/normalizacja L2 w `numpy` — **bez** `sentence-transformers` w runtime (ono twardo wymaga PyTorcha, co psułoby cel „brak torcha w obrazie"). Pooling odtworzony ręcznie, ale identycznie dla obu ścieżek → spójność. Eksport ONNX robi `optimum` (build-time)
- [x] PyTorch (CPU-only) **tylko build-time** do eksportu `.onnx` — multi-stage Dockerfile: stage „builder" (torch 2.2.2 + torchvision 0.17.2 + numpy<2) → finalny obraz runtime ma tylko ONNX Runtime (bez PyTorcha)
- [x] Healthcheck `/health` (model załadowany?)
- [x] Pomiar latencji embeddingu — **osiągnięto p50 ≈ 7 ms** (cel był 15–30 ms na CPU, ONNX); `core/tools/bench.py`
### Indeks Meilisearch
- [x] Zdefiniować strukturę dokumentu: pola tekstowe (`title`, `description`), wektor (`_vectors.default`, 384 wym.), atrybuty (`sku`, `ean`, `brand`, `category`), `price`, `url`, `image_url`, `availability` — `primaryKey: id`
- [x] `searchableAttributes` z priorytetem (title > description) — kolejność = ranking
- [x] `filterableAttributes` (brand, category, price, availability) — facety i filtry; `sortableAttributes`: price
- [x] Embedder w trybie **„user-provided"** (`source: userProvided`, `dimensions: 384`) — Meilisearch przyjmuje gotowe wektory z Vectorizer, sam nie liczy
- [x] Hybrid search działa (`semanticRatio` = alfa) — zweryfikowane end-to-end: zapytanie semantyczne PL trafnie rankuje obuwie, keyword-only zwraca tylko dosłowne pokrycie. **Vector search w 1.13 jest GA — bez flagi eksperymentalnej**
- [x] (Gratis) typo-tolerance Meilisearch — `enabled` domyślnie (oneTypo≥5, twoTypos≥9 znaków)
- Konfiguracja: `infra/meili/setup_index.py` + `settings.json` (idempotentne); `make meili-setup` / `make meili-show`
### Logika wyszukiwania
- [x] Hybrid query Meilisearch: keyword + wektory w jednym zapytaniu (`semanticRatio`)
- [x] Parametr **alfa** = `semanticRatio` (waga keyword vs wektory) — sterowalny (konfig + override per żądanie)
- [x] Bramka: zapytanie <3 słowa → keyword only (`gate=short_query`)
- [x] Bramka: wykryty wzorzec SKU/EAN → keyword only (`gate=sku_ean`); `sku`+`ean` dodane do `searchableAttributes`, by exact-match po kodzie zwracał produkt
- [x] Minimalny gateway FastAPI: `POST /search` → (bramki) → embed query → Meilisearch → JSON; `/health` sprawdza embed + meili
- [x] Kształtowanie odpowiedzi (klient nie widzi Meilisearcha — czysty `ProductHit`, `_vectors`/`_rankingScore` odcięte; `score` znormalizowane)
- Gateway: rola `gateway` rdzenia (FastAPI + httpx), w compose `depends_on` healthy embed+meili, port `127.0.0.1:8080`
- Znane ograniczenie: SKU wewnątrz dłuższej frazy (np. „obudowa do GR-1024") → 0 wyników przez strategię `last` Meilisearcha; sam kod działa. Do rozważenia w merchandisingu/strojeniu.
### Dane testowe i walidacja jakości
- [x] Załadować realny katalog PL — feed Ceneo (`ceneo.xml`), **89 086 produktów** (armatura łazienkowa/kuchenna). Initial import zrobiony jednorazowym loaderem, **od tego czasu usuniętym** — logika ingestu (parse → batch-embed → upsert) przechodzi do roli `worker` rdzenia w Fazie 3
- [x] Zestaw 52 zapytań testowych w 5 kategoriach (opisowe, synonimy, literówki, intencyjne, krótkie/kody) — `core/tools/eval/queries.py`, `make eval`
- [x] Ocena ręczna hybrid vs keyword: opisowe/literówki/kody — wzorowe; synonimy — dobre (keyword+opis); intencyjne — hybrid czasem wygrywa (np. „gdzie usiąść w toalecie"→deska sedesowa)
- [x] Strojenie: `semanticRatio` 0.5→**0.2** (keyword-first; >0.2 szkodzi precyzji w tej jednorodnej domenie); naprawiona bramka SKU (wymiary 90x90/156mm/1/2 nie mylone z kodami); `sku`/`ean` searchable
- [x] **Bramka decyzyjna: jakość PL AKCEPTOWALNA** — keyword-first hybrid daje precyzyjne wyniki na realnym rozkładzie zapytań, typo-tolerance łapie nawet brak diakrytyków, semantyka = sieć recall dla zapytań naturalnych
- Znane ograniczenia: zapytania abstrakcyjne (np. „ogrzewanie"→grzejnik) nie zawsze mostkowane przy alfa 0.2 — generyczny MiniLM, bez synonimów/fine-tuningu domenowego (do rozważenia później)
- ⚠️ **`semanticRatio=0.2` i cały zestaw zapytań są specyficzne dla łazienek (jedna jednorodna domena) — NIE uogólniają się.** Inne katalogi (buty, AGD/RTV, narzędzia, meble) mogą chcieć innej alfy → alfa **per-merchant** (Faza 4), a ewaluacja **per-domena**, nie jeden globalny zestaw
- ⚠️ Walidacja była **jakościowa** (ocena „na oko", bez metryk; bramka <3 słowa maskowała test hybrid dla synonimów). Rygorystyczny pomiar (precision@k, nDCG, sweep alfy, recall) → **Faza 4 / „Rygorystyczna ewaluacja jakości"**
---
 
## Faza 2 — Obsługa wielu merchantów (multi-tenancy) + uwierzytelnianie
 
**Cel:** obsługa wielu katalogów jednocześnie, izolacja, klucze API.

> **Gdzie w kodzie (decyzja — Opcja 1):** obsługa merchantów ląduje w **rdzeniu (`core/`, rola `gateway`)**
> (jeden deploy = data plane + control plane). Per-żądanie: auth (`api_key →
> merchant_id`), routing do indeksu merchanta. Cykl życia: CRUD
> merchantów + klucze (gen/hash) + provisioning indeksu (reużywa logiki z
> `infra/meili`). Dedykowany `admin/`/`control/` wydzielimy dopiero, gdy admin
> urośnie. `panel/` (Faza 4) to UI self-service, nie zarządzanie cyklem życia.
 
### Model merchantów (PostgreSQL)
- [x] Tabela `merchants` (id, nazwa, status, plan, `index_uid`, data utworzenia) — model SQLAlchemy `core/app/models.py`
- [x] Tabela `api_keys` (hash klucza, merchant_id, status, scope, prefix) — model SQLAlchemy `core/app/models.py`
- [ ] Migracje bazy (Alembic) — na razie `create_all` w `db.py`, Alembic do zrobienia. **Awansowane z „opcjonalne" na WYMAGANE przed self-hosted:** `install.sh` w trybie update opiera się na migracjach addytywnych (expand/contract); bez Alembica nie ma idempotentnego update. Doctrine migrations (panel) to odpowiednik po stronie PHP
- [x] Mechanizm generowania i bezpiecznego hashowania kluczy API — `core/app/keys.py` (SHA-256, plaintext pokazywany raz)
### Index-per-merchant (Meilisearch)
- [x] Konwencja nazewnictwa indeksów (`merchant_{id}_products`) — pole `index_uid` + helper `Merchant.default_index_uid()`
- [x] Funkcja tworzenia indeksu z ustawieniami (searchable/filterable/embedder) przy zakładaniu merchanta — `provisioning.provision_index` + `merchants.create_merchant` (idempotentne, czeka na task Meili)
- [x] Funkcja kasowania indeksu (RODO — klient odchodzi → kasujemy) — `provisioning.deprovision_index` + `merchants.delete_merchant` (kasuje indeks + status `deleted` + revoke kluczy)
- [x] Mapowanie `merchant_id → indeks` w gateway — `merchants.index_uid_for_merchant` + `MeiliClient.search(index=…)`; `/search` routuje po `merchant.index_uid` per żądanie (wpięte z auth)
- [ ] (Opcja izolacji natywnej) Rozważyć **tenant tokens** Meilisearch (dosłowna nazwa funkcji silnika) — scoped klucze ograniczone do indeksu/filtrów, dodatkowa warstwa obrony obok gatewaya
### Auth w Gateway
- [x] Middleware: API key → merchant_id (walidacja przy każdym żądaniu) — `core/app/gateway/auth.py` (`get_merchant`); `/search` routuje po `merchant.index_uid`
- [x] Admin onboarding: `POST /admin/merchants` (chroniony `ADMIN_API_KEY`) zakłada merchanta + provisionuje indeks + wydaje pierwszy klucz; `GET /admin/merchants`, `POST /admin/merchants/{id}/keys`, `DELETE /admin/merchants/{id}` — `core/app/gateway/admin.py`. `create_merchant` z `adopt_index_uid` (przejęcie istniejącego indeksu bez reindeksu)
- [x] Sanityzacja i walidacja zapytań (Pydantic) — `SearchRequest`: `extra="forbid"`, `query` strip+niepuste+`max_length=512`, `limit` `le=max_limit`, **whitelist pól filtra** (`brand`/`category`/`price`/`availability`); ręczne checki usunięte z `main.py`
- [ ] Czytelne błędy (401 zły klucz, 400 zła fraza) — częściowo: walidacja zwraca `422` z opisem pola (Pydantic); 401 działa
- **Świadoma decyzja: BEZ rate limitingu / kwot.** Nie komplikujemy projektu — żadnego throttlingu per klucz/IP ani limitów zapytań (patrz nota w „Dema i materiały GTM")
### Weryfikacja
- [x] Dwóch testowych merchantów z osobnymi katalogami — pełna izolacja wyników (`make verify-isolation` / `core/tools/verify_isolation.py`)
- [x] Klucz merchanta A nie widzi danych merchanta B — zweryfikowane po zawartości (A nigdy nie zwraca produktów B i odwrotnie; ten sam string → rozłączne zbiory per klucz)
---
 
## Faza 3 — Self-service indexing (push + generyczne mapowanie)
 
**Cel:** klient sam definiuje, jak mapować swój XML na nasz schemat, i pushuje paczki produktów do indeksacji — bez Twojej ręcznej pracy i bez sztywnego formatu feedu.
**Ryzyko: OPERACYJNE** — to walidujemy wcześnie. Bez tego onboarding nie skaluje się dla małego zespołu.
 
> **Zasada projektowa:** silnik mapowania jest rdzeniem; formaty (Ceneo, Google, Magento)
> to tylko **zapisane profile** nad tym samym silnikiem, nie osobne parsery. Jedna maszyna
> mapująca → wiele konfiguracji. Worker zawsze konsumuje już zmapowane rekordy (JSON
> wewnętrzny) — parsowanie+mapowanie XML to etap wstępny produkujący ten JSON. Dzięki
> temu push gotowego JSON-a jest „za darmo" i to ten sam rdzeń, którego użyje moduł
> Magento w Fazie 5.

> **Zakres v1:** wejście to **XML i JSON**. **CSV/TSV poza zakresem v1** — silnik
> adresuje pola przez XPath (XML-specyficzny); CSV wymagałby osobnego trybu kolumnowego,
> świadomie odłożone na później. **Zależność:** ingest i mapowania wymagają **Fazy 2**
> (auth kluczem merchanta, indeks-per-merchant) i reużywają jej auth.

> **Projektować pod publiczny sandbox (demo „wrzuć swój XML"):** ingest od początku
> ma być wystawialny publicznie bez przepisywania. Znaczy to: indeks **efemeryczny z
> TTL** (auto-kasowanie po godzinie/dobie — koszt + RODO na cudzych danych), **limit
> „pierwsze N ofert"** (np. 500–1000, embedding 89k na każde wrzucenie zabije CPU),
> limit rozmiaru pliku (ochrona przed OOM). **Bez rate limitingu** — nie komplikujemy.
> Demo-sandbox = ta sama ścieżka mapowanie→ingest
> + cienka publiczna skórka, **nie** osobny kod. Szczegóły w sekcji „Dema i materiały GTM".

### Silnik mapowania (rdzeń)
- [ ] Schemat **profilu mapowania**: `item_path` (tag powtarzalnego elementu), `namespaces`, `fields` (nasze pole → sposób wyłuskania), `embed_text` (szablon tekstu do wektoryzacji)
- [ ] Adresowanie pól przez **XPath liczony względem elementu produktu** (lxml) — atrybuty (`@`), zagnieżdżenie (`/`), predykaty (`[@name=...]`), namespace'y; **bez** globalnego XPath po dokumencie (trzyma streaming)
- [ ] Pola wielowartościowe: powtarzalne elementy XML (`<image>`×3, wiele kategorii) → jawny tryb per pole **„collect all" (lista)** vs **pierwsze trafienie** (XPath zwraca listę węzłów)
- [ ] Streaming `iterparse` po `item_path` → stała pamięć niezależnie od rozmiaru pliku
- [ ] Transformacje pól: `type` (float/int/string/bool), `split` (string→lista), `map` (mapowanie wartości), `bucket` (liczba → klasa opisowa, np. 12V → „niskonapięciowy" — żeby kwalifikatory typu „małe/niskie napięcie" w ogóle miały co dopasować), `default`
- [ ] Walidacja zmapowanych rekordów względem wewnętrznego schematu (wymagane: `id`, `title`) — brak → pominięcie z powodem, nie crash
- [ ] Szablon `embed_text` steruje, co trafia do wektora (domyślnie `title` + `description`; może referować pola własne)
### Pola własne (custom attributes / fields)
> Magento B2B żyje atrybutami EAV (rozmiar, napięcie, materiał, gwarancja…). Klient musi
> móc mapować **dowolne** pola, nie tylko schemat rdzeniowy. Bez facet-UI (zwracamy
> produkty + grupy marek/kategorii) atrybut pomaga w wyszukiwaniu **tylko** wtedy, gdy
> jego treść jest dopasowywalna jako tekst — surowe `filterable` bez facetu i bez
> parsowania intencji nie daje nic dla discovery.
- [ ] Mapowanie dowolnych pól poza schematem rdzeniowym → zagnieżdżony obiekt `attributes.*` (brak kolizji z polami rdzenia)
- [ ] **Domyślna rola custom fielda = searchable**: jego **wartość** trafia do jednego wspólnego pola `attributes_text` o **niskim priorytecie** (poniżej `title`/`description`, by nie psuć rankingu). Do `attributes_text` wchodzi **wartość, nie nazwa pola** — etykieta byłaby na każdym produkcie → szum, zero mocy różnicującej
- [ ] Reguła wyboru roli wg sposobu wyszukiwania: wartość wpisywana dosłownie (`90x90`, `12V`) → searchable as-is; liczba opisywana jakościowo → `bucket` + synonimy; cecha opisowa (materiał) → searchable (+ ewentualnie `embed_text`); nic z tego → tylko przechowanie do wyświetlenia (nie searchable)
- [ ] **Uzgadnianie ustawień indeksu Meili** z profilu per merchant **przy zapisie profilu** (idempotentnie): `attributes_text` → `searchableAttributes`; pola jawnie oznaczone → `filterable`/`sortable`. Uwaga: zmiana filterable triggeruje reindeks Meili → robimy przy zapisie/zmianie profilu, **nie** per paczka
- [ ] Walidacja nazw pól własnych (dozwolone znaki, nazwy zarezerwowane, limit liczby atrybutów na merchanta)
### Podgląd mapowania (UX / mniej zgłoszeń)
- [ ] `POST /mappings` — utworzenie/edycja profilu mapowania per merchant
- [ ] `POST /mappings/{id}/preview` — klient wysyła próbkę XML (pierwsze ~50 ofert) → zwraca zmapowane produkty + `unresolved_fields` + ostrzeżenia, **bez dotykania indeksu**
### Push batch ingestion
- [ ] `POST /ingest/batch` — przyjmuje **paczkę XML** (fragment feedu) + `mapping_id` **lub** **JSON** (gotowe produkty w naszym schemacie); auth kluczem merchanta
- [ ] Enqueue do kolejki (Redis + RQ) → zwraca `job_id` (przetwarzanie async, niezależnie od rozmiaru)
- [ ] Worker: dequeue → parse+map (jeśli XML) → walidacja → **złożenie `attributes_text`** z pól searchable → **batch embedding** (64–128 naraz, wg `embed_text`) → **upsert do indeksu merchanta**
- [ ] Idempotentny upsert po `id` produktu
- [ ] Limity paczki: max produktów na żądanie i max rozmiar payloadu (XML/JSON) — ochrona przed OOM workera; przekroczenie → `413` z czytelnym błędem
- [ ] `GET /ingest/jobs/{job_id}` — status + raport (zaimportowano X, pominięto Y + powody)
### Usuwanie / synchronizacja katalogu
- [ ] **Jawna paczka delete** (`POST /ingest/batch` z listą `id` do usunięcia) — pierwszy mechanizm
- [ ] (Późniejsze ulepszenie) **sync token / generacja** — oznaczanie importu i sprzątanie produktów nieobecnych w pełnej synchronizacji (inaczej indeks puchnie o wycofane SKU)
### Obsługa błędów (krytyczne dla zaufania)
- [ ] Walidacja rekordów (brak wymaganych pól / zły typ → pominięcie, nie crash całej paczki)
- [ ] Rozróżnienie błędów: **przejściowy** (rola `embed`/Meili chwilowo niedostępne) → **retry joba** (RQ, backoff); **trwały** (zły rekord/pole) → skip + raport, bez retry
- [ ] Raport importu: „zaimportowano X z Y, Z pominięto — powód"
- [ ] Statusy zadań w bazie (`pending`, `running`, `done`, `failed`)
- [ ] Logowanie błędów per rekord do podglądu w panelu
### Model danych (PostgreSQL)
- [ ] Tabela `mapping_profiles` (merchant_id, name, source_format, item_path, namespaces JSON, fields JSON, custom_fields JSON [definicje + role w indeksie], embed_text)
- [ ] Tabela `import_jobs` (merchant_id, source_type [xml|json|delete], mapping_id, status, liczba rekordów, błędy JSON, timestampy)
### Odpowiedź /search: produkty + marki + kategorie (rozszerzenie gatewaya)
> Bez facet-UI, ale marki i kategorie zwracamy jako osobne grupy obok produktów.
- [ ] `brand` i `category` jako **filterable** — nie dla klikalnych facetów, lecz by zasilić grupy przez `facetDistribution`
- [ ] `/search` w jednym zapytaniu do Meili (`facets: ["brand","category"]` + `maxValuesPerFacet` na limit/sortowanie wartości) zwraca `hits` (produkty) **+** `brands` **+** `categories` (rozkład wśród trafionych produktów)
- [ ] (Późniejsze) osobne indeksy `brands`/`categories` + multi-search — gdy marka/kategoria ma być trafiana po własnej nazwie/synonimie (autouzupełnianie bytów), nie tylko jako rozkład wyników
### Predefiniowane presety (późniejszy pod-etap)
- [ ] Profile **Ceneo**, **Google Merchant (RSS `g:`)**, **Magento** jako gotowe konfiguracje nad silnikiem mapowania (nie osobny kod)
- [ ] Wybór presetu w panelu → prewypełniony profil mapowania do edycji
### Tryb wtórny: feed pull z URL (opcjonalnie, po push)
- [ ] **Feed pull** — pobieranie pliku z URL wg harmonogramu (co X godzin), ten sam silnik mapowania + worker
- [ ] Tabela `feeds` (merchant_id, url, mapping_id, harmonogram, status) — tylko jeśli wejdzie pull
### Weryfikacja
- [ ] Klient tworzy profil mapowania na własnym XML, `preview` pokazuje poprawnie zmapowane produkty
- [ ] Push paczek XML → produkty trafiają do indeksu merchanta, `job` raportuje wynik
- [ ] Push gotowego JSON-a działa tą samą ścieżką (bez mapowania)
- [ ] **Pole własne** zmapowane jako searchable (np. wymiar `90x90`, materiał) jest znajdowane frazą w `/search` (przez `attributes_text`)
- [ ] `/search` zwraca grupy `brands` i `categories` obok produktów (przez `facetDistribution`)
- [ ] Popsuta paczka (złe pola / zły XML) nie wywala workera, generuje czytelny raport
- [ ] Delete batch usuwa produkty z indeksu
---
 
## Faza 4 — Panel + merchandising + analityka
 
**Cel:** warstwa, która różnicuje od „samego API" i uzasadnia abonament.
To jest **produkt**, nie dodatek.
 
### Panel — szkielet
- [ ] Frontend panelu (logowanie merchanta, podstawowy layout)
- [ ] Auth panelu (sesje / JWT), oddzielone od kluczy API
- [ ] Widok konfiguracji feedu i statusu importów
### Konfiguracja wyszukiwania
- [ ] Suwak alfa (keyword vs wektory) per merchant — domyślna 0.2 to wartość dla łazienek, każda domena stroi własną
- [ ] **Słownik synonimów per merchant** (Meili per-indeks) — domenowy: „małe napięcie"→„niskonapięciowy", „trampki"→„tenisówki" itd.; definiowany przez klienta/preset
- [ ] Reguły rankingowe (priorytet pól: title > description, priorytet SKU)
- [ ] Zapis configu per merchant + zastosowanie w gateway
### Merchandising
> **Uwaga:** Meilisearch nie ma reguł rankingowych per fraza tak bogatych jak OpenSearch. Pin/boost/hide trzeba w dużej mierze realizować **po stronie gatewaya** (reranking wyników z silnika wg reguł z Postgresa) zamiast w samym silniku. Wykonalne, ale to praca po naszej stronie — i sygnał ostrzegawczy: jeśli merchandising stanie się sercem produktu, to argument za migracją na OpenSearch.
- [ ] **Pin** — wypchnięcie produktu na pierwszą pozycję dla frazy (reranking w gateway)
- [ ] **Boost** — podbicie produktu dla frazy (reranking w gateway lub `rankingRules`)
- [ ] **Hide** — ukrycie produktu (filtr w query / reranking)
- [ ] Reguły merchandisingowe stosowane w warstwie gatewaya po odpowiedzi z silnika
- [ ] Tabela reguł merchandisingu (PostgreSQL, per merchant + fraza)
### Analityka
- [ ] Logowanie zapytań (co klienci wyszukują)
- [ ] **Zero-result queries** (zapytania bez wyników — bardzo wartościowe dla sklepu)
- [ ] Top frazy, trendy w czasie
- [ ] Dashboard analityczny w panelu
### Rygorystyczna ewaluacja jakości (dług z Fazy 1)
> Walidacja Fazy 1 była jakościowa („na oko", bez metryk). To są kroki, by
> jakość stała się **mierzalna** — podstawa pod strojenie alfy i argument sprzedażowy.
- [ ] Etykietowany zbiór trafności: ~30–50 zapytań × oceniony top-10 (relevant/nie)
- [ ] Metryki **precision@k** i **nDCG** — liczbowe, reprodukowalne (zamiast oceny „na oko")
- [ ] Sweep alfy (0.0/0.2/0.4/0.6) na pełnym katalogu **z metrykami** — wybór alfy na podstawie liczb, nie wrażenia
- [ ] Re-run testów synonimów z `apply_gates=false` — faktycznie testować hybrid (bramka <3 słowa maskuje semantykę)
- [ ] Test **recall**: czy oczywiste trafienia w ogóle są w katalogu (pomiar przeoczeń, nie tylko tego co wróciło)
- [ ] Ewaluacja na **realnych zapytaniach z logów** (gdy zaczną spływać) zamiast zapytań pisanych przez nas
- [ ] Pomiar latencji **pod obciążeniem** (współbieżność, p95/p99), nie tylko pojedynczy klient z localhost
### Weryfikacja
- [ ] Zmiana alfy w panelu realnie zmienia wyniki
- [ ] Pin/hide/boost działają per fraza
- [ ] Zero-result queries się zbierają i są widoczne
---
 
## Faza 5 — Integracja Magento / Hyva (TWÓJ WYRÓŻNIK)
 
**Cel:** moduł Magento + komponent Hyva podmieniający natywną wyszukiwarkę.
Argument sprzedażowy, którego konkurencja nie ma — zrobić dopracowanie.
 
### Push API (fundament modułu)
- [ ] Endpoint `POST /catalog/products` (upsert batch)
- [ ] Endpoint `DELETE /catalog/products/{id}`
- [ ] Auth push przez klucz API merchanta
- [ ] Walidacja i kolejkowanie pushy (ten sam worker co feed)
### Moduł Magento 2
- [ ] Pierwszy pełny eksport katalogu przy instalacji
- [ ] Nasłuch zdarzeń katalogu (dodanie/zmiana/usunięcie produktu, zmiana ceny/stanu)
- [ ] Wywołanie push API przy zmianie (świeżość near-real-time)
- [ ] Konfiguracja modułu w panelu admina Magento (klucz API, endpoint)
- [ ] Obsługa błędów / ponawianie przy niedostępności usługi
### Komponent Hyva (frontend)
- [ ] Podmiana / nadpisanie natywnego pola wyszukiwania
- [ ] Wywołanie Twojego `/search` zamiast natywnego Magento
- [ ] Renderowanie wyników (autocomplete + strona wyników)
- [ ] Spójność z theme Hyva (Tailwind / Alpine.js)
### Weryfikacja
- [ ] Instalacja modułu na czystym Magento → katalog sam się indeksuje
- [ ] Zmiana produktu w Magento → zmiana w wynikach w kilka sekund
- [ ] Wyszukiwarka na froncie działa płynnie i wygląda natywnie
---
 
## Faza 6 — Billing + go-to-market
 
**Cel:** subskrypcje, limity, trial. Dopiero gdy fazy 1–5 działają na realnym kliencie.
 
### Billing
- [ ] Integracja płatności (Paddle / Przelewy24 / Stripe)
  - rekomendacja: **Paddle** = merchant of record, ogarnia VAT UE za Ciebie
- [ ] Plany (Trial / Business / Pro) — różnicowane **funkcjami**, nie limitami zapytań (bez rate limitingu/kwot — patrz zasada w „Dema i materiały GTM")
- [ ] Trial 14 dni (jak konkurencja) z automatycznym wygaśnięciem
- [ ] Faktury / paragony
### Operacje produkcyjne
> **Uwaga:** ta sekcja dotyczy trybu **SaaS** (hosting u nas). W trybie **self-hosted** TLS + reverse proxy należą do klienta — patrz „Faza 7".
- [ ] Przeniesienie z lokalnego Dockera na serwer (Hetzner / OVH PL) — **tylko SaaS**
- [ ] TLS + reverse proxy (Caddy / nginx) — **tylko SaaS** (self-hosted: proxy po stronie klienta)
- [ ] Snapshoty / dumps Meilisearch → kopiowane do S3-compatible (np. Backblaze B2)
- [ ] Monitoring (uptime, latencja, błędy)
- [ ] Backupy PostgreSQL
### Go-to-market
- [ ] Strona produktowa z naciskiem na nisze Magento/Hyva
- [ ] Dokumentacja instalacji modułu
- [ ] Onboarding pierwszego płacącego klienta
---

## Faza 7 — Dystrybucja obrazów i instalacja (self-hosted)

**Cel:** wydawanie dwóch obrazów pod jedną wersją i idempotentny instalator, który klient self-hosted uruchamia i aktualizuje jedną komendą.
**Ryzyko: INŻYNIERYJNE/OPERACYJNE.** Zależności: Faza 2 (Alembic), Faza 4 (panel = drugi obraz). Decyzje bazowe w „Zasady przekrojowe → Model dystrybucji".

### Scalenie rdzenia w jeden obraz „core, wiele ról" (ZROBIONE — przed Fazą 3)
> Decyzja: scalamy teraz, zanim powstanie worker — worker piszemy od razu jako rolę wspólnego obrazu, nie osobny serwis.
> **Wykonane:** repo to `core/` (pakiet `app/` z podpakietami ról) + `infra/` + `panel/`; `vectorizer/`, `gateway/` i `indexer/` zniknęły. Została sama rola `worker` bez jobów — te są zakresem Fazy 3.
> **Rozstrzygnięcia #1–3 (sesja dystrybucyjna):** dispatch przez `entrypoint.sh`; nazwy obrazów `search-core`/`search-panel`; worker woła rolę `embed` po sieci (nie liczy in-process).
- [x] Multi-stage `Dockerfile` dla `search-core`: stage builder (PyTorch → eksport ONNX, jak dziś w vectorizerze) → runtime z ONNX + gateway (httpx/sqlalchemy/asyncpg) + worker (RQ), wspólny `requirements.txt`, model wbudowany w obraz
- [x] Dispatch ról przez `entrypoint.sh` (`docker run search-core gateway|embed|worker`, plus `sh` do diagnostyki) — jeden interfejs w compose / gołym Dockerze / k8s, miejsce na wspólny pre-flight (czekanie na DB/Meili) oznaczone komentarzem (dziś kolejność wstawania pilnują healthchecki `depends_on`). Mapowanie: `gateway`→`uvicorn app.gateway.main:app --proxy-headers`, `embed`→`uvicorn app.embed.main:app`, `worker`→`rq worker` (pakiet w obrazie nazywa się `app`, nie `core` — folder repo `core/` + pakiet `app/`, bez podwójnego `core/core/`)
- [x] `docker-compose.yml`: trzy serwisy z **tego samego** `image: ${REGISTRY}/search-core:${VERSION}`, różniące się tylko `command:` (rolą, np. `["gateway"]`); wspólne env przez YAML-owy anchor, `HEALTHCHECK` świadomie NIE w obrazie (różny `start_period` gateway/embed, worker nie serwuje HTTP)
- [~] **Worker liczy embeddingi wołając rolę `embed` po sieci (ssnet)** — jak gateway; jedna kopia modelu w RAM, jedna powierzchnia inferencji, embed skalowalny niezależnie. Niedostępny embed → retry joba (RQ, backoff — już w Fazie 3). *Architektura gotowa: `EmbedClient` przeniesiony do wspólnego `core/app/clients.py`, worker wstaje jako rola i czeka na kolejce `ingest`; joby (i backoff) dojdą w Fazie 3.*
- [x] Gateway startowany z `--proxy-headers` (w `entrypoint.sh`); `--forwarded-allow-ips` do dokręcenia przy realnym proxy klienta (TLS terminowany u klienta)
- [ ] Konwencja portów: gateway 8000, panel 8001 (pod `/api` i `/panel` jednej domeny)

### CI / release
- [ ] Tag `vX.Y.Z` w gicie → CI buduje i pushuje **komplet** (`search-core` + `search-panel`) pod tym samym tagiem
- [ ] Path filters (osobne ścieżki build dla `core/` i `panel/`)
- [ ] Push do GHCR; `${REGISTRY}` jako zmienna (migracja na Harbor bez zmiany kodu)

### install.sh (idempotentny — instaluje i aktualizuje tą samą komendą: `git pull && ./install.sh`)
- [ ] Walidacja środowiska (próg RAM — policzyć realny floor: Meili + 3× core + panel + PG)
- [ ] Detekcja **fresh vs update** po obecności wolumenów
- [ ] Generowanie sekretów (`MEILI_MASTER_KEY`, `ADMIN_API_KEY`, `POSTGRES_PASSWORD`, `APP_SECRET` panelu) → `.env`
- [ ] `docker compose pull` obu obrazów z prywatnego rejestru (wymaga zalogowanego tokenu klienta) + oficjalnych
- [ ] Backup przed migracją (dump Postgres + snapshot Meili) — **tylko update**
- [ ] Dwie migracje: Alembic (core) + Doctrine (panel), obie addytywne/expand-contract
- [ ] Init Meili (ustawienia indeksu z `infra/meili/`)
- [ ] Założenie pierwszego tenanta — **tylko fresh**
- [ ] Update = pull nowego obrazu + nowe migracje, dane nietknięte

### Ochrona i model biznesowy (egzekwowanie)
- [ ] Prywatny rejestr jako bramka pobrania: token GHCR per klient, proces wystawiania / odnowienia / unieważnienia przy braku płatności
- [ ] EULA jako bramka prawna (treść — do przygotowania przed pierwszym płacącym self-hosted)

### Weryfikacja
- [ ] Fresh install na czystej maszynie: jedna komenda → działający stack + pierwszy tenant
- [ ] Update (`git pull && ./install.sh`): nowe obrazy + migracje, dane zachowane, backup zrobiony
- [ ] Unieważnienie tokenu → klient nie pobiera nowej wersji, ale istniejąca instalacja działa dalej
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

### Sekwencja
- Demo A → możliwe **teraz**, równolegle do Fazy 2.
- Demo B → **po Fazie 3** (wyrasta z niej; nie budować przed nią, by nie pisać logiki ingestu dwa razy).

---

## Kolejność krytyczna (podsumowanie ryzyk)
 
| Faza | Rodzaj ryzyka | Co walidujesz |
|------|---------------|---------------|
| **1** | Produktowe | Czy hybrid PL na Meilisearch jest dość dobry? |
| **3** | Operacyjne | Czy onboarding skaluje się bez Ciebie? |
| 2, 4, 5, 6 | Inżynieryjne | Wykonalne, znasz wzorce |
 
> Fazy 1 i 3 zwaliduj najwcześniej. Reszta to inżynieria, którą umiesz zrobić.
 
---
 
## Notatki techniczne do zapamiętania
 
- Meilisearch: lekki (Rust), brak JVM/heapu — ułamek RAM OpenSearcha; brak wymogu `vm.max_map_count`
- Meilisearch trzyma dane na dysku (LMDB) — liczy się szybki SSD/NVMe, nie ogromny RAM
- Embeddingi liczymy sami (tryb „user-provided") — Meilisearch dostaje gotowe wektory 384-wym.
- Model MiniLM: ~0,5 GB RAM na proces Vectorizer (ONNX Runtime, bez overheadu PyTorcha w runtime)
- ONNX Runtime dla obu ścieżek (`/embed/query` i `/embed/batch`) — jeden silnik; PyTorch tylko build-time do eksportu `.onnx`
- Embedding skaluje się poziomo (serwis bezstanowy) — repliki przy wzroście ruchu
- Reindeks NIGDY w ścieżce zapytania — zawsze przez kolejkę
- Lokalnie wystarczy 3–4 GB RAM dla Dockera (Meilisearch + Embed + Redis + Postgres)
- **Granica Meilisearch:** głęboki tuning fuzji i merchandising per fraza są płytsze niż w OpenSearch — gdy zaczną uwierać, to sygnał do migracji
- Warstwa embeddingu jest niezależna od silnika → ewentualna migracja Meilisearch → OpenSearch nie rusza Vectorizer
