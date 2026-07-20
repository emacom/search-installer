"""Konfiguracja Embed Service — wszystko sterowane zmiennymi środowiskowymi."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # Katalog z wyeksportowanym modelem ONNX + plikami tokenizera.
    # W obrazie Dockera model jest wbudowany pod /app/model (patrz Dockerfile).
    model_dir: str = os.getenv("EMBED_MODEL_DIR", "/app/model")
    # Nazwa modelu źródłowego — używana tylko przy eksporcie (build-time).
    model_name: str = os.getenv(
        "EMBED_MODEL_NAME", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    # Wymiarowość wektora — kontrola spójności z indeksem Meilisearch.
    expected_dim: int = int(os.getenv("EMBED_DIM", "384"))
    # Maksymalna długość sekwencji (tokeny) — ucinamy dłuższe teksty.
    max_seq_length: int = int(os.getenv("EMBED_MAX_SEQ_LENGTH", "256"))
    # Liczba wątków intra-op dla ONNX Runtime (0 = domyślne z ORT).
    onnx_intra_threads: int = int(os.getenv("EMBED_ONNX_INTRA_THREADS", "0"))
    # Górny limit rozmiaru batcha w /embed/batch (ochrona pamięci/latencji).
    max_batch_size: int = int(os.getenv("EMBED_MAX_BATCH_SIZE", "256"))


settings = Settings()
