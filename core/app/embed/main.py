"""Rola `embed` — FastAPI.

Jedno zadanie: zamiana tekstu na wektor 384-wym. (model MiniLM, ONNX Runtime).
Rola jest BEZSTANOWA — skaluje się poziomo (repliki) przy wzroście ruchu.
To JEDYNE miejsce w instalacji, gdzie model siedzi w RAM; gateway i worker
wołają ją po sieci.

Ścieżki:
  POST /embed/query  — pojedyncze zapytanie (gorąca ścieżka, gateway)
  POST /embed/batch  — lista tekstów (zimna ścieżka, worker)
  GET  /health       — czy model załadowany (sonda gotowości)
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from ..config import settings
from .model import embedder
from .schemas import (
    BatchRequest,
    BatchResponse,
    HealthResponse,
    QueryRequest,
    QueryResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("embed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Model wczytywany RAZ przy starcie (kilka sekund, ~0,5 GB RAM).
    # Dzięki temu pojedyncze zapytanie nie płaci kosztu ładowania.
    t0 = time.perf_counter()
    logger.info("Ładowanie modelu z %s ...", settings.embed_model_dir)
    embedder.load()
    took = (time.perf_counter() - t0) * 1000
    logger.info(
        "Model gotowy (dim=%d) w %.0f ms — warm-up wykonany.",
        embedder.dim,
        took,
    )
    yield


app = FastAPI(
    title="Embed Service",
    description="Liczy wektory semantyczne (MiniLM, ONNX) dla wyszukiwania hybrid.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Sonda gotowości: OK tylko gdy model jest faktycznie załadowany."""
    if not embedder.ready:
        raise HTTPException(status_code=503, detail="Model nie jest jeszcze gotowy.")
    return HealthResponse(status="ok", model_loaded=True, dim=embedder.dim)


@app.post("/embed/query", response_model=QueryResponse)
def embed_query(req: QueryRequest) -> QueryResponse:
    """Gorąca ścieżka — jeden tekst, jeden wektor. Cel latencji: 15–30 ms."""
    if not embedder.ready:
        raise HTTPException(status_code=503, detail="Model nie jest jeszcze gotowy.")

    t0 = time.perf_counter()
    vectors = embedder.encode([req.text])
    took = (time.perf_counter() - t0) * 1000
    logger.info("embed/query took_ms=%.1f", took)

    return QueryResponse(vector=vectors[0].tolist(), dim=embedder.dim)


@app.post("/embed/batch", response_model=BatchResponse)
def embed_batch(req: BatchRequest) -> BatchResponse:
    """Zimna ścieżka — lista tekstów, lista wektorów. Latencja nie boli."""
    if not embedder.ready:
        raise HTTPException(status_code=503, detail="Model nie jest jeszcze gotowy.")
    if len(req.texts) > settings.embed_max_batch_size:
        raise HTTPException(
            status_code=413,
            detail=f"Batch za duży: {len(req.texts)} > {settings.embed_max_batch_size}.",
        )

    t0 = time.perf_counter()
    vectors = embedder.encode(req.texts)
    took = (time.perf_counter() - t0) * 1000
    logger.info("embed/batch n=%d took_ms=%.1f", len(req.texts), took)

    return BatchResponse(
        vectors=vectors.tolist(),
        dim=embedder.dim,
        count=len(req.texts),
    )
