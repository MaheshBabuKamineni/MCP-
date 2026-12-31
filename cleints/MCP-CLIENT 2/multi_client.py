"""LangChain MCP client that connects to every server listed in config.json."""

import asyncio
import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

load_dotenv()  # Reads GOOGLE_API_KEY from the .env file

MODEL = "gemini-3.8-flash"
DEFAULT_CONFIG = Path(__file__).with_name("config.json")


def load_config(path: Path) -> dict:
    """Read the servers from the config file."""
    try:
        servers = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
    except FileNotFoundError:
        sys.exit(f"Config file not found: {path}")
    except (json.JSONDecodeError, KeyError) as error:
        sys.exit(f"Invalid config file {path}: {error!r}")

    # "stdio" is assumed when a server doesn't say which transport it uses
    return {name: {"transport": "stdio", **server} for name, server in servers.items()}


async def connect_servers(servers: dict, stack: AsyncExitStack) -> list:
    """Open one session per server and return all of their tools.

    The sessions stay open until the stack closes, so each server is started
    once and keeps its state (for example, files in the Docker container).
    """
    client = MultiServerMCPClient(servers)
    all_tools = []

    for name in servers:
        server_stack = AsyncExitStack()
        try:
            session = await server_stack.enter_async_context(client.session(name))
            tools = await load_mcp_tools(session)
        except Exception as error:  # One broken server shouldn't stop the others
            print(f"[{name}] failed to connect: {error}")
            await server_stack.aclose()
            continue

        await stack.enter_async_context(server_stack)  # Close it on exit
        for tool in tools:
            tool.handle_tool_error = True  # Let the model see tool errors
        all_tools.extend(tools)
        print(f"[{name}] tools: {[tool.name for tool in tools]}")

    return all_tools


async def chat_loop(agent) -> None:
    """Read queries and print the agent's answers until the user types 'quit'."""
    print("\nMCP agent ready. Type 'quit' to exit.")
    history = []  # Earlier messages, so follow-up questions make sense

    while True:
        try:
            # input() runs in a thread so it doesn't block the MCP connections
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
        except Exception as error:  # Keep chatting after API errors
            print(f"\nError: {error}")
            continue

        # Show the tool calls made for this query, then the final answer
        for message in result["messages"][len(history):]:
            for call in getattr(message, "tool_calls", None) or []:
                print(f"\n[tool call] {call['name']} {call['args']}")
        print("\n" + result["messages"][-1].text)
        history = result["messages"]


async def main() -> None:
    """Load the config, connect to the servers and start the chat loop."""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        sys.exit("GOOGLE_API_KEY not found. Add it to your .env file.")

    config_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CONFIG
    servers = load_config(config_path)

    async with AsyncExitStack() as stack:
        tools = await connect_servers(servers, stack)
        if not tools:
            sys.exit("No tools loaded. Check the servers in your config file.")

        llm = ChatGoogleGenerativeAI(model=MODEL, google_api_key=api_key)
        await chat_loop(create_agent(llm, tools))


if __name__ == "__main__":
    asyncio.run(main())
