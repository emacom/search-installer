"""Bramki decyzyjne: czy iść hybrid, czy keyword-only.

Zasada przekrojowa z planu: SKU/EAN oraz krótkie zapytania (<3 słowa)
idą ścieżką keyword-only — semantyka tam nie pomaga, a potrafi zaszkodzić
(exact match po kodzie produktu jest tym, czego użytkownik oczekuje).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# EAN: 8, 12, 13 lub 14 cyfr (typowe długości kodów kreskowych).
_EAN_RE = re.compile(r"^\d{8,14}$")
# Token z separatorem kodowym (myślnik/podkreślnik/ukośnik/kropka).
_SEP_CODE_RE = re.compile(r"^[A-Za-z0-9]+(?:[-_/.][A-Za-z0-9]+)+$")

# Wzorce, które WYGLĄDAJĄ jak kod, ale są wymiarem/miarą/ułamkiem — NIE kody.
# (w domenie łazienkowej bardzo częste: "90x90", "156mm", "1/2")
_DIMENSION_RE = re.compile(r"^\d+(?:[.,]\d+)?[xX]\d+(?:[.,]\d+)?(?:[xX]\d+(?:[.,]\d+)?)?$")
_MEASURE_RE = re.compile(r"^\d+(?:[.,]\d+)?(mm|cm|m|cal|l|ml|g|kg)$", re.IGNORECASE)
_FRACTION_RE = re.compile(r"^\d+/\d+$")


def _has_digit(s: str) -> bool:
    return any(c.isdigit() for c in s)


def looks_like_code(token: str) -> bool:
    """Czy pojedynczy token wygląda na SKU/EAN (a nie na zwykłe słowo/wymiar)."""
    # Wymiary, miary i ułamki to nie kody produktów — odsiewamy najpierw.
    if _DIMENSION_RE.match(token) or _MEASURE_RE.match(token) or _FRACTION_RE.match(token):
        return False
    if _EAN_RE.match(token):
        return True
    # Kod z separatorem i przynajmniej jedną cyfrą, np. "GR-1024", "hug-016".
    if _SEP_CODE_RE.match(token) and _has_digit(token):
        return True
    # Dłuższa mieszanka liter i cyfr, np. "es13d1205007" (>=5 znaków).
    if len(token) >= 5 and _has_digit(token) and any(c.isalpha() for c in token):
        return True
    return False


@dataclass(frozen=True)
class GateDecision:
    semantic_ratio: float
    mode: str  # "hybrid" | "keyword"
    gate: str  # powód: "sku_ean" | "short_query" | "default"


def decide(query: str, default_ratio: float, min_words: int) -> GateDecision:
    """Zwraca efektywną alfę i powód na podstawie kształtu zapytania."""
    tokens = query.split()

    # Bramka 1: jakikolwiek token wygląda na kod SKU/EAN → keyword only.
    if any(looks_like_code(t) for t in tokens):
        return GateDecision(0.0, "keyword", "sku_ean")

    # Bramka 2: krótkie zapytanie (<min_words) → keyword only.
    if len(tokens) < min_words:
        return GateDecision(0.0, "keyword", "short_query")

    # Domyślnie: hybrid z alfą z konfiguracji/żądania.
    ratio = max(0.0, min(1.0, default_ratio))
    mode = "keyword" if ratio == 0.0 else "hybrid"
    return GateDecision(ratio, mode, "default")
