"""Ewaluacja jakości wyszukiwania PL — hybrid vs keyword (Faza 1).

Dla każdego zapytania odpytuje gateway dwoma trybami i pokazuje top-N obok
siebie, by ręcznie ocenić, czy hybrid bije czyste keyword.

  - HYBRID : tryb domyślny gatewaya (bramki + alfa z konfiguracji)
  - KEYWORD: wymuszony semantic_ratio=0, apply_gates=false

Użycie:
    python core/tools/eval/run_eval.py [GATEWAY_URL] [TOP_N] [SEMANTIC_RATIO]
    python core/tools/eval/run_eval.py http://localhost:8080 5 0.7
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from queries import ALL  # noqa: E402


def search(base: str, query: str, *, ratio=None, gates=True, top=5):
    """Zwraca (odpowiedź, czas_ms) — czas całego żądania /search z perspektywy klienta."""
    body = {"query": query, "limit": top, "apply_gates": gates}
    if ratio is not None:
        body["semantic_ratio"] = ratio
    req = urllib.request.Request(
        f"{base}/search",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())
    return data, (time.perf_counter() - t0) * 1000


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    ratio = float(sys.argv[3]) if len(sys.argv) > 3 else None  # None = domyślna

    hyb_times: list[float] = []
    kw_times: list[float] = []

    for group, queries in ALL.items():
        print(f"\n{'='*78}\n## {group}\n{'='*78}")
        for q in queries:
            hyb, hyb_ms = search(base, q, ratio=ratio, gates=True, top=top)
            kw, kw_ms = search(base, q, ratio=0.0, gates=False, top=top)
            hyb_times.append(hyb_ms)
            kw_times.append(kw_ms)
            print(f"\n▶ {q!r}   [hybrid: mode={hyb['mode']} gate={hyb['gate']} "
                  f"ratio={hyb['semantic_ratio']}]  czas: hybrid={hyb_ms:.0f}ms "
                  f"keyword={kw_ms:.0f}ms")
            print(f"  {'HYBRID':<40} | KEYWORD")
            ht = [h["title"][:38] for h in hyb["hits"]]
            kt = [h["title"][:38] for h in kw["hits"]]
            for i in range(top):
                left = ht[i] if i < len(ht) else "—"
                right = kt[i] if i < len(kt) else "—"
                print(f"  {left:<40} | {right}")

    def pct(xs, p):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(len(xs) * p))]

    rule = "=" * 78
    print(f"\n{rule}\n## Czas wyszukiwania (latencja /search, {len(hyb_times)} zapytań)\n{rule}")
    print(f"  HYBRID  (embed+meili): p50={pct(hyb_times, 0.5):.0f}ms  "
          f"p95={pct(hyb_times, 0.95):.0f}ms  max={max(hyb_times):.0f}ms")
    print(f"  KEYWORD (sam meili)  : p50={pct(kw_times, 0.5):.0f}ms  "
          f"p95={pct(kw_times, 0.95):.0f}ms  max={max(kw_times):.0f}ms")


if __name__ == "__main__":
    main()
