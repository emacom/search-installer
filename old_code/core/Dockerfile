# syntax=docker/dockerfile:1
#
# search-core — JEDEN obraz, WIELE RÓL (`gateway` | `embed` | `worker`).
# Wzorzec „one image, many roles" (à la Sentry): rolę wybiera argument
# uruchomienia, obsługiwany przez `entrypoint.sh`:
#
#     docker run search-core gateway
#     docker run search-core embed
#     docker run search-core worker
#
# Dzięki temu wszystkie role jadą pod tym samym tagiem `vX.Y.Z` — nie ma
# ryzyka, że u klienta gateway jest z innej wersji niż worker.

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
# STAGE 2: runtime — wspólny dla wszystkich ról, BEZ PyTorcha.
# Model jest wbudowany w obraz także dla ról, które go nie ładują (gateway,
# worker) — to koszt ~0,5 GB dysku w zamian za jeden artefakt do wydania.
# ──────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    EMBED_MODEL_DIR=/app/model

WORKDIR /app

# curl do healthchecków (definiowane per rola w compose — patrz niżej).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

# Wbudowanie wyeksportowanego modelu (z builder stage) w obraz.
COPY --from=builder /export /app/model

COPY entrypoint.sh /app/entrypoint.sh
COPY app /app/app

RUN chmod +x /app/entrypoint.sh \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# HEALTHCHECK świadomie NIE jest tu definiowany: role `gateway` i `embed`
# wystawiają /health (inny start_period — model ładuje się dłużej), a `worker`
# nie wystawia nic. Sonda należy więc do warstwy uruchomienia (compose/k8s),
# nie do obrazu — inaczej worker byłby wiecznie `unhealthy`.

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gateway"]
