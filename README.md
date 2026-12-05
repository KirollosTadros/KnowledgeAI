# KnowledgeAI

A company knowledge base built on the **Model Context Protocol (MCP)**. Some employees upload documents
(PDF, Markdown, text); others ask questions in a chat and get answers grounded in those documents, with
the file, section and page cited.

The retrieval layer is an **MCP server**, so the same tools can be used by this project's web app, by a
terminal chat, or directly by any MCP client such as Claude Code or Claude Desktop, locally over stdio or
remotely over HTTP.

- **Two web pages:** *Upload documents* for the people who add knowledge, *Ask* for everyone else.
- **Two chunking strategies:** section-based (headings / PDF bookmarks) or fixed size, chosen per upload.
- **Page-level citations** for PDFs, e.g. `handbook.pdf (p. 16-17)`.
- **Model switching** in the chat: if a Gemini model is busy, pick another and the conversation continues.
- **No PyTorch:** embeddings run on ONNX, so the server image is ~0.8 GB instead of ~6 GB.

---

## Architecture

```
┌──────────────────────┐        ┌───────────────────────────┐        ┌──────────────────────────────┐
│  React web app       │  /api  │  api.py (FastAPI)         │  MCP   │  MCP server (Docker)         │
│  web/  :5173         │───────►│  :8001                    │───────►│  app/server.py  (FastMCP)    │
│  · Ask page          │        │  · /api/ask ──► llm.py ───┤ stdio  │  · ingest_document           │
│  · Upload page       │        │  · /api/ingest            │  or    │  · list_documents            │
└──────────────────────┘        │  · /api/documents         │  HTTP  │  · search_docs               │
                                │  · /api/models            │        │        │                     │
                                └─────────────┬─────────────┘        │        ▼                     │
                                              │                      │  app/chunking.py             │
                                              ▼                      │  ChromaDB + MiniLM (ONNX)    │
                                     Google Gemini API               └──────────────────────────────┘
```

**Asking a question**

1. The Ask page sends the question to `POST /api/ask` with a session id (one conversation per browser tab).
2. `api.py` passes it to `llm.py`, a Gemini chat that has the MCP tools `search_docs` and `list_documents`.
3. Gemini decides to call `search_docs`; `llm.py` forwards the call to the MCP server.
4. The server embeds the query, finds the closest chunks in ChromaDB and returns them with source, section and pages.
5. Gemini answers from those chunks and cites them. The API returns the answer, the sources searched and the model used.

**Uploading a document**

1. The Upload page sends the file and the chosen chunking strategy to `POST /api/ingest`.
2. `api.py` calls the MCP tool `ingest_document` (the file travels base64-encoded).
3. The server extracts the text, chunks it, embeds every chunk and stores it in ChromaDB with its metadata.
   Uploading a file with the same name replaces the previous version.

**Security boundary:** the Q&A model only gets `search_docs` and `list_documents`. `ingest_document` is
called only by the upload endpoint, so nothing typed into the chat can change the knowledge base.

---

## Tech stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | React 19, Vite 8, plain CSS | Two small pages, no router or UI library needed |
| API | FastAPI, Uvicorn, Pydantic | Browsers can't speak MCP over stdio, so a thin HTTP layer sits in between |
| LLM | Google Gemini (`google-genai`) with function calling | Model chosen per conversation; retries on 429/503 |
| Tool protocol | MCP via **FastMCP 4** | One server for the web app, the terminal and any MCP client |
| Vector store | ChromaDB (persistent, cosine distance) | Simple embedded database, stored in a Docker volume |
| Embeddings | `all-MiniLM-L6-v2` via ChromaDB's ONNX runtime | Same model as sentence-transformers, without the multi-GB PyTorch install |
| PDF parsing | pypdf | Page text and bookmarks (table of contents) |
| Packaging | Docker (server), `uv` scripts (Python clients), npm (web) | Server is identical locally and in the cloud |

### Why ONNX instead of sentence-transformers

`sentence-transformers` needs PyTorch, which on Linux pulls the CUDA build: several GB of downloads and a
~6 GB image. ChromaDB ships the same `all-MiniLM-L6-v2` weights in ONNX format and runs them with
`onnxruntime`. The vectors are practically identical (384 dimensions, normalized), the image is ~0.8 GB and
the first build takes minutes. The model is downloaded during the build, so the server works offline.

### Chunking strategies (`app/chunking.py`)

| Strategy | PDF | Markdown | Text |
|---|---|---|---|
| **Fixed** | 200-word windows with 50 words overlap, cut per page so every chunk knows its page | 200-word windows | 200-word windows |
| **Section** | Split at the PDF **bookmarks**; if there are none, at numbered headings (`1.2 Scope`, `Chapter 3`) | Split at `#` headings | No structure → fixed |
| **Auto** (default) | Section if structure is found, otherwise fixed | Section | Fixed |

