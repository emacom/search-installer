# Nowy plan — model sprzedaży i dystrybucji

> Dokument roboczy. Każda sekcja przechodzi akceptację osobno.
> Status sekcji: `PROPOZYCJA` → `ZAAKCEPTOWANE`.

---

## 1. Oferta — trzy warianty (ZAAKCEPTOWANE)

| Wariant | Serwer | Instalacja, aktualizacje, backupy | Funkcje | Cena | Aktualizacje |
|---|---|---|---|---|---|
| Darmowa | Klienta | Klient | Podstawowe, 1 sklep, 1000 produktów | 0 zł | Wszystkie wersje |
| Płatna | Klienta | Klient | Podstawowe + płatne, bez limitów | X zł (do ustalenia) | 12 miesięcy od zakupu, przedłużane odnowieniem, potem brak (sekcja 2) |
| Hostowana | Osobny VPS kupiony przez nas, opłacany przez klienta | My | Podstawowe + płatne, bez limitów | Abonament miesięczny (kwota do ustalenia): licencja + VPS + SLA + aktualizacje | Zawsze najnowsza |

Instalację na serwerze klienta wykonujemy po kontakcie i ustaleniu szczegółów.

### Wsparcie

| Wariant | Zakres |
|---|---|
| Darmowa | Dokumentacja i zgłoszenia w publicznym repo instalatora, bez gwarancji odpowiedzi |
| Płatna | E-mail, odpowiedź w ciągu 2 dni roboczych, przez okres licencji |
| Hostowana | SLA: dostępność 99,5% w miesiącu, reakcja na awarię w ciągu 4 godzin w dni robocze |

---

## 2. Licencja i aktualizacje (ZAAKCEPTOWANE)

Jeden publiczny obraz `search-core` dla wszystkich. Funkcje płatne odblokowuje podpisany plik licencji.

| Element | Ustalenie |
|---|---|
| Rejestr obrazów | Publiczny, bez tokenów |
| Licencja | Plik podpisany naszym kluczem, weryfikowany offline w `gateway` |
| Status licencji w panelu | `search-panel` pyta `gateway` przez API; nie weryfikuje licencji sam |
| Zakres | Jedna instalacja, dowolna liczba sklepów |
| Pola licencji | `owner`, `instance_id`, `updates_until` |
| `instance_id` | UUID generowany przez `install.sh` przy pierwszej instalacji, zapisany w `.env` |
| Pole `updates_until` | Data zakupu + 12 miesięcy; przy odnowieniu według wierszy „Odnowienie” |
| Data wydania obrazu | Wbudowana w obraz przy buildzie |
| Po `updates_until` | Klient zachowuje pakiet płatny i wersję zaktualizowaną w okresie licencji; nie przechodzi na wersję darmową |
| Łatki bezpieczeństwa i nowe funkcje po `updates_until` | Brak |
| Aktualizacja do wersji wydanej > `updates_until` | `install.sh` odmawia i podaje ostatnią wersję objętą licencją |
| Brak licencji | Wersja darmowa |
| Przejście darmowa → płatna | Dodanie pliku licencji, bez reinstalacji |
| Odnowienie | Nowy plik licencji z nowym `updates_until`; cena do ustalenia |
| Odnowienie przed wygaśnięciem | `updates_until` = koniec obecnej licencji + 12 miesięcy |
| Odnowienie po wygaśnięciu | `updates_until` = data odnowienia + 12 miesięcy |

Model dystrybucji nie zmienia obrazu. Instalacja na serwerze klienta i instalacja wykonywana przez nas używają tego samego `install.sh`.

Odrzucone: prywatny rejestr z tokenem dla każdego użytkownika. Wymaga rejestracji także od darmowych i ręcznej obsługi tokenów.

- [ ] Format pliku licencji i klucz podpisu (Ed25519)
- [ ] Data wydania wbudowana w obraz (build-arg w CI)
- [ ] Sprawdzenie licencji w `gateway` przy starcie
- [ ] `gateway`: endpoint ze statusem licencji dla panelu
- [ ] `install.sh`: blokada aktualizacji do wersji wydanej po `updates_until`
- [ ] Narzędzie do generowania licencji (poza obrazem)

---

## 3. Podział funkcji darmowa / płatna (ZAAKCEPTOWANE)

