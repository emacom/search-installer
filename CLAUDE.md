# semantic-search

Wyszukiwarka hybrydowa dla sklepów e-commerce (PL). Wersja darmowa, płatna i hostowana z jednego zestawu obrazów.

## Źródła prawdy

| Plik | Rola |
|---|---|
| `nowy-plan.md` | Jedyny obowiązujący plan: model sprzedaży, decyzje, kolejność etapów |
| `old_code/` | Prototyp tylko do podglądu; usuwany po przeniesieniu ostatniej funkcji |
| `~/.claude/CLAUDE.md` | Styl dokumentacji i kodu; obowiązuje bez powtarzania tutaj |

## Prostota

- Plik, zależność, zmienna env i abstrakcja powstają w etapie, który ich używa
- Bez warstw pośrednich (service, repository, factory, manager) przy jednym użyciu
- Biblioteka standardowa przed nową zależnością
- Jedna droga instalacji: `install.sh` dla dev, darmowej, płatnej i hostowanej
- Bez konfiguracji, flag i punktów rozszerzeń na przyszłość
- Etap kończy się funkcją, która instaluje się przez `install.sh` i działa

## Przenoszenie z `old_code/`

| Krok | Treść |
|---|---|
| 1 | Pokaż, co z `old_code/` jest wzorem dla bieżącego etapu |
| 2 | Zaproponuj wersję uproszczoną: lista plików i ich zakres |
| 3 | Pisz kod dopiero po akceptacji |
| 4 | Nie importuj i nie kopiuj z `old_code/` bez akceptacji |

## Praca z użytkownikiem

- Pytania decyzyjne zadawaj tekstem, po jednym, z rekomendacją
- Każdą decyzję zapisuj w `nowy-plan.md`
- Nie wykonuj operacji zapisu w git; podaj nazwę commita po angielsku