- Long sections are split again into 200-word windows; the section heading is kept on every piece and
  embedded with it, so questions using the heading's words still match.
- Headings with no text of their own (a chapter title directly followed by its first sub-section) are skipped.
- If *section* finds no structure it falls back to *fixed* and says so in the response and in the UI.
- 200 words ≈ MiniLM's 256-token input limit. Lower `CHUNK_SIZE` if your text is token-dense.

---

## Project structure

```
KnowledgeAI/
├── app/                    MCP server package (copied into the Docker image)
│   ├── server.py           FastMCP server: tools, startup ingest, /health, stdio/HTTP switch
│   ├── chunking.py         fixed and section-based chunking, PDF bookmarks, page numbers
│   └── llm.py              Gemini chat with tools: tool-calling loop, retries, model switching
├── api.py                  FastAPI bridge for the web app (sessions, uploads, model list)
├── app.py                  terminal chat: Gemini + MCP tools
├── client.py               minimal MCP client: search without an LLM
├── bridge.py               converts MCP tool definitions to Gemini function declarations
├── web/                    React app
│   ├── src/App.jsx         picks the page from the URL hash (#/ask, #/ingest)
│   ├── src/api.js          all fetch calls to the API
│   ├── src/pages/AskPage.jsx
│   ├── src/pages/IngestPage.jsx
│   └── vite.config.js      dev server; proxies /api to :8001
├── data/                   documents indexed automatically when the server starts
├── samples/                test material (not auto-indexed)
│   ├── aurora_employee_handbook_2026.pdf   76-page fictional handbook with bookmarks
│   └── make_handbook.py                    script that generates it
├── Dockerfile              MCP server image
├── requirements.txt        server dependencies
└── .env.example            configuration template
```

---

## Setup

### Prerequisites

