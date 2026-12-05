# MCP RAG server: FastMCP + ChromaDB with built-in ONNX all-MiniLM-L6-v2 (no torch)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Wheels are kept in a BuildKit cache between builds, so rebuilds don't re-download them
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# Non-root user (required by many hosts, good practice everywhere)
RUN useradd --create-home mcp && mkdir -p /app/chroma && chown -R mcp:mcp /app
USER mcp

# Bake the ONNX embedding model (~80 MB) into the image: fast first call, works offline
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as E; E()(['warmup'])"

COPY --chown=mcp:mcp app/ ./app/
COPY --chown=mcp:mcp data/ ./data/

# MCP_TRANSPORT=stdio -> a local client (Claude Desktop / Claude Code) starts the container
# MCP_TRANSPORT=http  -> remote server over Streamable HTTP (Azure Container Apps, App Service, ...)
ENV MCP_TRANSPORT=stdio \
    ANONYMIZED_TELEMETRY=False \
    HOST=0.0.0.0 \
    PORT=8000 \
    CHROMA_PATH=/app/chroma \
    DATA_DIR=/app/data

EXPOSE 8000

CMD ["python", "-m", "app.server"]
