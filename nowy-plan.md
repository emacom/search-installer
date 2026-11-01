# Nowy plan — model sprzedaży i dystrybucji

> Dokument roboczy. Każda sekcja przechodzi akceptację osobno.
> Status sekcji: `PROPOZYCJA` → `ZAAKCEPTOWANE`.
> Po akceptacji całości zastępuje sekcję „Model dystrybucji" w [`plan.md`](./plan.md) i rozdział „Ochrona i model biznesowy" w [`infra/plan.md`](./infra/plan.md).

---

## 1. Oferta — trzy warianty (ZAAKCEPTOWANE)

| Wariant | Serwer | Instalacja, aktualizacje, backupy | Funkcje | Cena | Aktualizacje |
|---|---|---|---|---|---|
| Darmowa | Klienta | Klient | Podstawowe | 0 zł | Wszystkie wersje |
| Płatna | Klienta | Klient | Podstawowe + płatne | ~2000 zł | Funkcje płatne: 12 miesięcy od zakupu (sekcja 4) |
| Hostowana | Nasz, kupiony przez nas | My | Podstawowe + płatne | Abonament miesięczny (licencja + hosting) | Zawsze najnowsza |

Na serwerze klienta niczego nie instalujemy.

---

## 2. Stan prototypu (`old_code/`, wzór do przenoszenia)

| Obszar | Stan |
|---|---|
| `core/` → obraz `search-core` | Gotowy: role `gateway`, `embed`, `worker` (worker bez jobów) |
| Multi-merchant, klucze API, `/admin` | Gotowe (Faza 2) |
| Ingest, mapowanie feedu | Brak (Faza 3) |
| `panel/` (PHP/Symfony) | Tylko plan |
| `infra/install.sh`, compose prod, CI | Tylko plan |
| Migracje DB | `create_all`, brak Alembic |
| Licencjonowanie, limity wariantów | Brak |

Stack u klienta: `search-core` ×3 role + Meilisearch + Redis + Postgres (+ panel).

---

## 3. Pytania otwarte

| # | Pytanie | Odpowiedź |
|---|---|---|
| 1.1 | Wersja podstawowa: darmowa czy płatna tańsza? | Darmowa, publicznie do pobrania |
| 1.2 | Mechanizm ograniczeń: jeden obraz + klucz licencyjny czy osobne buildy? | Jeden obraz + podpisana licencja weryfikowana offline |
| 1.3 | Bramka aktualizacji: dostęp do prywatnego repo czy do prywatnego rejestru obrazów? | ~~Rejestr obrazów, token per klient~~ — zastąpione przez 2.1 |
| 1.4 | Multi-merchant w self-hosted: jeden sklep czy wiele? | Bez limitu w każdym wariancie |
| 2.1 | Jeden obraz jest publiczny (wersja darmowa), więc token do rejestru nie blokuje aktualizacji. Co je blokuje? | Data `updates_until` w licencji (sekcja 4) |
| 2.2 | Model „my instalujemy": nasz serwer + abonament czy serwer klienta + usługa instalacji i opieki? | Nasz serwer, abonament miesięczny; my hostujemy, aktualizujemy, robimy backupy (sekcja 1) |
| 2.3 | Które funkcje są tylko w wersji płatnej? | Bez limitu produktów; panel w obu wersjach, w darmowej okrojony z widocznymi zablokowanymi funkcjami (sekcja 5) |
| 2.4 | Podział funkcji panelu darmowa / płatna (sekcja 5) | Zaakceptowany (sekcja 5) |
| 2.5 | Czym różni się zasilanie katalogu? | `/search` w obu wersjach; darmowa tylko XML, płatna XML + import przez API (sekcja 5) |
| 2.6 | Jak często wersja darmowa pobiera feed XML? | Bez limitu w obu wersjach; interwał ustawia klient (sekcja 5) |
| 2.7 | Model cenowy wersji hostowanej? | Odłożone |
| 2.8 | Panel: osobny obraz PHP czy rola w jednym obrazie `search-core`? | Dwa obrazy, panel w Symfony (sekcja 6) |
| 2.9 | Wersja hostowana: wspólna instancja dla wielu klientów czy osobna per klient? | Osobna instancja per klient (sekcja 7) |
| 2.10 | Wersja hostowana: osobny serwer per klient czy kilka instancji na jednym serwerze? | Osobny VPS per klient (sekcja 7) |
| 2.11 | Wersja hostowana: pod jaką domeną działa instancja klienta? | Subdomena naszej domeny; DNS i TLS po naszej stronie (sekcja 7) |
| 2.12 | Gdzie publikujemy publiczne obrazy? | GHCR (sekcja 6) |
| 2.13 | Które repozytoria są publiczne: kod, instalator? | Kod prywatny, instalator publiczny (sekcja 8) |
| 2.14 | Co EULA pozwala robić z wersją darmową? | Użycie dla własnych sklepów, także komercyjne; zakaz odsprzedaży jako usługi (sekcja 9) |
| 2.15 | Na co wystawiana jest licencja płatna? | Jedna licencja = jedna instalacja, dowolna liczba sklepów (sekcje 4, 9) |

