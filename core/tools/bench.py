"""Pomiar latencji /embed/query (rola `embed`) — kryterium Fazy 1 (cel: 15–30 ms na CPU).

Uruchamia serię zapytań i raportuje p50 / p95 / p99.
Wymaga tylko biblioteki standardowej + `requests` (lub urllib).

Użycie:
    make bench
    python3 core/tools/bench.py [URL] [N]
    python3 core/tools/bench.py http://localhost:8081 200
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request

QUERIES = [
    "czarne buty skórzane męskie",
    "wodoodporna kurtka zimowa",
    "bezprzewodowe słuchawki douszne",
    "ekspres do kawy ciśnieniowy",
    "tani laptop do biura",
    "rower górski 29 cali",
    "organiczna kawa ziarnista",
    "lampka biurkowa led z regulacją",
]


def _post(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8081"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    url = f"{base}/embed/query"

    # Rozgrzewka (nie liczona do statystyk).
    for _ in range(5):
        _post(url, {"text": QUERIES[0]})

    latencies: list[float] = []
    for i in range(n):
        text = QUERIES[i % len(QUERIES)]
        t0 = time.perf_counter()
        out = _post(url, {"text": text})
        latencies.append((time.perf_counter() - t0) * 1000)
        assert out["dim"] == len(out["vector"]), "dim != długość wektora"

    latencies.sort()

    def pct(p: float) -> float:
        idx = min(len(latencies) - 1, int(len(latencies) * p))
        return latencies[idx]

    print(f"Zapytań: {n}  (endpoint: {url})")
    print(f"  min : {latencies[0]:.1f} ms")
    print(f"  p50 : {pct(0.50):.1f} ms")
    print(f"  p95 : {pct(0.95):.1f} ms")
    print(f"  p99 : {pct(0.99):.1f} ms")
    print(f"  max : {latencies[-1]:.1f} ms")
    print("Cel Fazy 1: p50 w przedziale 15–30 ms (CPU, ONNX).")


if __name__ == "__main__":
    main()
