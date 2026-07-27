"""Eksport modelu MiniLM do ONNX — krok BUILD-TIME.

Uruchamiane w stage'u "builder" Dockerfile (z PyTorch + optimum).
Produkuje katalog z `model.onnx` + plikami tokenizera/konfiguracji,
który następnie kopiujemy do lekkiego obrazu runtime.

Użycie:
    python scripts/export_onnx.py <output_dir>
"""
from __future__ import annotations

import os
import sys

from optimum.exporters.onnx import main_export


def main() -> None:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "/export"
    model_name = os.getenv(
        "EMBED_MODEL_NAME",
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    )

    print(f"[export] Eksport {model_name} -> {out_dir} (task=feature-extraction)")
    main_export(
        model_name_or_path=model_name,
        output=out_dir,
        task="feature-extraction",
        opset=17,
        # Dynamiczne osie (batch, sekwencja) są ustawiane automatycznie
        # przez optimum dla tego zadania — model przyjmuje zmienny batch.
    )

    onnx_path = os.path.join(out_dir, "model.onnx")
    if not os.path.isfile(onnx_path):
        raise SystemExit(f"[export] BŁĄD: nie powstał {onnx_path}")
    size_mb = os.path.getsize(onnx_path) / (1024 * 1024)
    print(f"[export] OK: {onnx_path} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
