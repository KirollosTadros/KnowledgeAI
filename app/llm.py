import os
from typing import Any, Awaitable, Callable

from google import genai
from google.genai import types

# Async function that runs a tool by name with its arguments and returns the result.
# app.py passes one that forwards the call to the MCP server.
ToolRunner = Callable[[str, dict[str, Any]], Awaitable[Any]]


class llm:

    def __init__(self, tools: list[types.Tool] | None = None, call_tool: ToolRunner | None = None,
                 max_tool_rounds: int = 5, model: str | None = None):
        self.api_key = os.getenv("GEMINI_API_KEY")
        # Retry automatically when Gemini is busy (429 rate limit, 503 high demand), waiting longer each time
        self.client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(
                attempts=4, initial_delay=2, max_delay=20, http_status_codes=[429, 500, 503, 504],
            )),
        )
        self.model = model or os.getenv("DEFAULT_MODEL")
        self.tools = tools or []
        self.call_tool = call_tool
        self.max_tool_rounds = max_tool_rounds

        self.system_instructions = """You are RAG System you shall answer based on documents
            1. You have seach tool to be able to search pdfs attached
            2. You can search for pdfs itself
            3. if the answer is not present don't answer on you own
            4. explain what is in document not just mentioning it
            5. add citation for each questions

        """
        self.session = self._new_session()

    def _new_session(self, history: list[types.Content] | None = None):
        return self.client.aio.chats.create(
            model=self.model,
            history=history or [],
            config=types.GenerateContentConfig(
                system_instruction=self.system_instructions,
                temperature=0,
                tools=self.tools,
                # we run the tools ourselves through MCP, so turn off the SDK's auto-calling
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )

    def set_model(self, model: str) -> None:
        """Switch model mid-conversation; the new model continues with the same chat history."""
        if model and model != self.model:
            history = self.session.get_history()
            self.model = model
            self.session = self._new_session(history)

    async def chat(self, text: str) -> str:
        response = await self.session.send_message(text)

        for _ in range(self.max_tool_rounds):
            calls = response.function_calls
            if not calls or self.call_tool is None:
                break

            results = []
            for call in calls:
                args = dict(call.args or {})
                print(f"  [tool] {call.name}({args})")
                try:
                    output = await self.call_tool(call.name, args)
                    results.append(types.Part.from_function_response(name=call.name, response={"result": output}))
                except Exception as e:
                    results.append(types.Part.from_function_response(name=call.name, response={"error": str(e)}))

            response = await self.session.send_message(results)

        return response.text or ""
