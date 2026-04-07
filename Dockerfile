FROM python:3.11-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.6.9 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
COPY mkgrag_rag ./mkgrag_rag
COPY mkgrag_api ./mkgrag_api

RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5').embed(['warmup'])"

EXPOSE 8088
# First request can be slow until fastembed is warm; compose uses the same start_period.
HEALTHCHECK --interval=20s --timeout=5s --start-period=120s --retries=5 \
  CMD curl -sf http://127.0.0.1:8088/health || exit 1
CMD ["uvicorn", "mkgrag_api.main:app", "--host", "0.0.0.0", "--port", "8088"]
