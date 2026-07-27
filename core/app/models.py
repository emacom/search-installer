"""Modele danych merchantów (control-plane) — Faza 2.

Źródło prawdy o klientach SaaS i ich kluczach API. Trwałe, relacyjne dane
w PostgreSQL (Meili = indeks, Redis = liczniki/kolejka, Postgres = system-of-record).

- `Merchant`  — jeden klient-sklep; jednostka izolacji i rozliczania.
- `ApiKey`    — klucz API merchanta; przechowujemy WYŁĄCZNIE hash (SHA-256),
                plaintext pokazujemy raz przy wygenerowaniu.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# Statusy jako stałe (nie ENUM w DB — prostsze migracje).
class MerchantStatus:
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELETED = "deleted"


class KeyStatus:
    ACTIVE = "active"
    REVOKED = "revoked"


class Merchant(Base):
    """Klient-sklep korzystający z SaaS. `index_uid` mapuje go na indeks Meili."""

    __tablename__ = "merchants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default=MerchantStatus.ACTIVE)
    plan: Mapped[str] = mapped_column(String(50), default="trial")
    # Nazwa indeksu w Meili. Konwencja: `merchant_{id}_products`, ale trzymamy
    # jawnie — dzięki temu można wskazać istniejący indeks (np. seed) bez zgadywania.
    # Nullable: tuż po INSERT nie znamy jeszcze id; uid nadajemy po flush, przed commit.
    index_uid: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    api_keys: Mapped[list["ApiKey"]] = relationship(
        back_populates="merchant", cascade="all, delete-orphan"
    )

    @staticmethod
    def default_index_uid(merchant_id: int) -> str:
        return f"merchant_{merchant_id}_products"


class ApiKey(Base):
    """Klucz API merchanta. W bazie tylko hash — plaintext nie jest przechowywany."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"), index=True
    )
    # SHA-256 (hex) klucza — unikalny, indeksowany dla szybkiego lookup przy auth.
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Czytelny prefiks do wyświetlania w panelu (np. "sk_AbC12345"), nie sekret.
    prefix: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(20), default=KeyStatus.ACTIVE)
    scope: Mapped[str] = mapped_column(String(50), default="search")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    merchant: Mapped["Merchant"] = relationship(back_populates="api_keys")
