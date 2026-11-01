#!/usr/bin/env python3
"""Weryfikacja izolacji multi-merchant (Faza 2).

Dowodzi, że dwóch merchantów na osobnych indeksach jest w pełni odizolowanych:
klucz merchanta A nie widzi danych merchanta B i odwrotnie. `/search` routuje po
`merchant.index_uid` wyliczonym z klucza API — więc sam klucz determinuje indeks.

Scenariusz:
  - Merchant A = seed adoptujący indeks `products` (armatura łazienkowa, 89k).
  - Merchant B = świeży merchant + własny indeks, zasilony produktami z INNEJ
    domeny (rowery/narzędzia/AGD) z prawdziwymi wektorami z roli `embed`.
  - Krzyżowe zapytania: produkt z domeny B szukany kluczem A → 0 trafień (i odwrotnie).

Bezpieczny i powtarzalny: na końcu kasuje merchanta B (jego własny indeks; NIE rusza
współdzielonego `products`). Wymaga działającego stacku (`make up`) i `.env`.

Wymaga seed-merchanta A na indeksie `products` (załóż przez `POST /admin/merchants`
z `adopt_index_uid="products"`). Uruchamiać z katalogu głównego repo (czyta `.env`):

    make verify-isolation        # albo:  python3 core/tools/verify_isolation.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

GATEWAY = "http://localhost:8080"
MEILI = "http://localhost:7700"
EMBED = "http://localhost:8081"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for line in Path(".env").read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        env[k.strip()] = v.strip()
    return env


def req(method: str, url: str, *, body=None, headers=None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or "{}")


def wait_task(task_uid: int, meili_key: str) -> None:
    auth = {"Authorization": f"Bearer {meili_key}"}
    for _ in range(150):
        _, t = req("GET", f"{MEILI}/tasks/{task_uid}", headers=auth)
        if t.get("status") in ("succeeded", "failed", "canceled"):
            if t["status"] != "succeeded":
                raise RuntimeError(f"Meili task {task_uid}: {t}")
            return
        time.sleep(0.2)
    raise TimeoutError(f"Meili task {task_uid} timeout")


def search(key: str, query: str) -> dict:
    _, d = req("POST", f"{GATEWAY}/search",
               body={"query": query},
               headers={"Authorization": f"Bearer {key}"})
    return d


def titles(d: dict) -> list[str]:
    return [(h.get("title") or "") for h in d.get("hits", [])]


def any_contains(ts: list[str], *markers: str) -> bool:
    """Czy którykolwiek tytuł zawiera dowolny z markerów (case-insensitive)."""
    low = [t.lower() for t in ts]
    return any(m.lower() in t for t in low for m in markers)


# Produkty merchanta B — celowo INNA domena niż łazienki (rowery/narzędzia/AGD).
B_PRODUCTS = [
    {"id": "b-1", "title": "Rower górski Kross Level 3.0",
     "description": "Lekka rama aluminiowa, hamulce tarczowe, 29 cali, 21 biegów.",
     "brand": "Kross", "category": "Rowery", "price": 2899.0, "availability": "in_stock"},
    {"id": "b-2", "title": "Wiertarka udarowa Makita HP1631",
     "description": "Moc 710W, uchwyt 13mm, do betonu drewna i metalu.",
     "brand": "Makita", "category": "Elektronarzędzia", "price": 249.0, "availability": "in_stock"},
    {"id": "b-3", "title": "Ekspres ciśnieniowy DeLonghi Magnifica",
     "description": "Automatyczny młynek, spienianie mleka, 15 barów.",
     "brand": "DeLonghi", "category": "AGD", "price": 1799.0, "availability": "in_stock"},
]


def embed_text(p: dict) -> str:
    """Tekst, z którego liczymy wektor produktu — jak w ingeście."""
    return f"{p['title']}. {p['description']}"


def main() -> int:
    env = load_env()
    admin_key = env.get("ADMIN_API_KEY", "")
    meili_key = env.get("MEILI_MASTER_KEY", "")
    if not admin_key or not meili_key:
        print("BŁĄD: brak ADMIN_API_KEY / MEILI_MASTER_KEY w .env")
        return 2
    admin_h = {"X-Admin-Key": admin_key}

    # --- Merchant A (seed na indeksie `products`) ---
    st, merchants = req("GET", f"{GATEWAY}/admin/merchants", headers=admin_h)
    a = next((m for m in merchants if m["index_uid"] == "products"), None)
    if not a:
        print("BŁĄD: brak seed-merchanta na indeksie `products` (załóż go najpierw).")
        return 2
    _, ak = req("POST", f"{GATEWAY}/admin/merchants/{a['id']}/keys", headers=admin_h)
    key_a = ak["plaintext"]
    print(f"Merchant A: id={a['id']} index={a['index_uid']}  klucz={key_a[:11]}…")

    # --- Merchant B (świeży indeks) ---
    st, resp = req("POST", f"{GATEWAY}/admin/merchants", headers=admin_h,
                   body={"name": "Test izolacji B", "plan": "trial"})
    if st != 201:
        print(f"BŁĄD tworzenia B: {st} {resp}")
        return 2
    b = resp["merchant"]
    key_b = resp["api_key"]["plaintext"]
    print(f"Merchant B: id={b['id']} index={b['index_uid']}  klucz={key_b[:11]}…")
    assert b["index_uid"] != a["index_uid"], "B dostał ten sam indeks co A!"

    try:
        # --- Zasil indeks B (embedding z roli `embed` + upsert z wektorami) ---
        _, emb = req("POST", f"{EMBED}/embed/batch",
                     body={"texts": [embed_text(p) for p in B_PRODUCTS]})
        docs = [{**p, "_vectors": {"default": v}}
                for p, v in zip(B_PRODUCTS, emb["vectors"])]
        st, task = req("POST", f"{MEILI}/indexes/{b['index_uid']}/documents",
                       body=docs, headers={"Authorization": f"Bearer {meili_key}"})
        wait_task(task["taskUid"], meili_key)
        print(f"Zindeksowano {len(docs)} produktów (domena: rowery/narzędzia/AGD) do indeksu B.\n")

        # --- Weryfikacja po ZAWARTOŚCI wyników (nie po `total` — hybrid zwraca
        #     cały indeks porankowany, więc total jest zawsze > 0). ---
        B_MARKERS = ("Kross", "Makita", "DeLonghi", "Rower", "Wiertarka", "Ekspres")
        A_MARKERS = ("umywalk", "bateria", "sedes", "prysznic", "armatur")

        checks = []  # (opis, czy_ok)

        # 1) B widzi WŁASNE dane (top trafienie z domeny B).
        tb = titles(search(key_b, "rower górski Kross"))
        checks.append(("B widzi własny produkt (rower)", any_contains(tb, "Kross", "Rower")))

        # 2) KLUCZOWE: A pyta o produkt B → w wynikach A NIE MA żadnego produktu B.
        ta = titles(search(key_a, "rower górski Kross"))
        checks.append(("A NIE widzi danych B (rower)", not any_contains(ta, *B_MARKERS)))
        ta2 = titles(search(key_a, "wiertarka udarowa Makita"))
        checks.append(("A NIE widzi danych B (wiertarka)", not any_contains(ta2, *B_MARKERS)))

        # 3) B pyta o produkt A → w wynikach B NIE MA żadnego produktu łazienkowego
        #    (B ma tylko 3 swoje dokumenty).
        tb2 = titles(search(key_b, "bateria umywalkowa stojąca"))
        checks.append(("B NIE widzi danych A (łazienki)", not any_contains(tb2, *A_MARKERS)))

        # 4) A widzi własne dane (sanity — domena łazienkowa działa).
        ta3 = titles(search(key_a, "bateria umywalkowa stojąca"))
        checks.append(("A widzi własne produkty (łazienki)", any_contains(ta3, *A_MARKERS)))

        all_ok = True
        print(f"{'TEST':<40}{'wynik'}")
        print("-" * 52)
        for desc, ok in checks:
            all_ok &= ok
            print(f"{desc:<40}{'✓ OK' if ok else '✗ FAIL'}")
        print("-" * 52)

        # Dowód routingu: ten sam string, dwa klucze → rozłączne zbiory produktów.
        print("Dowód routingu (ten sam string „rower górski Kross”, top 3):")
        print(f"  klucz A → {ta[:3]}")
        print(f"  klucz B → {tb[:3]}")
        print(f"\n{'IZOLACJA POTWIERDZONA ✓' if all_ok else 'IZOLACJA NARUSZONA ✗'}")
        return 0 if all_ok else 1
    finally:
        # Sprzątanie: kasujemy B (jego własny indeks). A (współdzielony `products`) zostaje.
        req("DELETE", f"{GATEWAY}/admin/merchants/{b['id']}", headers=admin_h)
        print(f"(sprzątnięto merchanta B id={b['id']} + jego indeks)")


if __name__ == "__main__":
    sys.exit(main())
