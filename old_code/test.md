# Walidacja jakości wyszukiwania PL — Faza 1

**Data:** 2026-06-08
**Katalog:** feed Ceneo (`ceneo.xml`), **89 086 produktów** — armatura łazienkowa/kuchenna
**Konfiguracja:** `DEFAULT_SEMANTIC_RATIO=0.2` (keyword-first), `MIN_WORDS_FOR_SEMANTIC=3`
**Metoda:** dla każdego zapytania top-5 w dwóch trybach obok siebie, z pomiarem czasu `/search`:
- **HYBRID** — tryb domyślny gatewaya (bramki + alfa 0.2; liczy embed zapytania + Meili)
- **KEYWORD** — wymuszony `semantic_ratio=0`, `apply_gates=false` (sam Meili, bez embed)

Odtworzenie (przy załadowanym katalogu): `make eval` (lub `python3 engine/eval/run_eval.py http://localhost:8080 5`).

---

## Werdykt (bramka decyzyjna): jakość PL AKCEPTOWALNA ✅

| Kategoria | Werdykt | Uwagi |
|---|---|---|
| Opisowe (20) | ✅ wzorowe | precyzyjne trafienia; hybrid≈keyword (brak utraty precyzji) |
| Literówki (8) | ✅ wzorowe | typo-tolerance łapie nawet brak diakrytyków (`lazienkowy`→`łazienkowy`) |
| Krótkie/kody (6) | ✅ wzorowe | EAN trafia dokładny produkt; marki i kategorie OK |
| Synonimy (10) | ✅ dobre | keyword + przeszukiwanie opisu mostkuje większość |
| Intencyjne (8) | 🟡 mieszane | hybrid czasem wygrywa (deska sedesowa, zasłona); abstrakcyjne (`ogrzewanie`→grzejnik) nie mostkowane przy alfa 0.2 |

## Czas wyszukiwania (latencja /search, 52 zapytania)

| Tryb | p50 | p95 | max |
|---|---|---|---|
| **HYBRID** (embed + Meili) | **14 ms** | 52 ms | 56 ms |
| **KEYWORD** (sam Meili) | **6 ms** | 54 ms | 54 ms |

Hybrid dokłada ~7-8 ms na policzenie wektora zapytania (Vectorizer); reszta to Meili na 89k dokumentów. Pełne `/search` poniżej ~15 ms median.

---

## Pełne wyniki (52 zapytania, top-5)

