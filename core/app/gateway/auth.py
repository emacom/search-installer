"""Uwierzytelnianie merchantów — Faza 2.

Zależność FastAPI: z klucza API w nagłówku rozwiązuje aktywnego merchanta.
Klucz przyjmujemy jako `Authorization: Bearer <key>` lub `X-Api-Key: <key>`.
W bazie trzymamy tylko hash — porównujemy hash przychodzącego klucza (lookup O(1)).
"""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..keys import hash_api_key
from ..models import ApiKey, KeyStatus, Merchant, MerchantStatus


def _extract_key(authorization: str | None, x_api_key: str | None) -> str:
    """Wyciąga klucz z nagłówka. 401 gdy brak."""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        if token:
            return token
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()
    raise HTTPException(status_code=401, detail="Brak klucza API.")


async def get_merchant(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-Api-Key"),
    session: AsyncSession = Depends(get_session),
) -> Merchant:
    """Waliduje klucz API i zwraca aktywnego merchanta.

    401 — brak/nieprawidłowy/odwołany klucz.
    403 — merchant zawieszony lub skasowany.
    """
    key = _extract_key(authorization, x_api_key)
    res = await session.execute(
        select(ApiKey).where(
            ApiKey.key_hash == hash_api_key(key),
            ApiKey.status == KeyStatus.ACTIVE,
        )
    )
    api_key = res.scalar_one_or_none()
    if api_key is None:
        raise HTTPException(status_code=401, detail="Nieprawidłowy klucz API.")

    merchant = await session.get(Merchant, api_key.merchant_id)
    if merchant is None or merchant.status != MerchantStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Konto merchanta nieaktywne.")
    return merchant
