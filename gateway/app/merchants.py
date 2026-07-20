"""Cykl życia merchanta (control-plane) — Faza 2.

Łączy zapis w Postgresie z provisioningiem indeksu w Meili:
- `create_merchant`        — insert + nadanie `index_uid` + utworzenie indeksu
- `delete_merchant`        — skasowanie indeksu (RODO) + status `deleted` + revoke kluczy
- `issue_api_key`          — wygenerowanie klucza (plaintext zwracany RAZ)
- `index_uid_for_merchant` — mapowanie `merchant_id → indeks` (routing w gateway)
"""
from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import provisioning
from .clients import MeiliClient
from .keys import GeneratedKey, generate_api_key
from .models import ApiKey, KeyStatus, Merchant, MerchantStatus


async def create_merchant(
    session: AsyncSession,
    meili: MeiliClient,
    *,
    name: str,
    plan: str = "trial",
    dim: int = 384,
    adopt_index_uid: str | None = None,
) -> Merchant:
    """Zakłada merchanta i provisionuje jego indeks Meili.

    Kolejność: insert → flush (nadaje id) → ustal `index_uid` → utwórz indeks →
    commit. Jeśli provisioning padnie, transakcja jest wycofywana (brak osieroconego
    rekordu bez indeksu).

    `adopt_index_uid`: wskazanie ISTNIEJĄCEGO indeksu (np. seed `products` z Fazy 1)
    zamiast tworzenia nowego — merchant przejmuje gotowe dane bez reindeksu. Pomijamy
    wtedy provisioning, by nie nadpisać ustawień istniejącego indeksu.
    """
    merchant = Merchant(name=name, plan=plan)
    session.add(merchant)
    await session.flush()  # nadaje merchant.id
    if adopt_index_uid:
        merchant.index_uid = adopt_index_uid
    else:
        merchant.index_uid = Merchant.default_index_uid(merchant.id)
        await provisioning.provision_index(meili, merchant.index_uid, dim)
    await session.commit()
    await session.refresh(merchant)
    return merchant


async def delete_merchant(
    session: AsyncSession, meili: MeiliClient, merchant_id: int
) -> bool:
    """Kasuje indeks merchanta (RODO), oznacza go jako `deleted` i revoke'uje klucze."""
    merchant = await session.get(Merchant, merchant_id)
    if merchant is None:
        return False
    if merchant.index_uid:
        await provisioning.deprovision_index(meili, merchant.index_uid)
    merchant.status = MerchantStatus.DELETED
    await session.execute(
        update(ApiKey)
        .where(ApiKey.merchant_id == merchant_id)
        .values(status=KeyStatus.REVOKED)
    )
    await session.commit()
    return True


async def issue_api_key(
    session: AsyncSession, merchant_id: int, *, scope: str = "search"
) -> tuple[ApiKey, str]:
    """Generuje klucz dla merchanta. Zwraca (rekord, plaintext) — plaintext RAZ."""
    gen: GeneratedKey = generate_api_key()
    key = ApiKey(
        merchant_id=merchant_id,
        key_hash=gen.key_hash,
        prefix=gen.prefix,
        scope=scope,
    )
    session.add(key)
    await session.commit()
    await session.refresh(key)
    return key, gen.plaintext


async def index_uid_for_merchant(
    session: AsyncSession, merchant_id: int
) -> str | None:
    """Mapowanie merchant_id → nazwa indeksu Meili (routing)."""
    res = await session.execute(
        select(Merchant.index_uid).where(Merchant.id == merchant_id)
    )
    return res.scalar_one_or_none()
