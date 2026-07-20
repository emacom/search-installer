"""Konfiguracja gatewaya — sterowana zmiennymi środowiskowymi.

Gateway to JEDYNY publiczny punkt wejścia. Z Meilisearch i serwisem
`vectorizer` rozmawia po wewnętrznej sieci `ssnet` (nazwy serwisów, nie localhost).
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # Adresy wewnętrzne (sieć ssnet) — porty KONTENERÓW, nie hosta.
    embed_url: str = os.getenv("EMBED_URL", "http://vectorizer:8000")
    meili_url: str = os.getenv("MEILI_URL", "http://meilisearch:7700")
    meili_master_key: str = os.getenv("MEILI_MASTER_KEY", "")
    meili_index: str = os.getenv("MEILI_INDEX", "products")
    # Wymiar wektora — do ustawień embeddera przy provisioningu indeksów merchantów.
    embed_dim: int = int(os.getenv("EMBED_DIM", "384"))

    # Alfa = semanticRatio: 0.0 = czysto keyword, 1.0 = czysto wektory.
    # 0.2 = keyword-first (po walidacji na katalogu Ceneo: >0.2 szkodzi precyzji).
    default_semantic_ratio: float = float(os.getenv("DEFAULT_SEMANTIC_RATIO", "0.2"))
    # Bramka: zapytania krótsze niż tyle słów → keyword only.
    min_words_for_semantic: int = int(os.getenv("MIN_WORDS_FOR_SEMANTIC", "3"))

    default_limit: int = int(os.getenv("SEARCH_DEFAULT_LIMIT", "20"))
    max_limit: int = int(os.getenv("SEARCH_MAX_LIMIT", "100"))

    # Timeouty (sekundy) na wywołania zależności.
    embed_timeout: float = float(os.getenv("EMBED_TIMEOUT", "5"))
    meili_timeout: float = float(os.getenv("MEILI_TIMEOUT", "5"))

    # Klucz admina (control-plane) — chroni /admin/*. Pusty = admin wyłączony (503).
    admin_api_key: str = os.getenv("ADMIN_API_KEY", "")

    # --- PostgreSQL (Faza 2: merchanci + klucze API) ---
    postgres_user: str = os.getenv("POSTGRES_USER", "")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "")
    postgres_db: str = os.getenv("POSTGRES_DB", "semantic_search")
    postgres_host: str = os.getenv("POSTGRES_HOST", "postgres")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    # Pełny URL można nadpisać (np. w testach); inaczej składamy z części powyżej.
    database_url_override: str = os.getenv("DATABASE_URL", "")

    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
