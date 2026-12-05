"""Shared glue between MCP and Gemini, used by app.py (terminal) and api.py (web)."""
from google.genai import types


def mcp_to_gemini_tools(mcp_tools) -> list[types.Tool]:
    """Turn the MCP server's tool list into Gemini function declarations."""
    return [types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name=t.name,
            description=t.description or "",
            parameters_json_schema=t.input_schema,
        )
        for t in mcp_tools
    ])]