| Ustalenie | Wartość |
|---|---|
| Limit sklepów | Darmowa: 1; płatna i hostowana: brak |
| Limit produktów | Darmowa: 1000; płatna i hostowana: brak |
| Feed powyżej limitu | Import pierwszych 1000 produktów; panel pokazuje liczbę pominiętych |
| Panel klienta | W obu wersjach |
| Funkcje płatne w darmowym panelu | Widoczne i zablokowane, z opisem korzyści |
| Wersja hostowana | Wszystkie funkcje płatne |

- [ ] Sprawdzenie limitu sklepów przy dodaniu sklepu
- [ ] Sprawdzenie limitu produktów przy imporcie feedu i uploadzie XML

### Zasilanie katalogu i wyszukiwanie (ZAAKCEPTOWANE)

| Funkcja | Darmowa | Płatna |
|---|---|---|
| Search API: `/search`, wyniki dla sklepu | ✓ | ✓ |
| Feed XML z URL, pobierany cyklicznie, interwał bez limitu | ✓ | ✓ |
| Upload pliku XML w panelu | ✓ | ✓ |
| Import API: push produktów, aktualizacja na żywo | 🔒 | ✓ |

Nazewnictwo: „Search API" odpowiada wynikami, „Import API" przyjmuje produkty.

Feed XML to etap E3, Import API to etap E5 (sekcja 10).

### Funkcje panelu (ZAAKCEPTOWANE)

| Funkcja | Darmowa | Płatna |
|---|---|---|
| Logowanie, sklepy, klucze API | ✓ | ✓ |
| Konfiguracja feedu XML i status importów | ✓ | ✓ |
| Testowe wyszukiwanie w panelu | ✓ | ✓ |
| Analityka: top 10 fraz z 7 dni | ✓ | ✓ |
| Analityka pełna: trendy, frazy bez wyników, eksport | 🔒 | ✓ |
| Synonimy | 🔒 | ✓ |
| Strojenie wyników (alfa keyword/wektory, priorytet pól) | 🔒 | ✓ |
| Merchandising: pin, boost, hide | 🔒 | ✓ |

---

## 4. Obrazy (ZAAKCEPTOWANE)

| Obraz | Runtime | Zawartość | Wersja |
|---|---|---|---|
| `search-core` | Python | Role `gateway`, `embed`, `worker` + model ONNX | `vX.Y.Z` |
| `search-panel` | PHP/Symfony | Panel klienta | `vX.Y.Z`, ten sam tag |
| `search-model` | — | Model MiniLM i tokenizer; używany tylko przy buildzie `search-core` | `minilm-v1` |
| Meilisearch, Redis, Postgres | Oficjalne obrazy | — | Przypięte w compose |

Stack instalacji: `search-core` w trzech rolach, `search-panel`, Meilisearch, Redis, Postgres.

Oba nasze obrazy są publiczne w GHCR (`ghcr.io/<org>/search-core`, `ghcr.io/<org>/search-panel`). `install.sh` pobiera komplet jedną komendą.

---

## 5. Wersja hostowana (ZAAKCEPTOWANE)

| Ustalenie | Wartość |
|---|---|
| Instancja | Osobna per klient, bez współdzielenia stacku |
| Serwer | Osobny VPS per klient (np. Hetzner, 8 GB RAM) |
| Koszt VPS | Płaci klient, w cenie abonamentu |
| SLA i aktualizacje | Wliczone w cenę abonamentu; zakres SLA w sekcji 1 |
| Cena abonamentu | Do ustalenia |
| Koniec abonamentu | Usunięcie VPS klienta |
| Dane po końcu abonamentu | Ostatni backup przechowywany 30 dni, potem usuwany |
| Eksport danych | Na prośbę klienta archiwum backupu, przywracane przez `install.sh` na jego serwerze |
| Domena | `<klient>.<nasza-domena>`: panel pod `/panel`, API pod `/api` |
| DNS i TLS | My; klient nie konfiguruje niczego |
| Instalacja | Ten sam `install.sh` co w wersji płatnej |
| Licencja | Płatna, wystawiana przez nas na czas abonamentu |
| Przedłużenie licencji | Po każdej wpłacie nowy plik z `updates_until` = koniec opłaconego okresu; na start ręcznie narzędziem do generowania licencji |
| Aktualizacje i backupy | My |

Odrzucone: wspólna instancja dla wielu klientów hostowanych (multi-merchant na jednym stacku) oraz kilka instancji na jednym serwerze (wspólne CPU).

