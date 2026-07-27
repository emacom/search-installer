"""Embedder oparty wyłącznie o ONNX Runtime.

Jeden silnik inference dla obu ścieżek (`/embed/query` i `/embed/batch`).
PyTorch NIE jest tu importowany — w runtime mamy tylko:
  - onnxruntime  (inference)
  - transformers (sam tokenizer, bez backendu torch/tf)
  - numpy        (mean pooling + normalizacja L2)

Pooling i normalizacja są odtworzone ręcznie, ale identycznie dla zapytań
i katalogu — to gwarantuje spójność wektorów (ten sam serwis liczy oba).
"""
from __future__ import annotations

import os
from typing import Sequence

import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

from ..config import settings


class Embedder:
    """Ładuje model raz i liczy znormalizowane wektory zdań."""

    def __init__(self) -> None:
        self._tokenizer = None
        self._session: ort.InferenceSession | None = None
        self._input_names: set[str] = set()
        self.dim: int = settings.embed_dim
        self.ready: bool = False

    def load(self) -> None:
        """Wczytanie tokenizera i sesji ONNX. Wołane raz przy starcie."""
        model_dir = settings.embed_model_dir
        onnx_path = os.path.join(model_dir, "model.onnx")
        if not os.path.isfile(onnx_path):
            raise FileNotFoundError(
                f"Nie znaleziono modelu ONNX: {onnx_path}. "
                f"Czy obraz został zbudowany ze stage'em eksportu?"
            )

        self._tokenizer = AutoTokenizer.from_pretrained(model_dir)

        sess_options = ort.SessionOptions()
        if settings.embed_onnx_intra_threads > 0:
            sess_options.intra_op_num_threads = settings.embed_onnx_intra_threads
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        self._session = ort.InferenceSession(
            onnx_path,
            sess_options=sess_options,
            providers=["CPUExecutionProvider"],
        )
        self._input_names = {i.name for i in self._session.get_inputs()}
        self.ready = True

        # Warm-up: pierwszy inference inicjalizuje bufory ORT — robimy go
        # tu, żeby pierwsze realne zapytanie nie płaciło tego narzutu.
        self.encode(["rozgrzewka"])

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """Zamienia listę tekstów na macierz wektorów (N, dim), L2-znormalizowanych."""
        if self._session is None or self._tokenizer is None:
            raise RuntimeError("Model nie został załadowany (wywołaj load()).")
        if not texts:
            return np.empty((0, self.dim), dtype=np.float32)

        encoded = self._tokenizer(
            list(texts),
            padding=True,
            truncation=True,
            max_length=settings.embed_max_seq_length,
            return_tensors="np",
        )

        # Podajemy tylko te wejścia, których faktycznie oczekuje graf ONNX
        # (np. niektóre eksporty nie mają token_type_ids).
        feed = {
            name: encoded[name].astype(np.int64)
            for name in self._input_names
            if name in encoded
        }

        outputs = self._session.run(None, feed)
        token_embeddings = outputs[0]  # (N, seq, hidden)
        attention_mask = encoded["attention_mask"]  # (N, seq)

        sentence_embeddings = _mean_pool(token_embeddings, attention_mask)
        return _l2_normalize(sentence_embeddings).astype(np.float32)


def _mean_pool(token_embeddings: np.ndarray, attention_mask: np.ndarray) -> np.ndarray:
    """Mean pooling z maską uwagi — standard dla MiniLM/sentence-transformers."""
    mask = attention_mask[..., None].astype(np.float32)  # (N, seq, 1)
    summed = (token_embeddings * mask).sum(axis=1)         # (N, hidden)
    counts = np.clip(mask.sum(axis=1), a_min=1e-9, a_max=None)
    return summed / counts


def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """Normalizacja L2 — wektory jednostkowe (cosine == dot product w Meilisearch)."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.clip(norms, a_min=1e-12, a_max=None)
    return vectors / norms


# Pojedyncza, współdzielona instancja — ładowana w lifespan aplikacji.
embedder = Embedder()
