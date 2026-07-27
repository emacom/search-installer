"""Control-plane admina — onboarding merchantów (Faza 2).

Jeden chroniony punkt do zakładania merchantów i wydawania kluczy. Chroniony
kluczem admina z env (`ADMIN_API_KEY`); to NIE jest klucz merchanta (inny nagłówek,
inny scope). Gdy klucz admina nie jest skonfigurowany — endpointy zwracają 503,
żeby nie zostawić otwartego control-plane'u.

`POST /admin/merchants` zamyka stan przejściowy z Fazy 2: były funkcje cyklu życia,
ale brakowało triggera, więc `/search` zwracał 401 (brak jakiegokolwiek klucza).
"""
from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import merchants as merchants_svc
from ..config import settings
from ..db import get_session
from ..models import Merchant, MerchantStatus
from .schemas import (
    CreateMerchantRequest,
    CreateMerchantResponse,
    IssuedKey,
    MerchantInfo,
)

router = APIRouter(prefix="/admin", tags=["admin"])


async def require_admin(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> None:
    """Bramka admina: stały klucz z env. 503 gdy niewłączony, 401 gdy zły."""
    if not settings.admin_api_key:
        raise HTTPException(status_code=503, detail="Admin nieskonfigurowany.")
    if not x_admin_key or not secrets.compare_digest(x_admin_key, settings.admin_api_key):
        raise HTTPException(status_code=401, detail="Nieprawidłowy klucz admina.")


def _merchant_info(m: Merchant) -> MerchantInfo:
    return MerchantInfo(
        id=m.id, name=m.name, status=m.status, plan=m.plan,
        index_uid=m.index_uid, created_at=m.created_at,
    )


@router.post(
    "/merchants",
    response_model=CreateMerchantResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def create_merchant(
    req: CreateMerchantRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> CreateMerchantResponse:
    """Zakłada merchanta (+ indeks) i wydaje mu pierwszy klucz API.

    Z `adopt_index_uid` merchant przejmuje istniejący indeks (np. seed `products`)
    bez provisioningu — do testów na realnych danych. Inaczej tworzymy świeży indeks.
    """
    meili = request.app.state.meili
    merchant = await merchants_svc.create_merchant(
        session, meili,
        name=req.name,
        plan=req.plan,
        dim=settings.embed_dim,
        adopt_index_uid=req.adopt_index_uid,
    )
    _, plaintext = await merchants_svc.issue_api_key(session, merchant.id)
    # prefiks z plaintextu (klucz w bazie trzyma tylko hash + prefix)
    return CreateMerchantResponse(
        merchant=_merchant_info(merchant),
        api_key=IssuedKey(plaintext=plaintext, prefix=plaintext[:11], scope="search"),
    )


@router.get(
    "/merchants",
    response_model=list[MerchantInfo],
    dependencies=[Depends(require_admin)],
)
async def list_merchants(
    session: AsyncSession = Depends(get_session),
) -> list[MerchantInfo]:
    """Lista merchantów (bez skasowanych) — szybki wgląd w control-plane."""
    res = await session.execute(
        select(Merchant)
        .where(Merchant.status != MerchantStatus.DELETED)
        .order_by(Merchant.id)
    )
    return [_merchant_info(m) for m in res.scalars().all()]


@router.post(
    "/merchants/{merchant_id}/keys",
    response_model=IssuedKey,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def issue_key(
    merchant_id: int,
    session: AsyncSession = Depends(get_session),
) -> IssuedKey:
    """Wydaje kolejny klucz API istniejącemu merchantowi (np. rotacja)."""
    merchant = await session.get(Merchant, merchant_id)
    if merchant is None or merchant.status == MerchantStatus.DELETED:
        raise HTTPException(status_code=404, detail="Merchant nie istnieje.")
    _, plaintext = await merchants_svc.issue_api_key(session, merchant_id)
    return IssuedKey(plaintext=plaintext, prefix=plaintext[:11], scope="search")


@router.delete(
    "/merchants/{merchant_id}",
    dependencies=[Depends(require_admin)],
)
async def delete_merchant(
    merchant_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Kasuje indeks merchanta (RODO), oznacza `deleted` i revoke'uje klucze.

    Uwaga: gdy merchant adoptował współdzielony indeks (np. `products`), zostanie on
    również skasowany — z adopcji korzystamy świadomie dla testowego/seed merchanta.
    """
    meili = request.app.state.meili
    ok = await merchants_svc.delete_merchant(session, meili, merchant_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Merchant nie istnieje.")
    return {"deleted": True, "merchant_id": merchant_id}
