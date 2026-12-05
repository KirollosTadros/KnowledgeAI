# /// script
# requires-python = ">=3.12"
# dependencies = ["fastmcp==4.2.7", "google-genai==2.19.0", "python-dotenv"]
# ///
"""Orchestrator: MCP server (tools) + Gemini (llm.py).

    uv run app.py                                   # stdio: starts the mcp-rag Docker image
    uv run app.py --http http://localhost:8000/mcp  # remote MCP server (local test or Azure)
"""
import argparse
import asyncio

from dotenv import load_dotenv
from fastmcp import Client

load_dotenv()

from app.llm import llm  # noqa: E402  (needs .env loaded first)
from bridge import mcp_to_gemini_tools  # noqa: E402
from client import make_transport  # noqa: E402


async def main() -> None:
    parser = argparse.ArgumentParser(description="RAG chat over MCP tools")
    parser.add_argument("--http", metavar="URL", help="remote MCP server URL, e.g. http://localhost:8000/mcp")
    parser.add_argument("--token", help="bearer token for a remote server with auth")
    args = parser.parse_args()

    async with Client(make_transport(args.http), auth=args.token, timeout=60) as mcp:
        mcp_tools = await mcp.list_tools()
        print("MCP tools: " + ", ".join(t.name for t in mcp_tools))

        async def call_tool(name: str, arguments: dict):
            result = await mcp.call_tool(name, arguments)
            return result.data if result.data is not None else [c.model_dump() for c in result.content]

        bot = llm(tools=mcp_to_gemini_tools(mcp_tools), call_tool=call_tool)

        print("Ask a question (empty line to quit).")
        while True:
            question = (await asyncio.to_thread(input, "\nyou> ")).strip()
            if not question:
                break
            answer = await bot.chat(question)
            print(f"\nbot> {answer}")


if __name__ == "__main__":
    asyncio.run(main())
