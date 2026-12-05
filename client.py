# /// script
# requires-python = ">=3.12"
# dependencies = ["fastmcp==4.2.7"]
# ///
"""Client for the mcp-rag server.

    uv run client.py                                  # local: starts the Docker image over stdio
    uv run client.py --http http://localhost:8000/mcp # remote: Streamable HTTP (local test or Azure)
    uv run client.py "is water damage covered?"       # one question, then exit
"""
import argparse
import asyncio

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

IMAGE = "mcp-rag"
CHROMA_VOLUME = "mcp-rag-chroma:/app/chroma"


def make_transport(http_url: str | None):
    if http_url:
        return http_url  # a URL string -> Streamable HTTP transport
    return StdioTransport(
        command="docker",
        args=["run", "--rm", "-i", "-v", CHROMA_VOLUME, IMAGE],
    )


async def ask(client: Client, query: str, k: int) -> None:
    result = await client.call_tool("search_docs", {"query": query, "k": k})
    hits = result.data or []
    if not hits:
        print("  (no results)")
    for i, hit in enumerate(hits, 1):
        print(f"\n[{i}] {hit['source']}  distance={hit['distance']}")
        print(f"    {hit['text'][:300]}")


async def main() -> None:
    parser = argparse.ArgumentParser(description="mcp-rag client")
    parser.add_argument("query", nargs="?", help="question to search; omit for interactive mode")
    parser.add_argument("--http", metavar="URL", help="remote server URL, e.g. http://localhost:8000/mcp")
    parser.add_argument("--token", help="bearer token for a remote server with auth (e.g. on Azure)")
    parser.add_argument("-k", type=int, default=3, help="number of chunks to return")
    args = parser.parse_args()

    client = Client(make_transport(args.http), auth=args.token, timeout=60)

    async with client:
        tools = await client.list_tools()
        print("Connected. Tools: " + ", ".join(t.name for t in tools))

        if args.query:
            await ask(client, args.query, args.k)
            return

        print("Type a question (empty line to quit).")
        while True:
            query = (await asyncio.to_thread(input, "\n> ")).strip()
            if not query:
                break
            await ask(client, query, args.k)


if __name__ == "__main__":
    asyncio.run(main())