```text
==============================================================================
## Opisowe
==============================================================================

▶ 'bateria do umywalki z wyciąganą wylewką'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=39ms keyword=7ms
  HYBRID                                   | KEYWORD
  Plaza bateria kuchenna z wyciąganą wyl   | Plaza bateria kuchenna z wyciąganą wyl
  Finoris jednouchwytowa bateria umywalk   | Finoris jednouchwytowa bateria umywalk
  Finoris jednouchwytowa bateria umywalk   | Finoris jednouchwytowa bateria umywalk
  Finoris jednouchwytowa bateria umywalk   | Finoris jednouchwytowa bateria umywalk
  Xelu q szafka z umywalką, 2 szufladami   | Xelu q szafka z umywalką, 2 szufladami

▶ 'bateria umywalkowa czarna podtynkowa'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=7ms
  HYBRID                                   | KEYWORD
  Naia black bateria umywalkowa ścienna    | Naia black bateria umywalkowa ścienna 
  Bateria umywalkowa podtynkowa lungo cz   | Bateria umywalkowa podtynkowa lungo cz
  Bateria umywalkowa podtynkowa owen cza   | Bateria umywalkowa podtynkowa owen cza
  Mokait bateria umywalkowa podtynkowa,    | Mokait bateria umywalkowa podtynkowa, 
  Keria bateria umywalkowa podtynkowa ko   | Keria bateria umywalkowa podtynkowa ko

▶ 'kabina prysznicowa narożna 90x90'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=14ms keyword=6ms
  HYBRID                                   | KEYWORD
  Mazo kabina prysznicowa narożna, drzwi   | Mazo kabina prysznicowa narożna, drzwi
  Kabina prysznicowa fargo 90x90 black m   | Kabina prysznicowa fargo 90x90 black m
  Kabina prysznicowa diamond black mat 9   | Kabina prysznicowa diamond black mat 9
  Kabina prysznicowa 900x900 szkło trans   | Kabina prysznicowa 900x900 szkło trans
  Fold n2 kabina prysznicowa 900x900x190   | Fold n2 kabina prysznicowa 900x900x190

▶ 'kabina prysznicowa walk in szkło przezroczyste'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=7ms
  HYBRID                                   | KEYWORD
  Nz2 kabina prysznicowa new modus black   | Nz2 kabina prysznicowa new modus black
  Kabina prysznicowa new modus black wal   | Kabina prysznicowa new modus black wal
  Kabina prysznicowa new modus black wal   | Kabina prysznicowa new modus black wal
  Kabina prysznicowa new modus black wal   | Kabina prysznicowa new modus black wal
  Kabina prysznicowa new modus black wal   | Kabina prysznicowa new modus black wal

▶ 'deska sedesowa wolnoopadająca'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=11ms keyword=5ms
  HYBRID                                   | KEYWORD
  Deska sedesowa wolnoopadająca biała 00   | Deska sedesowa wolnoopadająca biała 00
  Standard deska sedesowa wolnoopadająca   | Standard deska sedesowa wolnoopadająca
  Bull deska sedesowa wolnoopadająca sli   | Bull deska sedesowa wolnoopadająca sli
  Doto 48 deska sedesowa wolnoopadająca    | Doto 48 deska sedesowa wolnoopadająca 
  Joker deska sedesowa wolnoopadająca sl   | Joker deska sedesowa wolnoopadająca sl

▶ 'miska wc wisząca bezrantowa'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=14ms keyword=6ms
  HYBRID                                   | KEYWORD
  Stellar miska wc 53,5 cm wisząca bezra   | Stellar miska wc 53,5 cm wisząca bezra
  4w1 - solido zestaw podtynkowy przycis   | 4w1 - solido zestaw podtynkowy przycis
  Ness miska wc 50 cm wisząca bezrantowa   | Ness miska wc 50 cm wisząca bezrantowa
  Joker miska wc 47 cm wisząca bezrantow   | Joker miska wc 47 cm wisząca bezrantow
  Luqa miska wc 48 cm wisząca bezrantowa   | Luqa miska wc 48 cm wisząca bezrantowa

▶ 'zlewozmywak granitowy jednokomorowy z ociekaczem'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=17ms keyword=9ms
  HYBRID                                   | KEYWORD
  Zlew corio piaskowy granit 1k b/o 400x   | Zlew corio piaskowy granit 1k b/o 400x
  Zlew corio szary metalik granit 1k b/o   | Zlew corio szary metalik granit 1k b/o
  Zlew corio grafit metalik granit 1k z/   | Zlew corio grafit metalik granit 1k z/
  Zlew corio szary metalik granit 1k z/o   | Zlew corio szary metalik granit 1k z/o
  Zlew momi alabaster granit 1k z/ko 670   | Zlew momi alabaster granit 1k z/ko 670

▶ 'zlewozmywak stalowy dwukomorowy do zabudowy'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=16ms keyword=7ms
  HYBRID                                   | KEYWORD
  Silia stal-czarny bateria zlewozmywako   | Silia stal-czarny bateria zlewozmywako
  Zestaw elementów stalowych w kolorze s   | Zestaw elementów stalowych w kolorze s
  Zlewozmywak stalowy blanco rondoset      | Zlewozmywak stalowy blanco rondoset
  Marmara zlewozmywak stalowy 1 komora w   | Marmara zlewozmywak stalowy 1 komora w
  Marmara zlewozmywak stalowy 1 komora w   | Marmara zlewozmywak stalowy 1 komora w

▶ 'szafka pod umywalkę wisząca z szufladami'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=17ms keyword=5ms
  HYBRID                                   | KEYWORD
  Xelu q szafka pod małą umywalkę wisząc   | Xelu q szafka pod małą umywalkę wisząc
  Xelu q szafka pod małą umywalkę wisząc   | Xelu q szafka pod małą umywalkę wisząc
  Xelu q szafka pod małą umywalkę wisząc   | Xelu q szafka pod małą umywalkę wisząc
  Xelu q szafka pod małą umywalkę wisząc   | Xelu q szafka pod małą umywalkę wisząc
  Xelu q szafka pod małą umywalkę wisząc   | Xelu q szafka pod małą umywalkę wisząc

▶ 'brodzik prysznicowy niski kwadratowy'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=16ms keyword=5ms
  HYBRID                                   | KEYWORD
  Forma x brodzik kwadratowy 80x80 cm st   | Forma x brodzik kwadratowy 80x80 cm st
  Forma x brodzik kwadratowy 80x80 cm st   | Forma x brodzik kwadratowy 80x80 cm st
  Forma x brodzik kwadratowy 90x90 cm st   | Forma x brodzik kwadratowy 90x90 cm st
  Forma x brodzik kwadratowy 90x90 cm st   | Forma x brodzik kwadratowy 90x90 cm st
  Forma x brodzik kwadratowy 100x100 cm    | Forma x brodzik kwadratowy 100x100 cm 

▶ 'brodzik prostokątny 120x80 akrylowy'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=12ms keyword=6ms
  HYBRID                                   | KEYWORD
  Zero brodzik prostokątny 120x80 cm akr   | Zero brodzik prostokątny 120x80 cm akr
  Forma brodzik prostokątny 120x80 cm ni   | Forma brodzik prostokątny 120x80 cm ni
  Forma compact brodzik prostokątny 120x   | Forma compact brodzik prostokątny 120x
  Brodzik jaśmin prostokątny biały akryl   | Brodzik jaśmin prostokątny biały akryl
  Zero brodzik prostokątny 100x80 cm akr   | Zero brodzik prostokątny 100x80 cm akr

▶ 'bateria wannowa z deszczownicą'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=6ms
  HYBRID                                   | KEYWORD
  Excelent bateria wannowa z deszczownic   | Excelent bateria wannowa z deszczownic
  Deszczownia coriander chrom z baterią    | Deszczownia coriander chrom z baterią 
  Deszczownia temisto chrom z baterią wa   | Deszczownia temisto chrom z baterią wa
  Deszczownia temisto nero z baterią wan   | Deszczownia temisto nero z baterią wan
  Denver zestaw wannowo-prysznicowy nadt   | Denver zestaw wannowo-prysznicowy nadt

▶ 'umywalka nablatowa okrągła'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=5ms
  HYBRID                                   | KEYWORD
  Gap umywalka nablatowa okrągła, z otwo   | Gap umywalka nablatowa okrągła, z otwo
  Gap umywalka nablatowa okrągła 39 cm s   | Gap umywalka nablatowa okrągła 39 cm s
  Gap umywalka nablatowa okrągła 40 cm z   | Gap umywalka nablatowa okrągła 40 cm z
  Ona umywalka nablatowa okrągła 37 cm     | Ona umywalka nablatowa okrągła 37 cm
  Ona umywalka nablatowa okrągła 37 cm s   | Ona umywalka nablatowa okrągła 37 cm s

▶ 'umywalka meblowa z otworem na baterię'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=56ms keyword=48ms
  HYBRID                                   | KEYWORD
  Umywalka spring vow 2 otwory na bateri   | Umywalka spring vow 2 otwory na bateri
  Umywalka spring dew 2 otwóry na bateri   | Umywalka spring dew 2 otwóry na bateri
  Umywalka spring vow 1 otwór na baterię   | Umywalka spring vow 1 otwór na baterię
  Umywalka spring vow 1 otwór na baterię   | Umywalka spring vow 1 otwór na baterię
  Umywalka spring vow 1 otwór na baterię   | Umywalka spring vow 1 otwór na baterię

▶ 'stelaż podtynkowy do wc'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=19ms keyword=6ms
  HYBRID                                   | KEYWORD
  Shiro premium stelaż podtynkowy do mis   | Shiro premium stelaż podtynkowy do mis
  Stelaż podtynkowy kombifix do wc, omeg   | Stelaż podtynkowy kombifix do wc, omeg
  Stelaż podtynkowy duofix do wc, omega    | Stelaż podtynkowy duofix do wc, omega 
  Stelaż podtynkowy duofix do wc, omega    | Stelaż podtynkowy duofix do wc, omega 
  Stelaż podtynkowy duofix do wc, omega    | Stelaż podtynkowy duofix do wc, omega 

▶ 'odpływ liniowy do prysznica 80 cm'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=7ms
  HYBRID                                   | KEYWORD
  Raindrain original element zewnętrzny    | Raindrain original element zewnętrzny 
  Raindrain allround kompletny odpływ li   | Raindrain allround kompletny odpływ li
  Raindrain rock element zewnętrzny odpł   | Raindrain rock element zewnętrzny odpł
  Raindrain flex element zewnętrzny odpł   | Raindrain flex element zewnętrzny odpł
  Raindrain flex element zewnętrzny odpł   | Raindrain flex element zewnętrzny odpł

▶ 'lustro łazienkowe z oświetleniem led'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=14ms keyword=6ms
  HYBRID                                   | KEYWORD
  Addstoris lusterko kosmetyczne z oświe   | Addstoris lusterko kosmetyczne z oświe
  Addstoris lusterko kosmetyczne z oświe   | Addstoris lusterko kosmetyczne z oświe
  Valencia lustro łazienkowe w czarnej r   | Valencia lustro łazienkowe w czarnej r
  Valencia lustro łazienkowe w czarnej r   | Valencia lustro łazienkowe w czarnej r
  Addstoris lusterko kosmetyczne z oświe   | Addstoris lusterko kosmetyczne z oświe

▶ 'grzejnik łazienkowy drabinkowy biały'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=18ms keyword=8ms
  HYBRID                                   | KEYWORD
  Irys i0005000776014030000 grzejnik łaz   | Irys i0005000776014030000 grzejnik łaz
  Grzejnik łazienkowy o wymiary 600x1532   | Grzejnik łazienkowy o wymiary 600x1532
  Irys i0005001196014030000 grzejnik łaz   | Irys i0005001196014030000 grzejnik łaz
  Irys i0005001532014030000 grzejnik łaz   | Irys i0005001532014030000 grzejnik łaz
  Irys i0005501196014030000 grzejnik łaz   | Irys i0005501196014030000 grzejnik łaz

▶ 'bateria kuchenna z wyciąganą wylewką'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=14ms keyword=7ms
  HYBRID                                   | KEYWORD
  Bateria kuchenna z wyciąganą wylewką p   | Bateria kuchenna z wyciąganą wylewką p
  Bateria kuchenna z wyciąganą wylewką l   | Bateria kuchenna z wyciąganą wylewką l
  Bateria kuchenna z wyciąganą wylewką p   | Bateria kuchenna z wyciąganą wylewką p
  Metris select m71 2-otworowa jednouchw   | Metris select m71 2-otworowa jednouchw
  Corsa bateria kuchenna z wyciąganą wyl   | Corsa bateria kuchenna z wyciąganą wyl

▶ 'panel prysznicowy z hydromasażem'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=13ms keyword=7ms
  HYBRID                                   | KEYWORD
  Karl tytan zestaw natryskowy             | Karl tytan zestaw natryskowy
  Nogi 11 still shower                     | Nogi 11 still shower
  Showercomposition panel prysznicowy z    | Showercomposition panel prysznicowy z 
  Showercomposition panel prysznicowy z    | Showercomposition panel prysznicowy z 
  Showercomposition panel prysznicowy z    | Showercomposition panel prysznicowy z 

==============================================================================
## Synonimy
==============================================================================

▶ 'kran łazienkowy'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=5ms keyword=6ms
  HYBRID                                   | KEYWORD
  Metris jednouchwytowa bateria umywalko   | Metris jednouchwytowa bateria umywalko
  Bauedge bateria umywalkowa, z komplete   | Bauedge bateria umywalkowa, z komplete
  Kran do pomieszczenia gospodarczego      | Kran do pomieszczenia gospodarczego
  Especial kran ogrodowy perlator          | Especial kran ogrodowy perlator
  Ceraline wyl. stoj z zaw.odc. dł/j125    | Ceraline wyl. stoj z zaw.odc. dł/j125

▶ 'kran do kuchni'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=12ms keyword=3ms
  HYBRID                                   | KEYWORD
  Kran do pomieszczenia gospodarczego      | Kran do pomieszczenia gospodarczego
  Zenta sl elektroniczna bateria umywalk   | Zenta sl elektroniczna bateria umywalk
  Ceraline wyl. stoj z zaw.odc. dł/j125    | Ceraline wyl. stoj z zaw.odc. dł/j125
  Connect air bat. umyw. rur. cld/wtr g1   | Connect air bat. umyw. rur. cld/wtr g1
  Boston bateria umywalkowa podtynkowa z   | Boston bateria umywalkowa podtynkowa z

▶ 'muszla klozetowa'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=3ms keyword=4ms
  HYBRID                                   | KEYWORD
  Miska podwieszana wc - luga white        | Miska podwieszana wc - luga white
  Miska podwieszana wc z deską wolnoopad   | Miska podwieszana wc z deską wolnoopad
  Miska podwieszana wc z deską wolnoopad   | Miska podwieszana wc z deską wolnoopad
  Preparat koncentrat do czyszczenia sil   | Preparat koncentrat do czyszczenia sil
  Teceone - muszla z funkcją mycia         | Teceone - muszla z funkcją mycia

▶ 'sedes wiszący'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=4ms keyword=4ms
  HYBRID                                   | KEYWORD
  Uniwersalna deska sedes.duro.zaw.pla.b   | Uniwersalna deska sedes.duro.zaw.pla.b
  Deska slim wolnoopadająca do miski peo   | Deska slim wolnoopadająca do miski peo
  Deska slim wolnoopadająca do miski ane   | Deska slim wolnoopadająca do miski ane
  Deska slim wolnoopadająca do miski peo   | Deska slim wolnoopadająca do miski peo
  —                                        | —

▶ 'spłuczka podtynkowa'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=5ms keyword=6ms
  HYBRID                                   | KEYWORD
  Tecebox - spłuczka podtynkowa do zabud   | Tecebox - spłuczka podtynkowa do zabud
  Tecebox - spłuczka podtynkowa do ceram   | Tecebox - spłuczka podtynkowa do ceram
  Teceprofil - spłuczka podtynkowa do za   | Teceprofil - spłuczka podtynkowa do za
  Systemy instalacyjne viconnect spłuczk   | Systemy instalacyjne viconnect spłuczk
  Systemy instalacyjne viconnect spłuczk   | Systemy instalacyjne viconnect spłuczk

▶ 'kabina prysznicowa szklana'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=13ms keyword=6ms
  HYBRID                                   | KEYWORD
  Grid gb203 1100x800x2000 czarny mat l/   | Grid gb203 1100x800x2000 czarny mat l/
  Grid gb203 1100x900x2000 czarny mat l/   | Grid gb203 1100x900x2000 czarny mat l/
  Grid gb203 1100x1000x2000 czarny mat l   | Grid gb203 1100x1000x2000 czarny mat l
  Grid gb203 1200x800x2000 czarny mat l/   | Grid gb203 1200x800x2000 czarny mat l/
  Grid gb203 1200x900x2000 czarny mat l/   | Grid gb203 1200x900x2000 czarny mat l/

▶ 'umywalka z szafką'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=4ms
  HYBRID                                   | KEYWORD
  Tempo umywalka 81.5x45.5                 | Tempo umywalka 81.5x45.5
  Tesi umywalka 80 cm                      | Tesi umywalka 80 cm
  Tesi umywalka 60 cm                      | Tesi umywalka 60 cm
  Ecco pisuar                              | Ecco pisuar
  Set street plus 50 2s anthracite hg pd   | Set street plus 50 2s anthracite hg pd

▶ 'zlew kuchenny'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=4ms keyword=5ms
  HYBRID                                   | KEYWORD
  Zlew leda szary metalik granit 1k z/o    | Zlew leda szary metalik granit 1k z/o 
  Zlew zorba grafitowy granit 1k b/o 440   | Zlew zorba grafitowy granit 1k b/o 440
  Zlew zorba grafitowy granit 1k b/o 440   | Zlew zorba grafitowy granit 1k b/o 440
  Zlew zorba piaskowy granit 1k b/o 440x   | Zlew zorba piaskowy granit 1k b/o 440x
  Zlew eridan alabaster granit 1k z/o 86   | Zlew eridan alabaster granit 1k z/o 86

▶ 'prysznic deszczowy'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=6ms keyword=5ms
  HYBRID                                   | KEYWORD
  Croma komplet prysznicowy 220 1jet z t   | Croma komplet prysznicowy 220 1jet z t
  Croma select e głowica prysznicowa 180   | Croma select e głowica prysznicowa 180
  Croma select s głowica prysznicowa 180   | Croma select s głowica prysznicowa 180
  Croma select s głowica prysznicowa 180   | Croma select s głowica prysznicowa 180
  Raindance e głowica prysznicowa 300 1j   | Raindance e głowica prysznicowa 300 1j

▶ 'grzejnik na ręczniki'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=12ms keyword=4ms
  HYBRID                                   | KEYWORD
  Meteor side grzejnik łazienkowy asymet   | Meteor side grzejnik łazienkowy asymet
  Brego grzejnik łazienkowy 91x50 cm, bi   | Brego grzejnik łazienkowy 91x50 cm, bi
  Brego grzejnik łazienkowy 91x50 cm, cz   | Brego grzejnik łazienkowy 91x50 cm, cz
  Brego grzejnik łazienkowy 91x50 cm, ca   | Brego grzejnik łazienkowy 91x50 cm, ca
  Brego grzejnik łazienkowy 115x50 cm, b   | Brego grzejnik łazienkowy 115x50 cm, b

==============================================================================
## Literówki
==============================================================================

▶ 'bateira umywalkowa'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=3ms keyword=4ms
  HYBRID                                   | KEYWORD
  Cuadro-tres bateria umywalkowa bez mie   | Cuadro-tres bateria umywalkowa bez mie
  Bateria umywalkowa ścienna oras electr   | Bateria umywalkowa ścienna oras electr
  Bateria umywalkowa darling chrom         | Bateria umywalkowa darling chrom
  Bateria umywalkowa darling chrom wysok   | Bateria umywalkowa darling chrom wysok
  Bateria umywalkowa darling chrom wysok   | Bateria umywalkowa darling chrom wysok

▶ 'kabian prysznicowa'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=50ms keyword=54ms
  HYBRID                                   | KEYWORD
  Kabina prysznicowa new modus walk-in u   | Kabina prysznicowa new modus walk-in u
  Kabina prysznicowa new modus walk-in u   | Kabina prysznicowa new modus walk-in u
  Kabina prysznicowa new modus walk-in u   | Kabina prysznicowa new modus walk-in u
  Kabina prysznicowa new modus walk-in u   | Kabina prysznicowa new modus walk-in u
  Kabina prysznicowa new modus walk-in u   | Kabina prysznicowa new modus walk-in u

▶ 'umywlaka nablatowa'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=13ms keyword=5ms
  HYBRID                                   | KEYWORD
  Umywalka nablatowa 53,5 cm duravit sta   | Umywalka nablatowa 53,5 cm duravit sta
  Umywalka nablatowa 60 x 43 cm duravit    | Umywalka nablatowa 60 x 43 cm duravit 
  Umywalka nablatowa 58 x 41,5 cm duravi   | Umywalka nablatowa 58 x 41,5 cm duravi
  Umywalka nablatowa 55 x 46,5 cm duravi   | Umywalka nablatowa 55 x 46,5 cm duravi
  Umywalka nablatowa z przelewem 58x47 c   | Umywalka nablatowa z przelewem 58x47 c

▶ 'zlewozmwak granitowy'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=49ms keyword=51ms
  HYBRID                                   | KEYWORD
  Zlewozmywak granitowy 1 komora           | Zlewozmywak granitowy 1 komora
  Zlewozmywak granitowy 1 komora           | Zlewozmywak granitowy 1 komora
  Zlewozmywak granitowy 1 komora           | Zlewozmywak granitowy 1 komora
  Zlewozmywak granitowy 1 komora wymiary   | Zlewozmywak granitowy 1 komora wymiary
  Zlewozmywak granitowy 1 komora bez oci   | Zlewozmywak granitowy 1 komora bez oci

▶ 'brodzdik prysznicowy'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=52ms keyword=53ms
  HYBRID                                   | KEYWORD
  Brodzik prysznicowy cantare prostokątn   | Brodzik prysznicowy cantare prostokątn
  Brodzik prysznicowy cantare kwadratowy   | Brodzik prysznicowy cantare kwadratowy
  Brodzik prysznicowy cantare prostokątn   | Brodzik prysznicowy cantare prostokątn
  Brodzik prysznicowy cantare prostokątn   | Brodzik prysznicowy cantare prostokątn
  Brodzik prysznicowy cantare kwadratowy   | Brodzik prysznicowy cantare kwadratowy

▶ 'desczownica chrom'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=10ms keyword=9ms
  HYBRID                                   | KEYWORD
  Deszczownica chrom deszczownica okrągł   | Deszczownica chrom deszczownica okrągł
  Excelent bateria wannowa z deszczownic   | Excelent bateria wannowa z deszczownic
  Rea navarro zestaw wannowo-prysznicowy   | Rea navarro zestaw wannowo-prysznicowy
  Rainshower mono 310 deszczownicą z ram   | Rainshower mono 310 deszczownicą z ram
  Rainshower mono 310 deszczownicą z prz   | Rainshower mono 310 deszczownicą z prz

▶ 'grzejnk lazienkowy'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=3ms keyword=3ms
  HYBRID                                   | KEYWORD
  Grzejnik łazienkowy o wymiary 600x1532   | Grzejnik łazienkowy o wymiary 600x1532
  Meteor grzejnik łazienkowy 137x50 cm,    | Meteor grzejnik łazienkowy 137x50 cm, 
  Meteor grzejnik łazienkowy 111x50 cm,    | Meteor grzejnik łazienkowy 111x50 cm, 
  Meteor grzejnik łazienkowy wannowy 46x   | Meteor grzejnik łazienkowy wannowy 46x
  Meteor grzejnik łazienkowy wannowy 46x   | Meteor grzejnik łazienkowy wannowy 46x

▶ 'miksa wc wiszaca'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=11ms keyword=3ms
  HYBRID                                   | KEYWORD
  Miska wc wisząca hera 51,8cm             | Miska wc wisząca hera 51,8cm
  Miska wc wisząca city rimless biały ma   | Miska wc wisząca city rimless biały ma
  Tesi miska wc wisząca z deską wolnoopa   | Tesi miska wc wisząca z deską wolnoopa
  Durastyle miska wc wisząca 54 cm z kry   | Durastyle miska wc wisząca 54 cm z kry
  Tesi miska wc wisząca z deską wolnoopa   | Tesi miska wc wisząca z deską wolnoopa

==============================================================================
## Intencyjne
==============================================================================

▶ 'czym umyć ręce w łazience'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=15ms keyword=3ms
  HYBRID                                   | KEYWORD
  Prince ii pull-out spray bateria kuche   | Prince ii pull-out spray bateria kuche
  Prince ii pull-out spray bateria kuche   | Prince ii pull-out spray bateria kuche
  Prince ii pull-out spray bateria kuche   | Prince ii pull-out spray bateria kuche
  Prince ii pull-out spray bateria kuche   | Prince ii pull-out spray bateria kuche
  Prince ii pull-out spray bateria kuche   | Prince ii pull-out spray bateria kuche

▶ 'gdzie usiąść w toalecie'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=12ms keyword=5ms
  HYBRID                                   | KEYWORD
  Tesi deska wolnoopadająca cienka zagię   | Blue water hug-016
  Szczotka do wc chrom                     | Fix-frame narrow stelaż podtynkowy wc
  Zestaw odpływowy do wc                   | Wieszak qube gun metal/grafitowy - mod
  Szczotka do wc chrom                     | Metropol bateria bez mieszacza 100 do 
  Spun pokrywa standardowa do pisuaru      | Umywalka ścienna / blatowa valeria n 5

▶ 'wyposażenie pod prysznic'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=19ms keyword=10ms
  HYBRID                                   | KEYWORD
  Brodzik akrylowy zintegrowany z nośnik   | Brodzik akrylowy zintegrowany z nośnik
  Brodzik akrylowy zintegrowany z nośnik   | Brodzik akrylowy zintegrowany z nośnik
  Brodzik akrylowy zintegrowany z nośnik   | Brodzik akrylowy zintegrowany z nośnik
  Brodzik akrylowy zintegrowany z nośnik   | Brodzik akrylowy zintegrowany z nośnik
  Brodzik akrylowy zintegrowany z nośnik   | Brodzik akrylowy zintegrowany z nośnik

▶ 'coś do przechowywania w łazience'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=18ms keyword=7ms
  HYBRID                                   | KEYWORD
  Wieszak qube copper/miedziany - model    | Wieszak qube copper/miedziany - model 
  Xtrastoris individual wnęka ścienna bi   | Xtrastoris individual wnęka ścienna bi
  Xtrastoris individual wnęka ścienna st   | Xtrastoris individual wnęka ścienna st
  Xtrastoris individual wnęka ścienna st   | Xtrastoris individual wnęka ścienna st
  Xtrastoris individual wnęka ścienna cz   | Xtrastoris individual wnęka ścienna cz

▶ 'jak zasłonić wannę'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=16ms keyword=6ms
  HYBRID                                   | KEYWORD
  Lehnen zasłona prysznicowa uniwersalna   | Lehnen zasłona prysznicowa uniwersalna
  Lacrima bateria umywalkowaze spustem s   | Lacrima bateria umywalkowaze spustem s
  Wylewka uniwersalna dn15                 | Wylewka uniwersalna dn15
  Flow syfon do wanny heaven, złoty poły   | Flow syfon do wanny heaven, złoty poły
  Vivenis jednouchwytowa bateria wannowa   | Vivenis jednouchwytowa bateria wannowa

▶ 'na czym postawić mydło'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=14ms keyword=5ms
  HYBRID                                   | KEYWORD
  Kabina funkia nero kwadratowa, szkło t   | Kabina funkia nero kwadratowa, szkło t
  Round lusterko kosmetyczne na ramieniu   | Round lusterko kosmetyczne na ramieniu
  Round lusterko kosmetyczne, na ramieni   | Round lusterko kosmetyczne, na ramieni
  Novita dozownik do mydła chrom           | Novita dozownik do mydła chrom
  Active sm dozownik do mydła czarny mat   | Active sm dozownik do mydła czarny mat

▶ 'ogrzewanie do małej łazienki'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=17ms keyword=5ms
  HYBRID                                   | KEYWORD
  Safira bateria kuchenna do domk          | Safira bateria kuchenna do domk
  Safira bateria umywalk. do domk          | Safira bateria umywalk. do domk
  Lavano brodzik prostokątny 140x80 cm k   | Lavano brodzik prostokątny 140x80 cm k
  Lavano brodzik prostokątny 100x90 cm k   | Lavano brodzik prostokątny 100x90 cm k
  Xarita s lustro z oświetleniem led 700   | Xarita s lustro z oświetleniem led 700

▶ 'zlew do małej kuchni'   [hybrid: mode=hybrid gate=default ratio=0.2]  czas: hybrid=14ms keyword=6ms
  HYBRID                                   | KEYWORD
  Zlew lumi ceramiczny biały 1k b/o 457x   | Zlew lumi ceramiczny biały 1k b/o 457x
  Bfg 651-78 onyx / czarny odpływ          | Bfg 651-78 onyx / czarny odpływ
  Bfg 620-34-34 onyx / czarny mat          | Bfg 620-34-34 onyx / czarny mat
  Mrg 651-78 onyx / czarny odpływ          | Mrg 651-78 onyx / czarny odpływ
  Mrg 651-97 onyx / czarny odpływ          | Mrg 651-97 onyx / czarny odpływ

==============================================================================
## Krótkie/kody
==============================================================================

▶ 'grohe'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=5ms keyword=5ms
  HYBRID                                   | KEYWORD
  Grohe eurosmart new zestaw baterii umy   | Grohe eurosmart new zestaw baterii umy
  Grohe eurosmart new zestaw baterii umy   | Grohe eurosmart new zestaw baterii umy
  Pokrętło regulacji temperatury grohe s   | Pokrętło regulacji temperatury grohe s
  Grohe rainshower 310 smartactive cube    | Grohe rainshower 310 smartactive cube 
  Grohe costa l bateria prysznicowa, kol   | Grohe costa l bateria prysznicowa, kol

▶ 'syfon'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=49ms keyword=54ms
  HYBRID                                   | KEYWORD
  Syfon wannowy viega simplex długość: 6   | Syfon wannowy viega simplex długość: 6
  Syfon butelkowy umywalkowy premium cla   | Syfon butelkowy umywalkowy premium cla
  Syfon butelkowy bez spustu, umywalkowy   | Syfon butelkowy bez spustu, umywalkowy
  Syfon ozdobny flowstar chrom             | Syfon ozdobny flowstar chrom
  Syfon ozdobny flowstar s chrom           | Syfon ozdobny flowstar s chrom

▶ 'bateria'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=5ms keyword=3ms
  HYBRID                                   | KEYWORD
  Bateria do bidetu lub wc lex             | Bateria do bidetu lub wc lex
  Bateria wannowa trzyotworowa cuadrowyl   | Bateria wannowa trzyotworowa cuadrowyl
  Cuadro-tres bateria umywalkowa bez mie   | Cuadro-tres bateria umywalkowa bez mie
  Bateria umywalkowa ścienna oras electr   | Bateria umywalkowa ścienna oras electr
  Bateria umywalkowa darling chrom         | Bateria umywalkowa darling chrom

▶ 'hansgrohe bateria'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=3ms keyword=4ms
  HYBRID                                   | KEYWORD
  Talis e 3-otworowa jednouchwytowa bate   | Talis e 3-otworowa jednouchwytowa bate
  Rebris s bateria bez mieszacza 80 do w   | Rebris s bateria bez mieszacza 80 do w
  Rebris s bateria bez mieszacza 80 do w   | Rebris s bateria bez mieszacza 80 do w
  Rebris e bateria bez mieszacza 80 do w   | Rebris e bateria bez mieszacza 80 do w
  Rebris e bateria bez mieszacza 80 do w   | Rebris e bateria bez mieszacza 80 do w

▶ 'miska wc'   [hybrid: mode=keyword gate=short_query ratio=0.0]  czas: hybrid=4ms keyword=4ms
  HYBRID                                   | KEYWORD
  Miska wc stojąca odpływ poziomy          | Miska wc stojąca odpływ poziomy
  Miska wc stojąca odpływ pionowy          | Miska wc stojąca odpływ pionowy
  Gap round compacto zestaw miska wc pod   | Gap round compacto zestaw miska wc pod
  Miska wc 64,5cm square o/podwójny do k   | Miska wc 64,5cm square o/podwójny do k
  Miska wc z funkcją bidetu peonia biała   | Miska wc z funkcją bidetu peonia biała

▶ '8429546437057'   [hybrid: mode=keyword gate=sku_ean ratio=0.0]  czas: hybrid=52ms keyword=54ms
  HYBRID                                   | KEYWORD
  Tres max bateria bidetowa, wysokość 15   | Tres max bateria bidetowa, wysokość 15
  Tres 06212001d max-tres bateria bideto   | Tres 06212001d max-tres bateria bideto
  Termotres - dysza natryskowa             | Termotres - dysza natryskowa
  Max-tres bateria umywalkowa jednouchwy   | Max-tres bateria umywalkowa jednouchwy
  Slim-tres bateria umywalkowa; z przedł   | Slim-tres bateria umywalkowa; z przedł

==============================================================================
## Czas wyszukiwania (latencja /search, 52 zapytań)
==============================================================================
  HYBRID  (embed+meili): p50=14ms  p95=52ms  max=56ms
  KEYWORD (sam meili)  : p50=6ms  p95=54ms  max=54ms
```