---

## 4. Licencja i aktualizacje (ZAAKCEPTOWANE)

Jeden publiczny obraz `search-core` dla wszystkich. Funkcje płatne odblokowuje podpisany plik licencji.

| Element | Ustalenie |
|---|---|
| Rejestr obrazów | Publiczny, bez tokenów |
| Licencja | Plik podpisany naszym kluczem, weryfikowany offline w obrazie |
| Zakres | Jedna instalacja, dowolna liczba sklepów |
| Pola licencji | `owner`, `instance_id`, `updates_until` |
| `instance_id` | UUID generowany przez `install.sh` przy pierwszej instalacji, zapisany w `.env` |
| Pole `updates_until` | Data końca roku aktualizacji |
| Data wydania obrazu | Wbudowana w obraz przy buildzie |
| Wersja wydana ≤ `updates_until` | Funkcje płatne działają bezterminowo |
| Wersja wydana > `updates_until` | Działa jak wersja darmowa |
| Brak licencji | Wersja darmowa |
| Przejście darmowa → płatna | Dodanie pliku licencji, bez reinstalacji |
| Odnowienie | Nowy plik licencji z przesuniętym `updates_until` |

Model dystrybucji nie zmienia obrazu. Instalacja na serwerze klienta i instalacja wykonywana przez nas używają tego samego `install.sh`.

Odrzucone: prywatny rejestr z tokenem dla każdego użytkownika. Wymaga rejestracji także od darmowych i ręcznej obsługi tokenów.

- [ ] Format pliku licencji i klucz podpisu (Ed25519)
- [ ] Data wydania wbudowana w obraz (build-arg w CI)
- [ ] Sprawdzenie licencji w `gateway` przy starcie
- [ ] Narzędzie do generowania licencji (poza obrazem)

---

## 5. Podział funkcji darmowa / płatna (ZAAKCEPTOWANE)

| Ustalenie | Wartość |
|---|---|
| Limit produktów | Brak w każdym wariancie |
| Limit sklepów | Brak w każdym wariancie |
| Panel klienta | W obu wersjach |
| Funkcje płatne w darmowym panelu | Widoczne i zablokowane, z opisem korzyści |
| Wersja hostowana | Wszystkie funkcje płatne |

### Zasilanie katalogu i wyszukiwanie (ZAAKCEPTOWANE)

| Funkcja | Darmowa | Płatna |
|---|---|---|
| Search API: `/search`, wyniki dla sklepu | ✓ | ✓ |
| Feed XML z URL, pobierany cyklicznie, interwał bez limitu | ✓ | ✓ |
| Upload pliku XML w panelu | ✓ | ✓ |
| Import API: push produktów, aktualizacja na żywo | 🔒 | ✓ |

Nazewnictwo: „Search API" odpowiada wynikami, „Import API" przyjmuje produkty. Samo „API" w ofercie jest dwuznaczne.

Feed XML staje się trybem podstawowym w Fazie 3 rdzenia. Import przez API idzie po nim.

- [ ] Zamiana kolejności w [`core/plan.md`](./core/plan.md), Faza 3: feed pull z URL przed push batch ingestion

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

## 6. Obrazy (ZAAKCEPTOWANE)

| Obraz | Runtime | Zawartość | Wersja |
|---|---|---|---|
| `search-core` | Python | Role `gateway`, `embed`, `worker` + model ONNX | `vX.Y.Z` |
| `search-panel` | PHP/Symfony | Panel klienta | `vX.Y.Z`, ten sam tag |
| Meilisearch, Redis, Postgres | Oficjalne obrazy | — | Przypięte w compose |

Oba nasze obrazy są publiczne w GHCR (`ghcr.io/<org>/search-core`, `ghcr.io/<org>/search-panel`). `install.sh` pobiera komplet jedną komendą.

Odrzucone: Docker Hub (limity pobrań anonimowych, osobna konfiguracja CI).

Odrzucone: panel jako czwarta rola `search-core` w Pythonie. Panel powstaje w Symfony.

---

## 7. Wersja hostowana (ZAAKCEPTOWANE)

| Ustalenie | Wartość |
|---|---|
| Instancja | Osobna per klient, bez współdzielenia stacku |
| Serwer | Osobny VPS per klient (np. Hetzner, 8 GB RAM), koszt wliczony w abonament |
| Koniec abonamentu | Usunięcie VPS klienta |
| Domena | `<klient>.<nasza-domena>`: panel pod `/panel`, API pod `/api` |
| DNS i TLS | My; klient nie konfiguruje niczego |
| Instalacja | Ten sam `install.sh` co w wersji płatnej |
| Licencja | Płatna, wystawiana przez nas na czas abonamentu |
| Aktualizacje i backupy | My |

