"""Zestaw zapytań testowych PL do walidacji jakości (Faza 1).

Domena: armatura łazienkowa i kuchenna (feed Ceneo). Zapytania dobrane tak,
by uderzać w słabe punkty czystego keyword: odmiana fleksyjna, synonimy,
literówki i frazy opisowe (intencja, nie dosłowne słowa z tytułu).
"""

# Frazy opisowe — intencja zakupowa z wykorzystaniem słownictwa branżowego.
DESCRIPTIVE = [
    "bateria do umywalki z wyciąganą wylewką",
    "bateria umywalkowa czarna podtynkowa",
    "kabina prysznicowa narożna 90x90",
    "kabina prysznicowa walk in szkło przezroczyste",
    "deska sedesowa wolnoopadająca",
    "miska wc wisząca bezrantowa",
    "zlewozmywak granitowy jednokomorowy z ociekaczem",
    "zlewozmywak stalowy dwukomorowy do zabudowy",
    "szafka pod umywalkę wisząca z szufladami",
    "brodzik prysznicowy niski kwadratowy",
    "brodzik prostokątny 120x80 akrylowy",
    "bateria wannowa z deszczownicą",
    "umywalka nablatowa okrągła",
    "umywalka meblowa z otworem na baterię",
    "stelaż podtynkowy do wc",
    "odpływ liniowy do prysznica 80 cm",
    "lustro łazienkowe z oświetleniem led",
    "grzejnik łazienkowy drabinkowy biały",
    "bateria kuchenna z wyciąganą wylewką",
    "panel prysznicowy z hydromasażem",
]

# Synonimy / język potoczny vs słownictwo katalogowe.
SYNONYMS = [
    "kran łazienkowy",            # bateria
    "kran do kuchni",             # bateria kuchenna
    "muszla klozetowa",           # miska wc
    "sedes wiszący",              # miska wc wisząca
    "spłuczka podtynkowa",        # stelaż / spłuczka
    "kabina prysznicowa szklana",
    "umywalka z szafką",          # zestaw podumywalkowy
    "zlew kuchenny",              # zlewozmywak
    "prysznic deszczowy",         # deszczownica
    "grzejnik na ręczniki",       # grzejnik drabinkowy
]

# Literówki (typo-tolerance + semantyka).
TYPOS = [
    "bateira umywalkowa",
    "kabian prysznicowa",
    "umywlaka nablatowa",
    "zlewozmwak granitowy",
    "brodzdik prysznicowy",
    "desczownica chrom",
    "grzejnk lazienkowy",
    "miksa wc wiszaca",
]

# Zapytania intencyjne — język naturalny, słabe pokrycie słów z tytułów.
# To realny sprawdzian wartości semantyki nad keyword.
INTENT = [
    "czym umyć ręce w łazience",
    "gdzie usiąść w toalecie",
    "wyposażenie pod prysznic",
    "coś do przechowywania w łazience",
    "jak zasłonić wannę",
    "na czym postawić mydło",
    "ogrzewanie do małej łazienki",
    "zlew do małej kuchni",
]

# Krótkie / marki / kody — powinny iść keyword-only (bramki).
SHORT_AND_CODES = [
    "grohe",
    "syfon",
    "bateria",
    "hansgrohe bateria",
    "miska wc",
    "8429546437057",   # EAN -> gate sku_ean
]

ALL = {
    "Opisowe": DESCRIPTIVE,
    "Synonimy": SYNONYMS,
    "Literówki": TYPOS,
    "Intencyjne": INTENT,
    "Krótkie/kody": SHORT_AND_CODES,
}
