# Plan — Panel klienta (dawna Faza 4)

> Wydzielone z głównego [`plan.md`](../plan.md), który trzyma **zasady przekrojowe**
> (obowiązują też tutaj), dema/GTM i notatki techniczne. Pozostałe obszary:
> [`core/plan.md`](../core/plan.md) (rdzeń), [`infra/plan.md`](../infra/plan.md) (dystrybucja).

**Cel:** warstwa, która różnicuje od „samego API". To jest **produkt**, nie dodatek.
**Ryzyko: INŻYNIERYJNE** — wykonalne, znane wzorce.
**Zależności:** Faza 2 (merchanci + klucze API) i Faza 3 (statusy importów do pokazania) — [`core/plan.md`](../core/plan.md).

**Runtime:** PHP/Symfony, osobny obraz `search-panel` wydawany pod tym samym tagiem
`vX.Y.Z` co `search-core` (decyzja przekrojowa w głównym planie). Panel **nie jest**
rolą rdzenia — inny runtime, osobny obraz.

---

## Panel — szkielet
- [ ] Frontend panelu (logowanie merchanta, podstawowy layout)
- [ ] Auth panelu (sesje / JWT), oddzielone od kluczy API
- [ ] Widok konfiguracji feedu i statusu importów

## Konfiguracja wyszukiwania
- [ ] Suwak alfa (keyword vs wektory) per merchant — domyślna 0.2 to wartość dla łazienek, każda domena stroi własną
- [ ] **Słownik synonimów per merchant** (Meili per-indeks) — domenowy: „małe napięcie"→„niskonapięciowy", „trampki"→„tenisówki" itd.; definiowany przez klienta/preset
- [ ] Reguły rankingowe (priorytet pól: title > description, priorytet SKU)
- [ ] Zapis configu per merchant + zastosowanie w gateway

## Merchandising
> **Uwaga:** Meilisearch nie ma reguł rankingowych per fraza tak bogatych jak OpenSearch. Pin/boost/hide trzeba w dużej mierze realizować **po stronie gatewaya** (reranking wyników z silnika wg reguł z Postgresa) zamiast w samym silniku. Wykonalne, ale to praca po naszej stronie — i sygnał ostrzegawczy: jeśli merchandising stanie się sercem produktu, to argument za migracją na OpenSearch.
- [ ] **Pin** — wypchnięcie produktu na pierwszą pozycję dla frazy (reranking w gateway)
- [ ] **Boost** — podbicie produktu dla frazy (reranking w gateway lub `rankingRules`)
- [ ] **Hide** — ukrycie produktu (filtr w query / reranking)
- [ ] Reguły merchandisingowe stosowane w warstwie gatewaya po odpowiedzi z silnika
- [ ] Tabela reguł merchandisingu (PostgreSQL, per merchant + fraza)

## Analityka
- [ ] Logowanie zapytań (co klienci wyszukują)
- [ ] **Zero-result queries** (zapytania bez wyników — bardzo wartościowe dla sklepu)
- [ ] Top frazy, trendy w czasie
- [ ] Dashboard analityczny w panelu

## Weryfikacja
- [ ] Zmiana alfy w panelu realnie zmienia wyniki
- [ ] Pin/hide/boost działają per fraza
- [ ] Zero-result queries się zbierają i są widoczne

---

## Otwarte rozstrzygnięcia (z sesji dystrybucyjnej)

Runtime PHP/Symfony jest **potwierdzony** (skill-fit; alternatywa „panel jako 4. rola
rdzenia w Pythonie" była rozważona i odrzucona — nie wracamy bez nowego powodu).
Otwarte zostaje:

- [ ] **Packaging obrazu:** PHP-FPM + nginx vs FrankenPHP
- [ ] **Granica danych w Postgresie:** wspólna baza z rdzeniem czy osobna
- [ ] **Jak panel gada z control-plane:** przez `/admin/*` po API czy zapisem wprost do DB

> Te trzy rozstrzygnięcia dotykają też instalatora (dwie migracje: Alembic + Doctrine)
> — patrz [`infra/plan.md`](../infra/plan.md).
