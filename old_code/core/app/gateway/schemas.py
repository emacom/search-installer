"""Schematy żądań i odpowiedzi gatewaya (Pydantic v2).

Odpowiedź jest CELOWO odcięta od Meilisearcha — klient nie widzi, jaki
silnik stoi pod spodem (warstwa abstrakcji = silnik wymienny).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..config import settings

# Pola, po których klient może filtrować — MUSZĄ być `filterableAttributes`
# w Meili (mirror `provisioning.base_index_settings`). W Fazie 3, gdy pola własne
# staną się filterable per merchant, ten zbiór będzie wyliczany z profilu mapowania.
ALLOWED_FILTER_FIELDS = frozenset({"brand", "category", "price", "availability"})

# Twardy limit długości frazy — chroni rolę `embed` (każdy znak = koszt embeddingu)
# i odcina śmieciowy/abuzywny input. To NIE rate limiting, tylko kształt żądania.
MAX_QUERY_LENGTH = 512


class SearchRequest(BaseModel):
    # Nieznane pola → 422 (literówka w nazwie nie jest po cichu ignorowana).
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., max_length=MAX_QUERY_LENGTH, description="Fraza wyszukiwania.")
    limit: int | None = Field(
        None, ge=1, le=settings.search_max_limit, description="Liczba wyników."
    )
    # Równość po polach filterable, np. {"brand": "Alpina", "availability": "in_stock"}.
    filters: dict[str, Any] | None = Field(None, description="Filtry równościowe.")
    # Nadpisanie alfy per zapytanie (np. do strojenia). None = wartość domyślna.
    semantic_ratio: float | None = Field(None, ge=0.0, le=1.0)
    # Pozwala wyłączyć bramki (keyword-only dla krótkich/SKU) — do ewaluacji.
    apply_gates: bool = True

    @field_validator("query")
    @classmethod
    def _strip_nonempty(cls, v: str) -> str:
        """Przycina białe znaki i odrzuca puste zapytanie (zamiast ręcznego if w gateway)."""
        v = v.strip()
        if not v:
            raise ValueError("Puste zapytanie.")
        return v

    @field_validator("filters")
    @classmethod
    def _only_allowed_fields(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        """Whitelist pól filtra — blokuje filtrowanie po nieznanym/niefilterowalnym polu."""
        if v:
            bad = set(v) - ALLOWED_FILTER_FIELDS
            if bad:
                raise ValueError(
                    f"Niedozwolone pola filtra: {sorted(bad)}. "
                    f"Dozwolone: {sorted(ALLOWED_FILTER_FIELDS)}."
                )
        return v


class ProductHit(BaseModel):
    id: Any
    title: str | None = None
    description: str | None = None
    sku: str | None = None
    ean: str | None = None
    brand: str | None = None
    category: str | None = None
    price: float | None = None
    availability: str | None = None
    url: str | None = None
    image_url: str | None = None
    score: float | None = None


class SearchResponse(BaseModel):
    query: str
    mode: Literal["hybrid", "keyword"]
    semantic_ratio: float
    # Dlaczego taki tryb (np. "short_query", "sku_ean", "default").
    gate: str
    total: int
    hits: list[ProductHit]


class HealthResponse(BaseModel):
    status: str
    embed: str
    meilisearch: str


# --- Admin / control-plane (Faza 2) ---

class CreateMerchantRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Nazwa merchanta.")
    plan: str = Field("trial", max_length=50)
    # Wskaż istniejący indeks (np. seed `products`) zamiast tworzyć nowy — testy
    # na realnych danych bez reindeksu. None = provisioning świeżego indeksu.
    adopt_index_uid: str | None = Field(
        None, max_length=120, description="Przejęcie istniejącego indeksu."
    )


class MerchantInfo(BaseModel):
    id: int
    name: str
    status: str
    plan: str
    index_uid: str | None = None
    created_at: datetime


class IssuedKey(BaseModel):
    # plaintext zwracany RAZ przy wygenerowaniu — nie da się go odzyskać później.
    plaintext: str
    prefix: str
    scope: str


class CreateMerchantResponse(BaseModel):
    merchant: MerchantInfo
    api_key: IssuedKey
