"""Konfiguracja indeksu Meilisearch — Faza 1 (single-merchant).

Idempotentny skrypt: tworzy indeks `products` i nakłada ustawienia
(searchable/filterable/sortable + embedder „user-provided").
Używa wyłącznie biblioteki standardowej. Czyta sekrety z `.env`.

Użycie:
    python engine/meili/setup_index.py
    python engine/meili/setup_index.py --show     # tylko pokaż obecne ustawienia
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"


def load_dotenv() -> dict[str, str]:
    """Lekki parser .env — bez zewnętrznych zależności."""
    env: dict[str, str] = {}
    dotenv = REPO_ROOT / ".env"
    if dotenv.is_file():
        for line in dotenv.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            env[key.strip()] = val.strip()
    # Zmienne ze środowiska mają pierwszeństwo nad plikiem.
    for k, v in os.environ.items():
        if k in env or k.startswith(("MEILI_", "EMBED_")):
            env[k] = v
    return env


ENV = load_dotenv()
BASE_URL = f"http://localhost:{ENV.get('MEILI_PORT', '7700')}"
KEY = ENV.get("MEILI_MASTER_KEY", "")
INDEX = ENV.get("MEILI_INDEX", "products")
DIM = int(ENV.get("EMBED_DIM", "384"))


def _request(method: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode())


def wait_for_task(task_uid: int, label: str) -> str:
    """Czeka aż zadanie Meilisearch osiągnie stan terminalny."""
    while True:
        task = _request("GET", f"/tasks/{task_uid}")
        status = task.get("status")
        if status in ("succeeded", "failed", "canceled"):
            if status == "succeeded":
                print(f"  [{label}] OK")
            else:
                err = task.get("error", {})
                code = err.get("code", "?")
                # „index_already_exists" przy tworzeniu to nie błąd — idziemy dalej.
                if code == "index_already_exists":
                    print(f"  [{label}] indeks już istnieje — pomijam")
                    return "succeeded"
                print(f"  [{label}] BŁĄD: {code} — {err.get('message', '')}")
            return status
        time.sleep(0.2)


def show_settings() -> None:
    settings = _request("GET", f"/indexes/{INDEX}/settings")
    print(json.dumps(settings, indent=2, ensure_ascii=False))


def main() -> None:
    if not KEY:
        sys.exit("BŁĄD: brak MEILI_MASTER_KEY (sprawdź .env).")

    print(f"Meilisearch: {BASE_URL}  |  indeks: {INDEX}  |  dim: {DIM}")

    if "--show" in sys.argv:
        show_settings()
        return

    # 1) Utworzenie indeksu (primaryKey = id).
    res = _request("POST", "/indexes", {"uid": INDEX, "primaryKey": "id"})
    if "taskUid" in res:
        wait_for_task(res["taskUid"], "tworzenie indeksu")

    # 2) Nałożenie ustawień z settings.json (z podstawieniem wymiaru wektora).
    settings = json.loads(SETTINGS_FILE.read_text())
    settings["embedders"]["default"]["dimensions"] = DIM
    res = _request("PATCH", f"/indexes/{INDEX}/settings", settings)
    if "taskUid" in res:
        status = wait_for_task(res["taskUid"], "ustawienia")
        if status != "succeeded":
            sys.exit(1)

    print("\nGotowe. Aktualne ustawienia:")
    show_settings()


if __name__ == "__main__":
    main()