| Tool | Version | Used for |
|---|---|---|
| Docker | with BuildKit (default in recent versions) | MCP server |
| [uv](https://docs.astral.sh/uv/) | any recent | runs the Python clients; installs Python 3.12 and their packages automatically |
| Node.js | 20 or newer | React app |
| Gemini API key | free at [Google AI Studio](https://aistudio.google.com/apikey) | the chat model |

Your system Python version doesn't matter: `api.py`, `app.py` and `client.py` declare their own Python
version and dependencies at the top of the file, and `uv run` provides them.

### 1. Clone and configure

```bash
git clone https://github.com/KirollosTadros/KnowledgeAI.git
cd KnowledgeAI
cp .env.example .env        # then put your key in GEMINI_API_KEY
```

### 2. Build the MCP server image

```bash
docker build -t mcp-rag .
```

Rebuild after changing anything in `app/` or `data/`. Pip downloads are cached between builds.

### 3. Install the web app

```bash
cd web && npm install && cd ..
```

---

## Running

Two terminals:

```bash
# Terminal 1 - API (starts the MCP server container over stdio by itself)
uv run api.py
# wait for: Uvicorn running on http://127.0.0.1:8001

# Terminal 2 - web app
cd web && npm run dev
```

Open:

- **Ask:** http://localhost:5173/#/ask
- **Upload documents:** http://localhost:5173/#/ingest

Stop both with `Ctrl+C`.

### Other ways to use it

| Command | What it does |
|---|---|
| `uv run app.py` | Chat in the terminal (Gemini + MCP tools) |
| `uv run client.py "annual leave"` | Search only, prints the matching chunks; no LLM, no API key needed |
| `uv run client.py` | Interactive search |
| `uv run api.py --http http://localhost:8000/mcp` | Use an MCP server already running in HTTP mode |

### Use the MCP server from Claude Code or Claude Desktop

```bash
claude mcp add knowledge-ai -- docker run --rm -i -v mcp-rag-chroma:/app/chroma mcp-rag
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "knowledge-ai": {
      "command": "docker",
      "args": ["run", "--rm", "-i", "-v", "mcp-rag-chroma:/app/chroma", "mcp-rag"]
    }
  }
}
```

The `mcp-rag-chroma` volume is shared, so Claude sees the documents uploaded through the web app.

---

## Using the app

### Upload page

1. Enter your name (stored as the uploader).
2. Choose a chunking strategy (*Auto* is fine for most files).
3. Pick a `.pdf`, `.md` or `.txt` file (max 20 MB) and click **Upload**.

The table shows every indexed document with its chunk count, strategy and uploader. Scanned PDFs without
a text layer are rejected, since there is no text to index.

### Ask page

- Ask in plain language; follow-up questions keep the context ("and sick leave?").
- Each answer shows the sources searched (with PDF pages) and the model that answered.
- The dropdown switches the Gemini model. Use it when a model reports it is busy. Models that turn out
  to be unavailable for your key are removed from the list automatically.
- **New chat** starts a fresh conversation.

### Try it with the sample handbook

Upload `samples/aurora_employee_handbook_2026.pdf` (76 pages, fictional) and ask:

| Question | Expected answer | Page |
|---|---|---|
| How many annual leave days do I get after 5 years? | 28 days (26 normally, 30 after 10 years) | 4 |
| What is the overtime rate on Sundays? | 200% | 3 |
| What is the hotel limit in Paris? | €220 per night | 6 |
| Who manages the Hamburg site? | Karim Lindberg | 11 |
| How do I fix error WMS-1026? | Connect to the office network once to renew the device certificate | 20 |
| What does HVO mean? | Hydrotreated vegetable oil, up to 90% less CO2 | 76 |
| What is the CEO's phone number? | Not in the document; the assistant should say so | - |

Upload it once with *Section-based* and once with *Fixed size* to compare: 554 vs 203 chunks.

---

## Configuration

`.env` (read by `api.py` and `app.py`):

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | yes | Google AI Studio key |
| `DEFAULT_MODEL` | yes | Default Gemini model, e.g. `gemini-3.5-flash-lite` |

MCP server container (set with `docker run -e`):

| Variable | Default | Description |
|---|---|---|
| `MCP_TRANSPORT` | `stdio` | `stdio` for local clients, `http` for a network server |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | HTTP bind address |
| `CHROMA_PATH` | `/app/chroma` | Vector store location (mount a volume here) |
| `DATA_DIR` | `/app/data` | Folder indexed at startup |
| `ANONYMIZED_TELEMETRY` | `False` | ChromaDB telemetry; off, which also speeds up startup |

Chunk size and overlap are `CHUNK_SIZE` and `OVERLAP` in `app/chunking.py`.

---

## API reference (`api.py`, port 8001)

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/documents` | - | `[{filename, chunks, uploaded_by, strategy}]` |
| `POST` | `/api/ingest` | multipart: `file`, `uploaded_by`, `strategy` (`auto`/`fixed`/`section`) | `{filename, chunks, strategy}` |
| `GET` | `/api/models` | - | `{models: [...], default}` |
| `POST` | `/api/ask` | `{session_id, question, model?}` | `{answer, sources, model}` |

Errors: `400` invalid input, unknown or unavailable model, unsupported file; `413` file over 20 MB;
`422` validation error; `502` model error; `503` model busy. Interactive docs: http://localhost:8001/docs

## MCP tools (`app/server.py`)

| Tool | Arguments | Returns |
|---|---|---|
| `search_docs` | `query`, `k=3` | `[{text, source, distance, section?, pages?}]` |
| `list_documents` | - | `[{filename, chunks, uploaded_by, strategy}]` |
| `ingest_document` | `filename`, `content_base64`, `uploaded_by`, `strategy` | `{filename, chunks, strategy}` |

In HTTP mode the endpoint is `/mcp` and a health check is served at `/health`.

---

## Deploying the MCP server remotely (e.g. Azure)

The same image runs as a network server:

```bash
docker run --rm -e MCP_TRANSPORT=http -p 8000:8000 -v mcp-rag-chroma:/app/chroma mcp-rag
# MCP endpoint: http://localhost:8000/mcp     health: http://localhost:8000/health
uv run api.py --http http://localhost:8000/mcp
```

For **Azure Container Apps**: push the image to Azure Container Registry, create a container app with
`MCP_TRANSPORT=http`, target port `8000` and a health probe on `/health`, and mount an Azure Files share at
`/app/chroma` so the index survives restarts. The server runs in stateless HTTP mode, so it doesn't need
sticky sessions.

**Before exposing it publicly, add authentication** (FastMCP's `auth=` option, e.g. Microsoft Entra ID).
`api.py` and `client.py` already accept a bearer token with `--token`.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `address already in use` on 8001 or 5173 | An old instance is running: `ss -ltnp \| grep -E ":(8001\|5173)"`, then `kill <pid>` |
| "*model* is busy right now" | Pick another model in the dropdown, or set a different `DEFAULT_MODEL` |
| "not available for this API key" | Google lists some models your key can't use; it's removed from the list automatically |
| Changes in `app/` have no effect | Rebuild the image: `docker build -t mcp-rag .`, then restart `api.py` |
| Start over with an empty knowledge base | `docker volume rm mcp-rag-chroma` |
| PDF upload says "No text found" | It's a scanned image PDF; run OCR on it first |

---

## Limitations and next steps

- No user authentication: anyone who can open the web app can upload. Add login and roles before real use.
- Conversations live in memory in `api.py` and are lost when it restarts.
- Answers are shown as plain text; Markdown rendering would improve formatting.
- Scanned PDFs need OCR, which isn't included.
- MiniLM is an English model; multilingual documents would need a different embedding model.
