# syntax=docker/dockerfile:1

# ──────────────────────────────────────────────────────────────────────────
# STAGE 1: builder — eksport modelu do ONNX.
# Tu (i TYLKO tu) ląduje PyTorch + optimum. Nic z tego nie trafia do runtime.
# ──────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    HF_HUB_DISABLE_TELEMETRY=1

WORKDIR /build

# PyTorch CPU-only (bez CUDA) z dedykowanego indeksu — mniejszy i szybszy.
# 2.2.2: klasyczny eksporter ONNX (TorchScript), bez zależności dynamo
# (onnxscript/onnx_ir). torchvision 0.17.2 to ABI-zgodna para dla torch 2.2.2
# — bez dokładnego dopasowania transformers wywala "torchvision::nms".
RUN pip install --index-url https://download.pytorch.org/whl/cpu \
    torch==2.2.2 torchvision==0.17.2

COPY requirements-build.txt .
RUN pip install -r requirements-build.txt

COPY scripts/export_onnx.py scripts/export_onnx.py

# Nazwa modelu sterowalna z build-arg (domyślnie MiniLM multilingual).
ARG EMBED_MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
ENV EMBED_MODEL_NAME=${EMBED_MODEL_NAME}

# Eksport -> /export (model.onnx + tokenizer + config).
RUN python scripts/export_onnx.py /export

# ──────────────────────────────────────────────────────────────────────────
# STAGE 2: runtime — lekki obraz, BEZ PyTorcha.
# Tylko onnxruntime + transformers (tokenizer) + numpy.
# ──────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    EMBED_MODEL_DIR=/app/model

WORKDIR /app

# curl do healthchecku z docker-compose.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

# Wbudowanie wyeksportowanego modelu (z builder stage) w obraz.
COPY --from=builder /export /app/model

COPY app /app/app

# Bez-rootowy użytkownik.
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=40s --retries=5 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
