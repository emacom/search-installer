"""Rola `gateway` — jedyny publiczny punkt wejścia rdzenia.

POST /search → (bramki) → embed zapytania → hybrid Meilisearch → czysty JSON.
Klient nie wie, że pod spodem jest Meilisearch (silnik wymienny).

Wektor zapytania liczy rola `embed` — wołana po sieci (`EMBED_URL`), nie
in-process: jedna kopia modelu w RAM na całą instalację.
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import Depends, FastAPI, HTTPException

from ..clients import EmbedClient, MeiliClient
from ..config import settings
from ..db import init_models
from ..models import Merchant
from . import gates
from .admin import router as admin_router
from .auth import get_merchant
from .schemas import HealthResponse, ProductHit, SearchRequest, SearchResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("gateway")

# Pola produktu zwracane klientowi — wszystko inne (w tym _vectors,
# _rankingScore, pola wewnętrzne) jest celowo odcinane.
_PRODUCT_FIELDS = (
    "title", "description", "sku", "ean", "brand",
    "category", "price", "availability", "url", "image_url",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tabele merchantów/kluczy (MVP: create_all; docelowo Alembic).
    await init_models()
    # Współdzielony klient HTTP (keep-alive) na całe życie procesu.
    async with httpx.AsyncClient() as client:
        app.state.embed = EmbedClient(client)
        app.state.meili = MeiliClient(client)
        logger.info(
            "Gateway gotowy. embed=%s meili=%s alfa=%.2f",
            settings.embed_url, settings.meili_url,
            settings.default_semantic_ratio,
        )
        yield


app = FastAPI(
    title="Search Gateway",
    description="Publiczne API wyszukiwania hybrid (keyword + wektory).",
    version="1.0.0",
    lifespan=lifespan,
)

# Control-plane admina (onboarding merchantów) — chroniony kluczem z env.
app.include_router(admin_router)


def _build_filters(filters: dict[str, Any] | None) -> list[str] | None:
    """Prosty filtr równościowy: {pole: wartość} → ['pole = \"wartość\"']."""
    if not filters:
        return None
    out: list[str] = []
    for field, value in filters.items():
        if isinstance(value, (int, float)):
            out.append(f"{field} = {value}")
        else:
            safe = str(value).replace('"', '\\"')
            out.append(f'{field} = "{safe}"')
    return out


def _shape_hit(hit: dict[str, Any]) -> ProductHit:
    """Mapuje surowy hit Meilisearcha na czysty kontrakt klienta."""
    data = {f: hit.get(f) for f in _PRODUCT_FIELDS}
    return ProductHit(id=hit.get("id"), score=hit.get("_rankingScore"), **data)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    embed_ok = await app.state.embed.health()
    meili_ok = await app.state.meili.health()
    status = "ok" if (embed_ok and meili_ok) else "degraded"
    if status != "ok":
        raise HTTPException(
            status_code=503,
            detail={
                "status": status,
                "embed": "ok" if embed_ok else "down",
                "meilisearch": "ok" if meili_ok else "down",
            },
        )
    return HealthResponse(status="ok", embed="ok", meilisearch="ok")


@app.post("/search", response_model=SearchResponse)
async def search(
    req: SearchRequest,
    merchant: Merchant = Depends(get_merchant),
) -> SearchResponse:
    # Fraza jest już przycięta i niepusta (walidacja w SearchRequest).
    query = req.query

    if not merchant.index_uid:
        # Merchant aktywny, ale bez indeksu — provisioning niedokończony.
        raise HTTPException(status_code=503, detail="Indeks merchanta niedostępny.")

    # Górny limit pilnuje schemat (le=search_max_limit); tu tylko domyślna wartość.
    limit = req.limit or settings.search_default_limit
    base_ratio = (
        req.semantic_ratio
        if req.semantic_ratio is not None
        else settings.default_semantic_ratio
    )

    # Bramki: SKU/EAN i krótkie frazy → keyword only.
    if req.apply_gates:
        decision = gates.decide(query, base_ratio, settings.min_words_for_semantic)
    else:
        mode = "keyword" if base_ratio == 0.0 else "hybrid"
        decision = gates.GateDecision(base_ratio, mode, "gates_off")

    t0 = time.perf_counter()

    # Embed zapytania tylko gdy faktycznie idziemy semantycznie.
    vector = None
    if decision.semantic_ratio > 0:
        try:
            vector = await app.state.embed.embed_query(query)
        except httpx.HTTPError as e:
            logger.error("Rola embed nieosiągalna: %s", e)
            raise HTTPException(status_code=502, detail="Błąd usługi embeddingu.")

    try:
        result = await app.state.meili.search(
            query,
            index=merchant.index_uid,  # routing per merchant
            vector=vector,
            semantic_ratio=decision.semantic_ratio,
            limit=limit,
            filters=_build_filters(req.filters),
        )
    except httpx.HTTPError as e:
        logger.error("Meilisearch nieosiągalny: %s", e)
        raise HTTPException(status_code=502, detail="Błąd usługi wyszukiwania.")

    hits = [_shape_hit(h) for h in result.get("hits", [])]
    took = (time.perf_counter() - t0) * 1000
    logger.info(
        "search merchant=%s mode=%s gate=%s ratio=%.2f hits=%d took_ms=%.1f q=%r",
        merchant.id, decision.mode, decision.gate, decision.semantic_ratio,
        len(hits), took, query,
    )

    return SearchResponse(
        query=query,
        mode=decision.mode,
        semantic_ratio=decision.semantic_ratio,
        gate=decision.gate,
        total=result.get("estimatedTotalHits", len(hits)),
        hits=hits,
    )
