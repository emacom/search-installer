# Plan wdrożenia — silnik wyszukiwania hybrydowego dla e-commerce (PL)
 
> Dokument roboczy. Wdrożenie zaczyna się **lokalnie** (Docker / docker-compose), faza po fazie.
> Nisza docelowa: **Magento 2 / Hyva**, segment B2B. Wyróżnik: głęboka integracja Magento + hybrid + merchandising.
> Stack rdzenia: **Meilisearch** (hybrid keyword + wektory, embeddery „user-provided") · **FastAPI** · **sentence-transformers (MiniLM, CPU)** · **Redis** · **PostgreSQL**.
>
> **Uwaga o wyborze silnika:** na start jedziemy na Meilisearch (Rust, lekki, ułamek RAM OpenSearcha, hybrid + facety out-of-the-box). Świadomie rezygnujemy z głębokiego tuningu fuzji i zaawansowanego merchandisingu, które daje OpenSearch. **Bramka decyzyjna po Fazie 1/4:** jeśli jakość lub potrzeby merchandisingu przerosną Meilisearch → migracja na OpenSearch. Embeddingi liczymy sami (własny Embed Service + ONNX), Meilisearch dostaje gotowe wektory — dzięki temu sam silnik jest wymienny bez ruszania warstwy embeddingu.
 
---
 
## Zasady przekrojowe (obowiązują we wszystkich fazach)
 
- [ ] Cała praca lokalnie w kontenerach — nic nie instalujemy „na goło" na hoście poza Dockerem
- [ ] Jeden plik `.env` na sekrety, nigdy nie commitowany (dodać do `.gitignore`)
- [ ] Każdy serwis = osobny katalog + własny `Dockerfile`
- [ ] Kod w repo Git od pierwszego commita, sensowne commity per checkbox/grupa
- [ ] Nigdy nie wystawiamy Meilisearcha publicznie — jedyny publiczny punkt to API Gateway
- [ ] SKU/EAN i krótkie zapytania (<3 słowa) → ścieżka keyword-only (bramki w gateway)
---
 
## Faza 0 — Fundament lokalny (Docker)
 
**Cel:** działające środowisko deweloperskie, w którym wszystkie serwisy wstają jednym poleceniem.
 
### Przygotowanie hosta
- [x] Zainstalować Docker Desktop / Docker Engine + docker-compose (Engine 27.3.1, Compose v2.29.7)
- [x] Sprawdzić dostępny RAM dla Dockera (Meilisearch jest lekki — wystarczy 3–4 GB na start)
  - (Brak wymogu `vm.max_map_count` — to był warunek OpenSearcha, Meilisearch go nie ma)
### Szkielet repo
- [x] Utworzyć strukturę katalogów (`gateway/`, `embed/`, `indexer/`, `panel/`, `infra/`)
- [x] `docker-compose.yml` z serwisami: `meilisearch`, `redis`, `postgres` (na start)
- [x] Plik `.env.example` z listą zmiennych (bez wartości)
- [x] `Makefile` / skrypt `up`, `down`, `logs`, `reset` dla wygody
- [x] `README.md` z instrukcją „jak odpalić lokalnie"
### Weryfikacja
- [x] `docker compose up` wstaje bez błędów
- [x] Meilisearch odpowiada na `localhost:7700` (z master key) — v1.13.3
- [x] Redis i Postgres odpowiadają na portach
---
 
## Faza 1 — Rdzeń wyszukiwania (single-tenant, prywatnie)
 
**Cel:** jedno API `/search` zwraca sensowne wyniki hybrid na realnym katalogu PL.
**Ryzyko: PRODUKTOWE** — to walidujemy najwcześniej. Bez dobrej jakości PL nie ma produktu.
 
### Embed Service
- [ ] Serwis FastAPI ładujący `paraphrase-multilingual-MiniLM-L12-v2` raz przy starcie
- [ ] Endpoint `POST /embed/query` (pojedyncze zapytanie, runtime)
- [ ] Endpoint `POST /embed/batch` (lista tekstów, dla indeksowania)
- [ ] Eksport modelu do **ONNX** + **ONNX Runtime** dla `/embed/query` (gorąca ścieżka — 2–3× szybszy inference na CPU, mniejszy obraz niż PyTorch)
- [ ] PyTorch (CPU-only) zostaje tylko dla `/embed/batch` w indekserze — tam latencja nie boli
- [ ] Healthcheck `/health` (model załadowany?)
- [ ] Pomiar latencji embeddingu (cel: 15–30 ms/zapytanie na CPU, ONNX)
### Indeks Meilisearch
- [ ] Zdefiniować strukturę dokumentu: pola tekstowe (`title`, `description`), wektor (`_vectors`, 384 wym.), atrybuty (`sku`, `ean`, `brand`, `category`), `price`, `url`, `image_url`, `availability`
- [ ] `searchableAttributes` z priorytetem (title > description) — kolejność = ranking
- [ ] `filterableAttributes` (brand, category, price, availability) — facety i filtry
- [ ] Embedder w trybie **„user-provided"** (Meilisearch przyjmuje gotowe wektory z naszego Embed Service, sam nie liczy)
- [ ] Włączyć hybrid search (`semanticRatio` = nasz odpowiednik alfy)
- [ ] (Gratis) typo-tolerance Meilisearch — sprawdzić jak radzi sobie z literówkami PL
### Logika wyszukiwania
- [ ] Hybrid query Meilisearch: keyword + wektory w jednym zapytaniu (`semanticRatio`)
- [ ] Parametr **alfa** = `semanticRatio` (waga keyword vs wektory) — sterowalny
- [ ] Bramka: zapytanie <3 słowa → keyword only (`semanticRatio=0`)
- [ ] Bramka: wykryty wzorzec SKU/EAN → keyword only
- [ ] Minimalny gateway FastAPI: `POST /search` → embed query → Meilisearch → JSON
- [ ] Kształtowanie odpowiedzi (klient nie widzi, że pod spodem Meilisearch)
### Dane testowe i walidacja jakości
- [ ] Załadować realny katalog PL (ręcznie, skryptem — jeszcze nie self-service)
- [ ] Przygotować zestaw ~30–50 realnych zapytań testowych (z literówkami, synonimami, frazami opisowymi)
- [ ] Ocenić jakość wyników ręcznie (czy hybrid bije czyste wyszukiwanie keyword?)
- [ ] Dostroić `semanticRatio` (alfę) i ustawienia indeksu na podstawie wyników
- [ ] **Bramka decyzyjna:** jakość PL akceptowalna? Jeśli nie — iterować, NIE iść dalej
---
 
## Faza 2 — Multi-tenancy + uwierzytelnianie
 
**Cel:** obsługa wielu katalogów jednocześnie, izolacja, klucze API.
 
### Model tenantów (PostgreSQL)
- [ ] Tabela `tenants` (id, nazwa, status, plan, data utworzenia)
- [ ] Tabela `api_keys` (hash klucza, tenant_id, status, scope)
- [ ] Migracje bazy (Alembic)
- [ ] Mechanizm generowania i bezpiecznego hashowania kluczy API
### Index-per-tenant (Meilisearch)
- [ ] Konwencja nazewnictwa indeksów (`tenant_{id}_products`)
- [ ] Funkcja tworzenia indeksu z ustawieniami (searchable/filterable/embedder) przy zakładaniu tenanta
- [ ] Funkcja kasowania indeksu (RODO — klient odchodzi → kasujemy)
- [ ] Mapowanie `tenant_id → indeks` w gateway
- [ ] (Opcja izolacji natywnej) Rozważyć **tenant tokens** Meilisearch — scoped klucze ograniczone do indeksu/filtrów, dodatkowa warstwa obrony obok gatewaya
### Auth + limity w Gateway
- [ ] Middleware: API key → tenant_id (walidacja przy każdym żądaniu)
- [ ] Rate limiting w Redis (licznik, nie per-request do bazy)
- [ ] Kwoty zapytań per plan (np. limit miesięczny)
- [ ] Sanityzacja i walidacja zapytań (Pydantic)
- [ ] Czytelne błędy (401 zły klucz, 429 limit, 400 zła fraza)
### Weryfikacja
- [ ] Dwóch testowych tenantów z osobnymi katalogami — pełna izolacja wyników
- [ ] Klucz tenanta A nie widzi danych tenanta B
- [ ] Rate limit faktycznie blokuje po przekroczeniu
---
 
## Faza 3 — Self-service indexing
 
**Cel:** klient sam wgrywa katalog i dostaje reindeks — bez Twojej ręcznej pracy.
**Ryzyko: OPERACYJNE** — to walidujemy wcześnie. Bez tego onboarding nie skaluje się dla małego zespołu.
 
### Indexer / Sync Worker
- [ ] Worker oparty o kolejkę (Redis + RQ)
- [ ] Parser feedu **XML (Google Merchant / RSS `g:`)** — priorytet, standard rynkowy
- [ ] Parser **CSV/TSV** odporny na śmieci (kodowanie, separatory, cudzysłowy)
- [ ] Parser XML natywny (eksport Magento)
- [ ] Mapowanie pól klienta → wewnętrzny schemat produktu
- [ ] Batch embedding (64–128 produktów naraz, nie pojedynczo)
- [ ] Upsert do indeksu tenanta
### Tryby importu
- [ ] **Initial import** (pełny katalog) — asynchronicznie przez kolejkę
- [ ] **Feed pull** — pobieranie pliku z URL wg harmonogramu (co X godzin)
- [ ] Przyrostowe aktualizacje (delta) — porównanie / reindeks zmienionych
### Obsługa błędów feedu (krytyczne dla zaufania)
- [ ] Walidacja rekordów (brak wymaganych pól → pominięcie, nie crash)
- [ ] Raport importu: „zaimportowano X z Y, Z pominięto — powód"
- [ ] Statusy importu w bazie (`pending`, `running`, `done`, `failed`)
- [ ] Logowanie błędów per rekord do podglądu w panelu
### Model danych importu (PostgreSQL)
- [ ] Tabela `feeds` (tenant_id, url, format, harmonogram, status)
- [ ] Tabela `field_mappings` (tenant_id, pole_klienta → pole_wewnętrzne)
- [ ] Tabela `import_jobs` (status, liczba rekordów, błędy, timestamp)
### Weryfikacja
- [ ] Klient (symulacja) wkleja URL feedu → automatyczny initial import
- [ ] Popsuty feed nie wywala workera, generuje czytelny raport
- [ ] Reindeks po zmianie katalogu działa bez ręcznej interwencji
---
 
## Faza 4 — Panel + merchandising + analityka
 
**Cel:** warstwa, która różnicuje od „samego API" i uzasadnia abonament.
To jest **produkt**, nie dodatek.
 
### Panel — szkielet
- [ ] Frontend panelu (logowanie tenanta, podstawowy layout)
- [ ] Auth panelu (sesje / JWT), oddzielone od kluczy API
- [ ] Widok konfiguracji feedu i statusu importów
### Konfiguracja wyszukiwania
- [ ] Suwak alfa (keyword vs wektory) per tenant
- [ ] Reguły rankingowe (priorytet pól: title > description, priorytet SKU)
- [ ] Zapis configu per tenant + zastosowanie w gateway
### Merchandising
> **Uwaga:** Meilisearch nie ma reguł rankingowych per fraza tak bogatych jak OpenSearch. Pin/boost/hide trzeba w dużej mierze realizować **po stronie gatewaya** (reranking wyników z silnika wg reguł z Postgresa) zamiast w samym silniku. Wykonalne, ale to praca po naszej stronie — i sygnał ostrzegawczy: jeśli merchandising stanie się sercem produktu, to argument za migracją na OpenSearch.
- [ ] **Pin** — wypchnięcie produktu na pierwszą pozycję dla frazy (reranking w gateway)
- [ ] **Boost** — podbicie produktu dla frazy (reranking w gateway lub `rankingRules`)
- [ ] **Hide** — ukrycie produktu (filtr w query / reranking)
- [ ] Reguły merchandisingowe stosowane w warstwie gatewaya po odpowiedzi z silnika
- [ ] Tabela reguł merchandisingu (PostgreSQL, per tenant + fraza)
### Analityka
- [ ] Logowanie zapytań (co klienci wyszukują)
- [ ] **Zero-result queries** (zapytania bez wyników — bardzo wartościowe dla sklepu)
- [ ] Top frazy, trendy w czasie
- [ ] Dashboard analityczny w panelu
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
- [ ] Auth push przez klucz API tenanta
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
- [ ] Plany (Trial / Business / Pro) + limity per plan
- [ ] Powiązanie planu z kwotami w gateway
- [ ] Trial 14 dni (jak konkurencja) z automatycznym wygaśnięciem
- [ ] Faktury / paragony
### Operacje produkcyjne
- [ ] Przeniesienie z lokalnego Dockera na serwer (Hetzner / OVH PL)
- [ ] TLS + reverse proxy (Caddy / nginx)
- [ ] Snapshoty / dumps Meilisearch → kopiowane do S3-compatible (np. Backblaze B2)
- [ ] Monitoring (uptime, latencja, błędy)
- [ ] Backupy PostgreSQL
### Go-to-market
- [ ] Strona produktowa z naciskiem na nisze Magento/Hyva
- [ ] Dokumentacja instalacji modułu
- [ ] Onboarding pierwszego płacącego klienta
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
- Model MiniLM: ~0,5 GB RAM na proces Embed Service + overhead PyTorch
- ONNX Runtime w gorącej ścieżce (`/embed/query`); PyTorch tylko do batch embeddingu w indekserze
- Embedding skaluje się poziomo (serwis bezstanowy) — repliki przy wzroście ruchu
- Reindeks NIGDY w ścieżce zapytania — zawsze przez kolejkę
- Lokalnie wystarczy 3–4 GB RAM dla Dockera (Meilisearch + Embed + Redis + Postgres)
- **Granica Meilisearch:** głęboki tuning fuzji i merchandising per fraza są płytsze niż w OpenSearch — gdy zaczną uwierać, to sygnał do migracji
- Warstwa embeddingu jest niezależna od silnika → ewentualna migracja Meilisearch → OpenSearch nie rusza Embed Service
