# Plan — rdzeń wyszukiwania (fazy 0–3)

> Wydzielone z głównego [`plan.md`](../plan.md), który trzyma teraz **zasady przekrojowe**
> (obowiązują też tutaj), dema/GTM i notatki techniczne. Pozostałe obszary mają własne
> plany: [`panel/plan.md`](../panel/plan.md), [`infra/plan.md`](../infra/plan.md).

**Zakres:** obraz `search-core` i wszystko, co w nim żyje — role `gateway`, `embed`, `worker`
(patrz [`README.md`](./README.md)) — plus lokalne środowisko, na którym się to rozwija,
i mierzalna jakość wyszukiwania.

**Stan:** fazy 0–2 zrobione i zwalidowane (katalog Ceneo 89k, izolacja merchantów
potwierdzona). Rdzeń scalony w jeden obraz wielu ról — to było wykonanie zapisane
w [`infra/plan.md`](../infra/plan.md). **Następna jest Faza 3.**

---

## Faza 0 — Fundament lokalny (Docker)
 
**Cel:** działające środowisko deweloperskie, w którym wszystkie serwisy wstają jednym poleceniem.
 
### Przygotowanie hosta
- [x] Zainstalować Docker Desktop / Docker Engine + docker-compose (Engine 27.3.1, Compose v2.29.7)
- [x] Sprawdzić dostępny RAM dla Dockera (Meilisearch jest lekki — wystarczy 3–4 GB na start)
  - (Brak wymogu `vm.max_map_count` — to był warunek OpenSearcha, Meilisearch go nie ma)
### Szkielet repo
- [x] Utworzyć strukturę katalogów (`gateway/`, `vectorizer/`, `indexer/`, `panel/`, `engine/`) — *zastąpione scaleniem rdzenia: dziś `core/` + `infra/` + `panel/`, patrz [`infra/plan.md`](../infra/plan.md)*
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
 
### Rola `embed` (w Fazie 1 osobny serwis `vectorizer`)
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
- [x] Embedder w trybie **„user-provided"** (`source: userProvided`, `dimensions: 384`) — Meilisearch przyjmuje gotowe wektory z roli `embed`, sam nie liczy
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
- ⚠️ **`semanticRatio=0.2` i cały zestaw zapytań są specyficzne dla łazienek (jedna jednorodna domena) — NIE uogólniają się.** Inne katalogi (buty, AGD/RTV, narzędzia, meble) mogą chcieć innej alfy → alfa **per-merchant** ([`panel/plan.md`](../panel/plan.md)), a ewaluacja **per-domena**, nie jeden globalny zestaw
- ⚠️ Walidacja była **jakościowa** (ocena „na oko", bez metryk; bramka <3 słowa maskowała test hybrid dla synonimów). Rygorystyczny pomiar (precision@k, nDCG, sweep alfy, recall) → sekcja **„Jakość wyszukiwania — rygorystyczna ewaluacja"** niżej
---
 
## Faza 2 — Obsługa wielu merchantów (multi-tenancy) + uwierzytelnianie
 
**Cel:** obsługa wielu katalogów jednocześnie, izolacja, klucze API.

> **Gdzie w kodzie (decyzja — Opcja 1):** obsługa merchantów ląduje w **rdzeniu (`core/`, rola `gateway`)**
> (jeden deploy = data plane + control plane). Per-żądanie: auth (`api_key →
> merchant_id`), routing do indeksu merchanta. Cykl życia: CRUD
> merchantów + klucze (gen/hash) + provisioning indeksu (reużywa logiki z
> `infra/meili`). Dedykowany `admin/`/`control/` wydzielimy dopiero, gdy admin
> urośnie. `panel/` ([własny plan](../panel/plan.md)) to UI self-service, nie zarządzanie cyklem życia.
 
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
> temu push gotowego JSON-a jest „za darmo" — i to jedyna droga integracji, odkąd
> moduł Magento wypadł z zakresu (patrz „Fazy 5 i 6 — USUNIĘTE").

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
 
## Jakość wyszukiwania — rygorystyczna ewaluacja (dług z Fazy 1)

> Był to pod-etap Fazy 4 (panel); **należy do rdzenia**, bo dotyczy jakości silnika,
> nie UI. Narzędzia: [`tools/`](./tools/) (`make eval`).

> Walidacja Fazy 1 była jakościowa („na oko", bez metryk). To są kroki, by
> jakość stała się **mierzalna** — podstawa pod strojenie alfy i argument sprzedażowy.
- [ ] Etykietowany zbiór trafności: ~30–50 zapytań × oceniony top-10 (relevant/nie)
- [ ] Metryki **precision@k** i **nDCG** — liczbowe, reprodukowalne (zamiast oceny „na oko")
- [ ] Sweep alfy (0.0/0.2/0.4/0.6) na pełnym katalogu **z metrykami** — wybór alfy na podstawie liczb, nie wrażenia
- [ ] Re-run testów synonimów z `apply_gates=false` — faktycznie testować hybrid (bramka <3 słowa maskuje semantykę)
- [ ] Test **recall**: czy oczywiste trafienia w ogóle są w katalogu (pomiar przeoczeń, nie tylko tego co wróciło)
- [ ] Ewaluacja na **realnych zapytaniach z logów** (gdy zaczną spływać) zamiast zapytań pisanych przez nas
- [ ] Pomiar latencji **pod obciążeniem** (współbieżność, p95/p99), nie tylko pojedynczy klient z localhost
---
