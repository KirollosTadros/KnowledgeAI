"""MCP RAG server.

Transport is picked by MCP_TRANSPORT:
  stdio -> local MCP (client starts the process / container)
  http  -> remote MCP over Streamable HTTP at http://HOST:PORT/mcp
"""
import base64
import os
from pathlib import Path
from typing import Literal

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.chunking import chunk_document

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma")
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))

embed = DefaultEmbeddingFunction()  # all-MiniLM-L6-v2 via ONNX: 384-dim, normalized
client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection("docs", metadata={"hnsw:space": "cosine"})

mcp = FastMCP("mcp-rag")


SUPPORTED = (".pdf", ".md", ".txt")


def index_document(filename: str, data: bytes, uploaded_by: str = "system", strategy: str = "auto") -> dict:
    """Chunk, embed and store one document. Re-uploading the same filename replaces it."""
    chunks, used = chunk_document(filename, data, strategy)
    if not chunks:
        return {"filename": filename, "chunks": 0, "strategy": used}
    texts = [c.text for c in chunks]
    collection.delete(where={"source": filename})
    collection.upsert(
        ids=[f"{filename}-{i}" for i in range(len(chunks))],
        documents=texts,
        embeddings=embed(texts),
        metadatas=[{"source": filename, "chunk": i, "uploaded_by": uploaded_by, "strategy": used, **c.meta}
                   for i, c in enumerate(chunks)],
    )
    return {"filename": filename, "chunks": len(chunks), "strategy": used}


def ingest() -> None:
    for path in DATA_DIR.iterdir():
        if path.suffix.lower() in SUPPORTED:
            index_document(path.name, path.read_bytes())


@mcp.tool
def ingest_document(filename: str, content_base64: str, uploaded_by: str = "unknown",
                    strategy: Literal["auto", "fixed", "section"] = "auto") -> dict:
    """Add a document (.pdf, .md or .txt, base64-encoded) to the knowledge base.

    strategy: "fixed" = equal-size word windows, "section" = split at headings / PDF bookmarks,
    "auto" = section for .md and structured PDFs, fixed otherwise.
    """
    if not filename.lower().endswith(SUPPORTED):
        raise ValueError(f"Unsupported file type. Use one of: {', '.join(SUPPORTED)}")
    result = index_document(filename, base64.b64decode(content_base64), uploaded_by, strategy)
    if result["chunks"] == 0:
        raise ValueError("No text found in the document (scanned PDFs without text are not supported).")
    return result


@mcp.tool
def list_documents() -> list[dict]:
    """List every document in the knowledge base with its chunk count, uploader and chunking strategy."""
    docs: dict[str, dict] = {}
    for meta in collection.get(include=["metadatas"])["metadatas"]:
        d = docs.setdefault(meta["source"], {"filename": meta["source"], "chunks": 0,
                                             "uploaded_by": meta.get("uploaded_by", "system"),
                                             "strategy": meta.get("strategy", "fixed")})
        d["chunks"] += 1
    return sorted(docs.values(), key=lambda d: d["filename"])


@mcp.tool
def search_docs(query: str, k: int = 3) -> list[dict]:
    """Search the knowledge base. Returns the most relevant chunks with source file, section and pages."""
    res = collection.query(query_embeddings=embed([query]), n_results=k)
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hit = {"text": doc, "source": meta["source"], "distance": round(dist, 4)}
        if "section" in meta:
            hit["section"] = meta["section"]
        if "page_start" in meta:
            pages = meta["page_start"], meta["page_end"]
            hit["pages"] = str(pages[0]) if pages[0] == pages[1] else f"{pages[0]}-{pages[1]}"
        hits.append(hit)
    return hits


@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "healthy"})


if __name__ == "__main__":
    ingest()
    if os.getenv("MCP_TRANSPORT", "stdio") == "http":
        mcp.run(
            transport="http",
            host=os.getenv("HOST", "0.0.0.0"),
            port=int(os.getenv("PORT", "8000")),
            stateless_http=True,  # no sticky sessions needed when scaled to several replicas
        )
    else:
        mcp.run(transport="stdio", show_banner=False)  # stdout is the protocol channel
