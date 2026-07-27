"""Konfiguracja rdzenia (`search-core`) — sterowana zmiennymi środowiskowymi.

JEDEN obraz, wiele ról (`gateway` | `embed` | `worker`), więc i jedna
konfiguracja. Każda rola czyta z niej tylko swoją część; nadmiarowe zmienne są
nieszkodliwe (rola `embed` nie tknie Postgresa, `worker` nie tknie limitów
wyszukiwania). Nazwy pól trzymają się nazw zmiennych środowiskowych, żeby we
wspólnej przestrzeni nazw nie było wątpliwości, o czyj limit chodzi.

Adresy zależności to nazwy serwisów w sieci `ssnet` (nie localhost) i porty
KONTENERÓW, nie hosta.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # --- Zależności zewnętrzne (wspólne dla gateway i worker) ---
    embed_url: str = os.getenv("EMBED_URL", "http://embed:8000")
    meili_url: str = os.getenv("MEILI_URL", "http://meilisearch:7700")
    meili_master_key: str = os.getenv("MEILI_MASTER_KEY", "")
    # Timeouty (sekundy) na wywołania zależności.
    embed_timeout: float = float(os.getenv("EMBED_TIMEOUT", "5"))
    meili_timeout: float = float(os.getenv("MEILI_TIMEOUT", "5"))

    # --- Model embeddingu (rola `embed`; `embed_dim` czyta też gateway) ---
    # Wymiar wektora — spójność embeddera w indeksach merchantów i w modelu.
    embed_dim: int = int(os.getenv("EMBED_DIM", "384"))
    # Katalog z wyeksportowanym modelem ONNX + tokenizerem (wbudowany w obraz).
    embed_model_dir: str = os.getenv("EMBED_MODEL_DIR", "/app/model")
    # Model źródłowy — używany tylko przy eksporcie (build-time).
    embed_model_name: str = os.getenv(
        "EMBED_MODEL_NAME", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    # Maksymalna długość sekwencji (tokeny) — dłuższe teksty ucinamy.
    embed_max_seq_length: int = int(os.getenv("EMBED_MAX_SEQ_LENGTH", "256"))
    # Wątki intra-op ONNX Runtime (0 = domyślne z ORT).
    embed_onnx_intra_threads: int = int(os.getenv("EMBED_ONNX_INTRA_THREADS", "0"))
    # Górny limit rozmiaru batcha w /embed/batch (ochrona pamięci/latencji).
    embed_max_batch_size: int = int(os.getenv("EMBED_MAX_BATCH_SIZE", "256"))

    # --- Wyszukiwanie (rola `gateway`) ---
    # Alfa = semanticRatio: 0.0 = czysto keyword, 1.0 = czysto wektory.
    # 0.2 = keyword-first (po walidacji na katalogu Ceneo: >0.2 szkodzi precyzji).
    default_semantic_ratio: float = float(os.getenv("DEFAULT_SEMANTIC_RATIO", "0.2"))
    # Bramka: zapytania krótsze niż tyle słów → keyword only.
    min_words_for_semantic: int = int(os.getenv("MIN_WORDS_FOR_SEMANTIC", "3"))
    search_default_limit: int = int(os.getenv("SEARCH_DEFAULT_LIMIT", "20"))
    search_max_limit: int = int(os.getenv("SEARCH_MAX_LIMIT", "100"))

    # Klucz admina (control-plane) — chroni /admin/*. Pusty = admin wyłączony (503).
    admin_api_key: str = os.getenv("ADMIN_API_KEY", "")

    # --- Kolejka (rola `worker`, Faza 3) ---
    # Adres Redisa i nazwy kolejek. Dziś czyta je `entrypoint.sh` (`rq worker`);
    # kod producenta/konsumenta jobów dojdzie w Fazie 3.
    redis_url: str = os.getenv("REDIS_URL", "redis://redis:6379/0")
    worker_queues: str = os.getenv("WORKER_QUEUES", "ingest")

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
