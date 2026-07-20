"""Provisioning indeksów per-merchant w Meilisearch — Faza 2.

Tworzy/kasuje indeks merchanta z ustawieniami rdzeniowymi (mirror
`engine/meili/settings.json`). W Fazie 3 do tych ustawień dojdą pola własne
z profilu mapowania (reconcile `searchable`/`filterable`/`sortable`).
"""
from __future__ import annotations

from .clients import MeiliClient


def base_index_settings(dim: int) -> dict:
    """Ustawienia rdzeniowe indeksu (schemat z Fazy 1)."""
    return {
        "searchableAttributes": ["title", "description", "sku", "ean"],
        "filterableAttributes": ["brand", "category", "price", "availability"],
        "sortableAttributes": ["price"],
        "embedders": {"default": {"source": "userProvided", "dimensions": dim}},
    }


async def provision_index(meili: MeiliClient, uid: str, dim: int) -> None:
    """Tworzy indeks `uid` (primaryKey=id) i nakłada ustawienia rdzeniowe. Idempotentne."""
    res = await meili.create_index(uid, primary_key="id")
    if "taskUid" in res:
        await meili.wait_for_task(res["taskUid"])  # index_already_exists tolerowane
    res = await meili.update_settings(uid, base_index_settings(dim))
    if "taskUid" in res:
        await meili.wait_for_task(res["taskUid"])


async def deprovision_index(meili: MeiliClient, uid: str) -> None:
    """Kasuje indeks merchanta (RODO — klient odchodzi → kasujemy jego dane)."""
    res = await meili.delete_index(uid)
    if "taskUid" in res:
        await meili.wait_for_task(res["taskUid"])