- [ ] `install.sh`: przywracanie instalacji z archiwum backupu
- [ ] Usuwanie backupu 30 dni po końcu abonamentu

---

## 6. Repozytoria (ZAAKCEPTOWANE)

| Repozytorium | Widoczność | Zawartość |
|---|---|---|
| Główne (monorepo) | Prywatne | `core/`, `panel/`, `infra/`, plany |
| Instalator | Publiczne | `infra/` wydzielone przez `git subtree split`: `install.sh`, compose prod, `.env.example`, bloki proxy |

Instalacja darmowa: `git clone <repo-instalatora> && ./install.sh`. Aktualizacja: `git pull && ./install.sh`.

Odrzucone: kod publiczny na licencji source-available oraz instalator jako plik do pobrania ze strony.

- [ ] Granica `infra/`: zero kodu aplikacji, zero odwołań do `core/` i `panel/` poza tagiem obrazu
- [ ] CI: publikacja `git subtree split --prefix=infra` do publicznego repo przy tagu `vX.Y.Z`

### Ochrona licencji

| Element | Ustalenie |
|---|---|
| Moduł licencji i moduły funkcji płatnych | Kompilowane do `.so` (Cython/Nuitka) w buildzie `search-core` |
| Pozostały kod Pythona i PHP | Czytelny w publicznym obrazie |
| Panel | Bez logiki licencji; status pobiera z `gateway` (sekcja 2) |
| Pole `owner` | Widoczne w panelu i w odpowiedziach API |
| Obejście licencji | Łamie EULA (sekcja 7) |

- [ ] Build `search-core`: kompilacja modułów licencji i funkcji płatnych do `.so`
- [ ] Panel i API: wyświetlanie `owner` z licencji

---

## 7. EULA (ZAAKCEPTOWANE)

### Wersja darmowa (ZAAKCEPTOWANE)

| Zapis | Treść |
|---|---|
| Dozwolone | Użycie dla własnego sklepu, także komercyjne |
| Zakres | Jedna darmowa instalacja na podmiot (firmę albo osobę) |
| Zabronione | Oferowanie osobom trzecim jako hostingu, SaaS lub usługi zarządzanej |
| Zabronione | Obchodzenie lub modyfikacja sprawdzania licencji |

### Wersja płatna (ZAAKCEPTOWANE)

| Zapis | Treść |
|---|---|
| Zakres | Jedna licencja = jedna instalacja (`instance_id`), dowolna liczba sklepów |
| Druga instalacja | Wymaga osobnej licencji, także serwer testowy |
| Agencja | Osobna licencja dla każdej instalacji u klienta |

- [ ] Licencja wersji darmowej z ograniczeniem odpowiedzialności, przegląd prawnika przed publikacją obrazów w GHCR (E8)
- [ ] Warunki wersji płatnej, przegląd prawnika przed pierwszą sprzedażą licencji
- [ ] Umowa powierzenia przetwarzania danych (RODO) przed pierwszym klientem hostowanym

---

## 8. Start od zera (ZAAKCEPTOWANE)

Projekt budujemy od nowa. Prototyp leży w `old_code/` jako wzór i jest usuwany po przeniesieniu ostatniej funkcji.

| Ustalenie | Wartość |
|---|---|
| Kod prototypu | `old_code/`, tylko do podglądu |
| Ostatni commit prototypu | `051b5c2` na `master` |
| Sposób pracy | Jedna funkcjonalność na raz, przeniesiona z `old_code/` po uproszczeniu i akceptacji |
| Cel | Maksymalnie prosty projekt |

Odrzucone: przenoszenie całych modułów bez przepisywania. Prototyp urósł ponad potrzeby obecnego etapu.

- [ ] Tag `v0-prototype` na `051b5c2` (wykonuje użytkownik)

---

## 9. Zasady prostoty (ZAAKCEPTOWANE)

Zasady prostoty i sposób przenoszenia kodu z `old_code/` są w [`CLAUDE.md`](./CLAUDE.md).

---

## 10. Kolejność prac (PROPOZYCJA)

