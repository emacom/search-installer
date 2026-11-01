"""Klienci zależności rdzenia: rola `embed` i Meilisearch.

Wspólne dla ról `gateway` (gorąca ścieżka zapytań) i `worker` (Faza 3, batch
embeddingów przy indeksowaniu) — obie wołają `embed` po sieci.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from .config import settings


class EmbedClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def embed_query(self, text: str) -> list[float]:
        """Wektor zapytania z roli `embed` (gorąca ścieżka)."""
        resp = await self._client.post(
            f"{settings.embed_url}/embed/query",
            json={"text": text},
            timeout=settings.embed_timeout,
        )
        resp.raise_for_status()
        return resp.json()["vector"]

    async def health(self) -> bool:
        try:
            r = await self._client.get(f"{settings.embed_url}/health", timeout=2)
            return r.status_code == 200
        except httpx.HTTPError:
            return False


class MeiliClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        self._headers = {"Authorization": f"Bearer {settings.meili_master_key}"}

    async def search(
        self,
        q: str,
        *,
        index: str,
        vector: list[float] | None,
        semantic_ratio: float,
        limit: int,
        filters: list[str] | None,
    ) -> dict[str, Any]:
        """Wyszukiwanie w indeksie `index`.

        - semantic_ratio == 0 → zwykłe keyword (bez wektora, bez hybrid).
        - semantic_ratio > 0  → hybrid (wymaga wektora; tryb user-provided).
        """
        body: dict[str, Any] = {
            "q": q,
            "limit": limit,
            "showRankingScore": True,
        }
        if filters:
            body["filter"] = filters
        if semantic_ratio > 0 and vector is not None:
            body["vector"] = vector
            body["hybrid"] = {"semanticRatio": semantic_ratio, "embedder": "default"}

        resp = await self._client.post(
            f"{settings.meili_url}/indexes/{index}/search",
            json=body,
            headers=self._headers,
            timeout=settings.meili_timeout,
        )
        resp.raise_for_status()
        return resp.json()

    # --- Operacje admina (provisioning indeksów per-merchant, Faza 2) ---

    async def create_index(self, uid: str, *, primary_key: str = "id") -> dict[str, Any]:
        resp = await self._client.post(
            f"{settings.meili_url}/indexes",
            json={"uid": uid, "primaryKey": primary_key},
            headers=self._headers,
            timeout=settings.meili_timeout,
        )
        resp.raise_for_status()
        return resp.json()

    async def update_settings(self, uid: str, settings_body: dict[str, Any]) -> dict[str, Any]:
        resp = await self._client.patch(
            f"{settings.meili_url}/indexes/{uid}/settings",
            json=settings_body,
            headers=self._headers,
            timeout=settings.meili_timeout,
        )
        resp.raise_for_status()
        return resp.json()

    async def delete_index(self, uid: str) -> dict[str, Any]:
        resp = await self._client.delete(
            f"{settings.meili_url}/indexes/{uid}",
            headers=self._headers,
            timeout=settings.meili_timeout,
        )
        resp.raise_for_status()
        return resp.json()

    async def wait_for_task(self, task_uid: int, *, timeout: float = 30.0) -> dict[str, Any]:
        """Czeka aż zadanie Meili osiągnie stan terminalny.

        `index_already_exists` traktujemy jako sukces (idempotencja provisioning).
        Inny `failed`/`canceled` → wyjątek. Timeout → wyjątek.
        """
        deadline = time.monotonic() + timeout
        while True:
            r = await self._client.get(
                f"{settings.meili_url}/tasks/{task_uid}",
                headers=self._headers,
                timeout=settings.meili_timeout,
            )
            r.raise_for_status()
            task = r.json()
            status = task.get("status")
            if status in ("succeeded", "failed", "canceled"):
                if status == "succeeded":
                    return task
                code = (task.get("error") or {}).get("code")
                if code == "index_already_exists":
                    return task
                raise RuntimeError(f"Zadanie Meili {task_uid} {status}: {task.get('error')}")
            if time.monotonic() > deadline:
                raise TimeoutError(f"Zadanie Meili {task_uid} nie skończyło się w {timeout}s")
            await asyncio.sleep(0.2)

    async def health(self) -> bool:
        try:
            r = await self._client.get(f"{settings.meili_url}/health", timeout=2)
            return r.status_code == 200
        except httpx.HTTPError:
            return False
