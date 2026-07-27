"""Schematy żądań i odpowiedzi (Pydantic v2)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Pojedyncze zapytanie — gorąca ścieżka, wołane przez gateway."""

    text: str = Field(..., min_length=1, description="Tekst zapytania do osadzenia.")


class QueryResponse(BaseModel):
    vector: list[float] = Field(..., description="Wektor 384-wymiarowy, L2-znormalizowany.")
    dim: int


class BatchRequest(BaseModel):
    """Lista tekstów — zimna ścieżka, wołane przez rolę `worker` przy indeksowaniu."""

    texts: list[str] = Field(..., min_length=1, description="Lista tekstów do osadzenia.")


class BatchResponse(BaseModel):
    vectors: list[list[float]]
    dim: int
    count: int


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    dim: int