| Etap | Zakres | Wzór w `old_code/` |
|---|---|---|
| E0 | `install.sh` + compose: `search-core` z `/health` | `docker-compose.yml`, `core/Dockerfile` |
| E1 | Wyszukiwanie: rola `embed` (ONNX) + `gateway` `/search` dla jednego sklepu; dochodzi Meilisearch | `core/app/embed/`, `core/app/gateway/main.py`, `core/scripts/export_onnx.py`, `core/entrypoint.sh` |
| E2 | Sklepy i klucze API + Alembic od pierwszej tabeli; dochodzi Postgres | `core/app/models.py`, `keys.py`, `merchants.py`, `gateway/admin.py` |
| E3 | Import feedu XML przez `worker`; dochodzi Redis | brak, nowy kod |
| E4 | Licencja | brak, nowy kod |
| E5 | Import API (funkcja płatna) | brak, nowy kod |
| E6 | Panel Symfony: funkcje darmowe | brak, nowy kod |
| E7 | Panel Symfony: funkcje płatne | brak, nowy kod |
| E8 | CI → GHCR, publiczne repo instalatora, EULA | brak, nowy kod |
| E9 | Wersja hostowana: VPS, DNS, TLS, backupy | brak, nowy kod |
| E10 | Wydanie `v1.0.0` | — |

Serwis wchodzi w etapie z kodem, który go używa i testuje. Sekrety serwisu dochodzą do `.env` w tym samym etapie.

### E0. Szkielet instalacji (ZAAKCEPTOWANE)

Przebieg `install.sh`:

| Krok | Działanie | Warunek |
|---|---|---|
| 1 | Sprawdza `docker` i `docker compose` v2 | Brak → komunikat i `exit 1` |
| 2 | Generuje `instance_id` (UUID) i zapisuje `.env` z `.env.example` | Tylko gdy brak `.env` (świeża instalacja) |
| 3 | Zostawia istniejący `.env` bez zmian | Gdy `.env` istnieje (aktualizacja) |
| 4 | Uruchamia `docker compose up -d` | — |
| 5 | Czeka na `GET /health` gateway i wypisuje wynik | Brak odpowiedzi po limicie czasu → `exit 1` |

Pliki:

| Plik | Zakres |
|---|---|
| `infra/install.sh` | Kroki 1–5 |
| `infra/docker-compose.yml` | Serwis `search-core` z obrazu `${REGISTRY}/search-core:${VERSION}`, healthcheck, port tylko na `127.0.0.1` |
| `infra/.env.example` | Wzór `.env`: `INSTANCE_ID`, `REGISTRY`, `VERSION`, port gateway; do E8 domyślnie `REGISTRY=local`, `VERSION=dev` |
| `core/Dockerfile` | `python:3.12-slim`, użytkownik bez roota, FastAPI + uvicorn |
| `core/requirements.txt` | `fastapi`, `uvicorn` |
| `core/app/main.py` | `GET /health` |

Obraz w dev, przed CI (E8):

```sh
docker build -t local/search-core:dev core/
./infra/install.sh
```

Compose nie buduje obrazu. `infra/` nie odwołuje się do `core/` (sekcja 6).

- [ ] `install.sh`: kroki 1–5
- [ ] `docker-compose.yml` i `.env.example`
- [ ] `search-core`: minimalny obraz z `GET /health`
- [ ] Weryfikacja: `./install.sh` na czystym katalogu stawia stack, drugie uruchomienie niczego nie psuje

### E1. Wyszukiwanie hybrydowe (ZAAKCEPTOWANE)

Przebieg `/search`:

```
POST /search {"query": "bateria podtynkowa czarna"}
  1. Bramki: token wygląda na SKU/EAN albo fraza < 3 słów → tylko słowa kluczowe
  2. W pozostałych przypadkach embed zamienia frazę na wektor 384 liczb
  3. Meilisearch szuka hybrydowo, semanticRatio 0.2
  → JSON z produktami
```

Role `search-core`:

`search-core` to jeden obraz uruchamiany w kilku rolach. Rolę wybiera argument startowy.

| Rola | Zadanie |
|---|---|
| `gateway` | Jedyne wejście z zewnątrz: `/health`, `/search`. Decyduje, czy fraza potrzebuje wektora, pyta `embed` i Meilisearch, zwraca wyniki sklepowi. W E2 dochodzą klucze API, w E4 licencja |
| `embed` | Trzyma w pamięci model MiniLM (ONNX, ~0,5 GB RAM). `POST /embed` zamienia listę tekstów na wektory |
| `import` | Jednorazowy import pliku XML do indeksu; kończy działanie po imporcie |

