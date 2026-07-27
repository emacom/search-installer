# Eval — ewaluacja jakości wyszukiwania

Porównuje wyniki **hybrid** vs **keyword** na zestawie polskich zapytań, by ocenić,
czy semantyka realnie poprawia trafność. Ewaluacja **jakościowa** (ocena „na oko") —
rygorystyczne metryki (precision@k, nDCG, sweep alfy, recall) to dług opisany w sekcji
„Jakość wyszukiwania — rygorystyczna ewaluacja" w [`plan.md`](../../../plan.md).

## Pliki

| Plik | Opis |
|------|------|
| `queries.py`  | 52 zapytania testowe PL w 5 kategoriach (opisowe, synonimy, literówki, intencyjne, krótkie/kody) |
| `run_eval.py` | dla każdego zapytania top-N w dwóch trybach obok siebie + pomiar czasu `/search` |

## Użycie

Wymaga działającego **gatewaya** i **zapełnionego indeksu**.

```bash
make eval
# lub bezpośrednio:
python3 core/tools/eval/run_eval.py [GATEWAY_URL] [TOP_N] [SEMANTIC_RATIO]
python3 core/tools/eval/run_eval.py http://localhost:8080 5 0.7
```

- **HYBRID** — tryb domyślny gatewaya (bramki + alfa z konfiguracji)
- **KEYWORD** — wymuszony `semantic_ratio=0`, `apply_gates=false`

> ⚠️ Zestaw zapytań jest specyficzny dla katalogu **łazienkowego** (feed Ceneo użyty
> do walidacji Fazy 1). Inne domeny (buty, AGD/RTV, narzędzia, meble) wymagają
> własnych zestawów — ewaluacja jest **per-domena**, nie globalna.
