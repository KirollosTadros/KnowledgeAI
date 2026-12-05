# /// script
# requires-python = ">=3.12"
# dependencies = ["fastmcp==4.2.7", "google-genai==2.19.0", "python-dotenv",
#                 "fastapi==0.165.2", "uvicorn==0.55.0", "python-multipart==0.0.34"]
# ///
"""HTTP API for the React pages. Browsers can't speak MCP over stdio, so this sits in between.

    uv run api.py                                   # MCP server started over stdio (Docker)
    uv run api.py --http http://localhost:8000/mcp  # or a remote MCP server

Endpoints:
    GET  /api/documents   list indexed documents         (Ingest page)
    POST /api/ingest      upload a file                  (Ingest page)
    POST /api/ask         ask a question in a session    (Ask page)
"""
import argparse
import base64
import os
from contextlib import asynccontextmanager
from typing import Literal

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastmcp import Client
from google import genai
from google.genai import errors as genai_errors
from pydantic import BaseModel, Field

load_dotenv()

from app.llm import llm  # noqa: E402  (needs .env loaded first)
from bridge import mcp_to_gemini_tools  # noqa: E402
from client import make_transport  # noqa: E402

# Tools the Q&A assistant may use. ingest_document is left out on purpose:
# people asking questions must not be able to change the knowledge base.
QA_TOOLS = {"search_docs", "list_documents"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-flash-latest")
# Model names containing these words can't hold a text chat with tools (speech, images, robots...)
NOT_CHAT_MODELS = ("tts", "image", "banana", "transcribe", "robotics", "computer-use", "customtools", "omni")

state: dict = {}  # holds the MCP client and the Q&A sessions while the API runs


class Session:
    """One chat per employee tab: its own Gemini conversation and the sources of the last answer."""

    def __init__(self, mcp: Client, tools):
        self.sources: list[str] = []

        async def call_tool(name: str, arguments: dict):
            if name not in QA_TOOLS:
                raise ValueError(f"Tool {name} is not allowed here")
            result = await mcp.call_tool(name, arguments)
            if name == "search_docs":
                for hit in result.data or []:
                    label = hit["source"] + (f" (p. {hit['pages']})" if "pages" in hit else "")
                    if label not in self.sources:
                        self.sources.append(label)
            return result.data

        self.bot = llm(tools=tools, call_tool=call_tool)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with Client(make_transport(os.getenv("MCP_URL")), auth=os.getenv("MCP_TOKEN"), timeout=120) as mcp:
        mcp_tools = [t for t in await mcp.list_tools() if t.name in QA_TOOLS]
        state.update(mcp=mcp, qa_tools=mcp_to_gemini_tools(mcp_tools), sessions={})
        yield


api = FastAPI(title="mcp-rag API", lifespan=lifespan)


def load_models() -> list[str]:
    """Ask Google once which Gemini chat models this API key can use; cache the answer."""
    if "models" not in state:
        try:
            client = genai.Client()  # keep a reference: the list is fetched page by page while we loop
            names = [
                m.name.removeprefix("models/")
                for m in client.models.list()
                if "generateContent" in (m.supported_actions or [])
                and m.name.startswith("models/gemini")
                and not any(word in m.name for word in NOT_CHAT_MODELS)
            ]
        except Exception:
            return [DEFAULT_MODEL]  # no network / bad key: offer the default only, don't cache the failure
        # default first, then newest-looking names first
        state["models"] = [DEFAULT_MODEL] + sorted((n for n in names if n != DEFAULT_MODEL), reverse=True)
    return state["models"]


@api.get("/api/models")
async def models():
    return {"models": load_models(), "default": DEFAULT_MODEL}


@api.get("/api/documents")
async def documents():
    result = await state["mcp"].call_tool("list_documents", {})
    return result.data


@api.post("/api/ingest")
async def ingest(file: UploadFile = File(...), uploaded_by: str = Form("unknown"),
                 strategy: Literal["auto", "fixed", "section"] = Form("auto")):
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is larger than 20 MB")
    result = await state["mcp"].call_tool(
        "ingest_document",
        {"filename": file.filename, "content_base64": base64.b64encode(data).decode(), "uploaded_by": uploaded_by,
         "strategy": strategy},
        raise_on_error=False,
    )
    if result.is_error:
        raise HTTPException(400, result.content[0].text if result.content else "Ingestion failed")
    return result.data


class AskRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=2000)
    model: str | None = None  # None = keep the session's current model (DEFAULT_MODEL at the start)


@api.post("/api/ask")
async def ask(req: AskRequest):
    sessions: dict[str, Session] = state["sessions"]
    if req.session_id not in sessions:
        sessions[req.session_id] = Session(state["mcp"], state["qa_tools"])
    session = sessions[req.session_id]

    previous_model = session.bot.model
    if req.model:
        if req.model not in load_models():
            raise HTTPException(400, f"Unknown model: {req.model}")
        session.bot.set_model(req.model)

    session.sources = []
    try:
        answer = await session.bot.chat(req.question)
    except genai_errors.APIError as e:
        failed = session.bot.model
        session.bot.set_model(previous_model)  # don't leave the conversation on a model that failed
        if e.code in (429, 503):
            raise HTTPException(503, f"{failed} is busy right now. Try again or pick another model.")
        if e.code == 404 and failed != DEFAULT_MODEL:
            if failed in state.get("models", []):
                state["models"].remove(failed)  # listed by Google but not usable with this key
            raise HTTPException(400, f"{failed} is not available for this API key. Pick another model.")
        raise HTTPException(502, f"{failed} returned an error ({e.code}).")
    return {"answer": answer, "sources": session.sources, "model": session.bot.model}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HTTP API for the React pages")
    parser.add_argument("--http", metavar="URL", help="remote MCP server URL, e.g. http://localhost:8000/mcp")
    parser.add_argument("--token", help="bearer token for a remote MCP server with auth")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.http:
        os.environ["MCP_URL"] = args.http
    if args.token:
        os.environ["MCP_TOKEN"] = args.token
    uvicorn.run(api, host="127.0.0.1", port=args.port)
