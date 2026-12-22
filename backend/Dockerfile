FROM python:3.12-slim

WORKDIR /app

# curl is for the Compose health check; Playwright's bundled Node driver needs
# libatomic1. Every pinned Python package has a wheel.
RUN apt-get update && apt-get install -y --no-install-recommends curl libatomic1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-lite.txt .
# LITE=1 builds the lite profile image (RL-01): requirements-lite.txt is the
# same list minus torch/sentence-transformers (~1.8 GB smaller); the
# embedding service falls back to the deterministic hash embedder.
ARG LITE=0
# TORCH_CPU=1 takes torch from PyTorch's CPU index, without the CUDA libraries.
# The default keeps EMBEDDING_DEVICE=cuda working.
ARG TORCH_CPU=0
RUN if [ "$LITE" = "1" ]; then REQ=requirements-lite.txt; else REQ=requirements.txt; fi \
    && if [ "$TORCH_CPU" = "1" ] && [ "$LITE" != "1" ]; then \
         pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu; \
       fi \
    && pip install --no-cache-dir -r "$REQ"

# No browser here: pages are rendered by the browserless service over CDP.

COPY . .

ENV PYTHONPATH=/app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8000
# Migrations first (#126; AUTO_MIGRATE=false skips), then the API.
CMD ["sh", "-c", "python -m app.migrate && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
