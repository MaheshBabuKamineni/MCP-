"""MCP client that lets a LangGraph ReAct agent (Gemini) use an MCP server's tools."""

import asyncio
import json
import os
import sys

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.prebuilt import create_react_agent
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()  # Reads GOOGLE_API_KEY from the .env file

MODEL = "gemini-3.8-flash"

# Global holder for the MCP session, so tools can reach it
mcp_session: ClientSession | None = None


class CustomEncoder(json.JSONEncoder):
    """Turns LangChain message objects into JSON-friendly dictionaries."""

    def default(self, o):
        if hasattr(o, "content"):
            data = {"type": type(o).__name__, "content": o.text}
            if getattr(o, "tool_calls", None):
                data["tool_calls"] = o.tool_calls
            return data
        return super().default(o)


async def chat_loop(agent) -> None:
    """Read queries and print the agent's answers until the user types 'quit'."""
    print("\nMCP agent ready. Type 'quit' to exit.")
    history = []  # Earlier messages, so follow-up questions make sense

    while True:
        try:
            # input() runs in a thread so it doesn't block the MCP connection
            query = (await asyncio.to_thread(input, "\nQuery: ")).strip()
        except EOFError:
            break

        if query.lower() == "quit":
            break
        if not query:
            continue

        try:
            result = await agent.ainvoke(
                {"messages": history + [("user", query)]},
                config={"recursion_limit": 25},  # Stops endless tool-call loops
            )
        except Exception as error:  # Keep chatting after API or tool errors
            print(f"\nError: {error}")
            continue

        # Print only the messages added by this query, as formatted JSON
        new_messages = result["messages"][len(history):]
        print("\n" + json.dumps(new_messages, cls=CustomEncoder, indent=2, ensure_ascii=False))
        history = result["messages"]


async def run_agent() -> None:
    """Connect to the MCP server, build the agent and start the chat loop."""
    global mcp_session

    if len(sys.argv) != 2:
        sys.exit("Usage: uv run client.py <path_to_server_script>")

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        sys.exit("GOOGLE_API_KEY not found. Add it to your .env file.")

    # Start the server with the same Python that is running this client
    server_params = StdioServerParameters(command=sys.executable, args=[sys.argv[1]])

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            mcp_session = session

            # Convert the server's MCP tools into LangChain tools
            tools = await load_mcp_tools(session)
            print("Loaded tools:", [tool.name for tool in tools])

            llm = ChatGoogleGenerativeAI(model=MODEL, google_api_key=api_key)
            agent = create_react_agent(llm, tools)

            try:
                await chat_loop(agent)
            finally:
                mcp_session = None  # The session closes when this block ends


if __name__ == "__main__":
    asyncio.run(run_agent())