Odrzucone: wspólna instancja dla wielu klientów hostowanych (multi-merchant na jednym stacku) oraz kilka instancji na jednym serwerze (wspólne CPU).

---

## 8. Repozytoria (ZAAKCEPTOWANE)

| Repozytorium | Widoczność | Zawartość |
|---|---|---|
| Główne (monorepo) | Prywatne | `core/`, `panel/`, `infra/`, plany |
| Instalator | Publiczne | `infra/` wydzielone przez `git subtree split`: `install.sh`, compose prod, `.env.example`, bloki proxy |

Instalacja darmowa: `git clone <repo-instalatora> && ./install.sh`. Aktualizacja: `git pull && ./install.sh`.

Publiczny obraz zawiera czytelny kod Pythona i PHP. Sprawdzenie licencji zatrzymuje uczciwego użytkownika. Obejście licencji łamie EULA (sekcja 9).

Odrzucone: kod publiczny na licencji source-available oraz instalator jako plik do pobrania ze strony.

- [ ] Granica `infra/`: zero kodu aplikacji, zero odwołań do `core/` i `panel/` poza tagiem obrazu
- [ ] CI: publikacja `git subtree split --prefix=infra` do publicznego repo przy tagu `vX.Y.Z`

---

## 9. EULA (ZAAKCEPTOWANE)

### Wersja darmowa (ZAAKCEPTOWANE)

| Zapis | Treść |
|---|---|
| Dozwolone | Użycie dla własnych sklepów, także komercyjne |
| Zabronione | Oferowanie osobom trzecim jako hostingu, SaaS lub usługi zarządzanej |
| Zabronione | Obchodzenie lub modyfikacja sprawdzania licencji |

Odrzucone: tylko użycie niekomercyjne (wersja darmowa traci sens dla sklepów) oraz brak ograniczeń (agencje konkurują z wersją hostowaną).

### Wersja płatna (ZAAKCEPTOWANE)

| Zapis | Treść |
|---|---|
| Zakres | Jedna licencja = jedna instalacja (`instance_id`), dowolna liczba sklepów |
| Druga instalacja | Wymaga osobnej licencji, także serwer testowy |
| Agencja | Osobna licencja dla każdej instalacji u klienta |

Odrzucone: licencja na firmę z dowolną liczbą instalacji oraz darmowa licencja na staging.

- [ ] Treść EULA przygotowana z prawnikiem przed publikacją pierwszej wersji

---

## 10. Start od zera (ZAAKCEPTOWANE)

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

## 11. Zasady prostoty (ZAAKCEPTOWANE)

Zasady prostoty i sposób przenoszenia kodu z `old_code/` są w [`CLAUDE.md`](./CLAUDE.md).

---

## 12. Kolejność prac (PROPOZYCJA)

| Etap | Zakres | Wzór w `old_code/` |
|---|---|---|
| E0 | `install.sh` + compose: Meili, Postgres, Redis, `search-core` z `/health` | `docker-compose.yml`, `core/Dockerfile`, `core/entrypoint.sh` |
| E1 | Wyszukiwanie: rola `embed` (ONNX) + `gateway` `/search` dla jednego sklepu | `core/app/embed/`, `core/app/gateway/main.py`, `core/scripts/export_onnx.py` |
| E2 | Sklepy i klucze API + Alembic od pierwszej tabeli | `core/app/models.py`, `keys.py`, `merchants.py`, `gateway/admin.py` |
| E3 | Import feedu XML przez `worker` | brak, nowy kod |
| E4 | Licencja | brak, nowy kod |
| E5 | Import API (funkcja płatna) | brak, nowy kod |
| E6 | Panel Symfony: funkcje darmowe | brak, nowy kod |
| E7 | Panel Symfony: funkcje płatne | brak, nowy kod |
| E8 | CI → GHCR, publiczne repo instalatora, EULA | brak, nowy kod |
| E9 | Wersja hostowana: VPS, DNS, TLS, backupy | brak, nowy kod |
| E10 | Wydanie `v1.0.0` | — |

### E0. Szkielet instalacji
- [ ] `install.sh`: sprawdzenie Dockera, generowanie `.env` z sekretami i `instance_id`
- [ ] `install.sh`: detekcja fresh vs update po wolumenach
- [ ] `docker-compose.yml`: Meili, Postgres, Redis, `search-core`
- [ ] `search-core`: minimalny obraz, rola `gateway` z `GET /health`
- [ ] Weryfikacja: `./install.sh` na czystym katalogu stawia stack, drugie uruchomienie niczego nie psuje
