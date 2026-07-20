"""Generowanie i hashowanie kluczy API merchantów — Faza 2.

Klucz API to losowy token o wysokiej entropii, więc do przechowywania używamy
szybkiego SHA-256 (NIE bcrypt — ten jest dla niskoentropijnych haseł i nie da
się po nim zrobić lookup). W bazie trzymamy tylko hash; plaintext pokazujemy
klientowi raz, przy wygenerowaniu.
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

_PREFIX = "sk_"


@dataclass(frozen=True)
class GeneratedKey:
    plaintext: str   # pokazywany klientowi RAZ
    key_hash: str    # zapisywany w bazie
    prefix: str      # czytelny fragment do wyświetlania (nie sekret)


def hash_api_key(plaintext: str) -> str:
    """SHA-256 (hex) klucza — używane przy zapisie i przy walidacji (lookup)."""
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()


def generate_api_key() -> GeneratedKey:
    """Nowy klucz: `sk_<token>`. Zwraca plaintext + hash + prefiks."""
    token = secrets.token_urlsafe(32)
    plaintext = f"{_PREFIX}{token}"
    return GeneratedKey(
        plaintext=plaintext,
        key_hash=hash_api_key(plaintext),
        prefix=plaintext[:11],
    )