Embedding to zapis znaczenia tekstu jako 384 liczb. Teksty o podobnym znaczeniu dostają bliskie wektory:

```
"kran do łazienki"    → [0.12, -0.40, 0.88, ...]
"bateria umywalkowa"  → [0.11, -0.38, 0.85, ...]   # close
"kabel HDMI"          → [-0.70, 0.22, -0.15, ...]  # far
```

| Moment | Co liczy `embed` |
|---|---|
| Import | Wektor każdego produktu, zapisywany w Meilisearch |
| Wyszukiwanie | Wektor frazy; Meilisearch szuka produktów o najbliższych wektorach |

`embed` jest osobną rolą. Model ładuje się raz na instalację, a liczenie wektorów przy imporcie nie spowalnia `gateway`.

Import testowy:

```sh
cp ceneo.xml infra/data/
docker compose run --rm gateway import /data/ceneo.xml
```

| Krok importu | Działanie |
|---|---|
| 1 | Tworzy indeks `products` z embedderem `userProvided`, 384 wymiary |
| 2 | Czyta XML strumieniowo (format Ceneo: `<o>`, `name`, `desc`, `cat`, `attrs`) |
| 3 | Co 256 produktów pobiera wektory z `embed` i wysyła paczkę do Meilisearch |
| 4 | Wypisuje liczbę zaimportowanych i pominiętych produktów |

Uproszczenia względem `old_code/`:

| Prototyp | E1 |
|---|---|
| Etap buildu z PyTorch i `export_onnx.py` | Gotowy `onnx/model.onnx` z Hugging Face (470 MB, Apache 2.0) w naszym obrazie `search-model` |
| `transformers` jako tokenizer | `tokenizers` z `tokenizer.json` modelu |
| `/embed/query` i `/embed/batch` | Jeden `POST /embed` z listą tekstów |

Model w obrazie `search-model`:

| Ustalenie | Wartość |
|---|---|
| Źródło | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` z Hugging Face |
| Pobranie | Raz, przy budowie `search-model:minilm-v1` |
| Build `search-core` | Kopiuje model z `search-model`; nie łączy się z Hugging Face |
| Dev przed E8 | `docker build -t local/search-model:minilm-v1 core/model/` |
| Od E8 | `search-model` w GHCR obok `search-core` |
| Zmiana modelu | Nowy tag, np. `minilm-v2`, i reindeksacja produktów |
| Indeks per sklep, klucze API, Postgres | Jeden indeks `products`, bez autoryzacji, port tylko na `127.0.0.1` |
| ~20 zmiennych w `config.py` | Tylko zmienne używane w E1 |

Pliki:

| Plik | Zakres |
|---|---|
| `core/model/Dockerfile` | Obraz `search-model:minilm-v1`: tylko `model.onnx` i `tokenizer.json` pobrane z Hugging Face |
| `core/Dockerfile` | Model kopiowany z `search-model` (`COPY --from`), `onnxruntime`, `tokenizers`, `httpx` |
| `core/entrypoint.sh` | Wybór roli: `gateway`, `embed`, `import` |
| `core/app/main.py` | Rola `gateway`: `/health`, `/search` |
| `core/app/gates.py` | Bramki SKU/EAN i krótkiej frazy |
| `core/app/embed.py` | Rola `embed`: ładowanie modelu, mean pooling, normalizacja L2, `POST /embed` |
| `core/app/meili.py` | Wywołania Meilisearch wspólne dla `gateway` i `import` |
| `core/app/importer.py` | Rola `import`: kroki 1–4 |
| `infra/docker-compose.yml` | Serwisy `gateway`, `embed`, `meilisearch`; wolumen danych Meili; `./data` montowane tylko do odczytu |
| `infra/install.sh` | Generowanie `MEILI_MASTER_KEY` przy świeżej instalacji |

- [ ] Obraz `search-model:minilm-v1` budowany raz z Hugging Face
- [ ] Rola `embed` z modelem z `search-model`
- [ ] Rola `gateway`: `/search` z bramkami i wyszukiwaniem hybrydowym
- [ ] Rola `import`: jednorazowy import pliku XML
- [ ] Meilisearch w compose, `MEILI_MASTER_KEY` w `install.sh`
- [ ] Weryfikacja: import `ceneo.xml` (~90 tys. produktów), wyszukiwanie zwraca trafne wyniki dla frazy opisowej i dla kodu EAN