# MCP Terminal Server and Gemini Client

A small [Model Context Protocol](https://modelcontextprotocol.io) (MCP) project:

- **Server** (`terminal.py`): exposes one tool, `run_command`, which runs a shell command.
- **Client** (`cleints/mcp-client/client.py`): a chat program in which Gemini decides when to call that tool.
- **Claude Desktop**: can use the same server, either directly or through Docker.

> **Warning:** the model runs shell commands without asking you first in the Python client. Run directly on your PC, those commands have your user account's access. The Docker option keeps them away from your PC's files.

## How it works

```
You -> client.py <-> Gemini       (Gemini asks for "run_command")
          |
          v
       terminal.py                (runs the command, returns the output)
```

With Claude Desktop, Claude Desktop takes the place of both `client.py` and Gemini.

## Project layout

| Path | What it is |
| --- | --- |
| `terminal.py` | The MCP server |
| `cleints/mcp-client/client.py` | The Gemini MCP client |
| `Dockerfile`, `.dockerignore` | Container image for the server and client |
| `claude_desktop_config.example.json` | Claude Desktop configuration |
| `pyproject.toml`, `uv.lock` | Dependencies (a `uv` workspace) |

## Step 1: Install the requirements

- [uv](https://docs.astral.sh/uv/)
- [Claude Desktop](https://claude.ai/download), for the Claude steps
- [Docker Desktop](https://www.docker.com/products/docker-desktop/), for the Docker steps
- A Gemini API key, for the Python client only

```powershell
git clone https://github.com/MaheshBabuKamineni/MCP-.git
cd MCP-
uv sync --all-packages
```

## Step 2: Add your API key

Create the file `cleints/mcp-client/.env`:

```
GEMINI_API_KEY=your_key_here
```

This file is listed in `.gitignore`. Never commit it.

## Step 3: Run the client

```powershell
cd cleints/mcp-client
uv run client.py ../../terminal.py
```

At the `Query:` prompt, try `List the files in the workspace folder`. Type `quit` to exit.

Commands run in `~/mcp/workspace`.

## Step 4: Run with Docker

From the project root:

```powershell
docker build -t mcp-terminal .
docker run -it --rm -v "${PWD}/cleints/mcp-client/.env:/app/cleints/mcp-client/.env:ro" mcp-terminal
```

- `-it` lets you type at the prompt.
- `-v ...:ro` gives the container your `.env` file, read-only. The key is not stored in the image.
- Files created inside the container are deleted when it stops.
- Commands run inside the container can read the API key.

## Step 5: Connect Claude Desktop

1. In Claude Desktop, open **Settings > Developer > Edit Config**.
2. Copy the entries you want from [`claude_desktop_config.example.json`](claude_desktop_config.example.json) into `claude_desktop_config.json`, keeping any servers you already have.
   - `terminal` runs the server on your PC. Replace `C:\\path\\to\\terminal_server` with your folder.
   - `terminal-docker` runs it in a container. Build the image first (Step 4) and keep Docker Desktop running. No API key is needed.
3. Quit Claude Desktop completely, including from the system tray, and open it again.
4. Ask Claude: `Use the terminal tool to run "echo hello"`.

## Screenshots

_To be added._

<!--
Save your screenshots in a "screenshots" folder with these names,
then move these lines outside the comment:

![Server listed in Claude Desktop settings](screenshots/claude-settings.png)
![Claude asking to use run_command](screenshots/claude-tool-call.png)
![Claude showing the command output](screenshots/claude-result.png)
-->

## Code explained

### `terminal.py` (server)

| Part | What it does |
| --- | --- |
| `FastMCP("terminal")` | Creates an MCP server named `terminal`. |
| `WORKSPACE_DIR`, `TIMEOUT` | Commands start in `~/mcp/workspace` and are stopped after 30 seconds. |
| `@mcp.tool()` | Publishes `run_command` as a tool. Its docstring is the description the model reads. |
| `create_subprocess_shell` | Runs the command and captures its output and errors. `stdin` is closed because the server uses its own stdin to talk to the client. |
| `_kill` | Stops a command that timed out. On Windows it also stops the processes the command started. |
| `mcp.run(transport="stdio")` | Communicates over standard input and output. |

The workspace folder is only the starting directory. It does not stop a command from reaching other folders.

### `client.py` (client)

| Part | What it does |
| --- | --- |
| `load_dotenv()`, `__init__` | Loads `GEMINI_API_KEY` and creates the Gemini client. |
| `connect_to_server` | Starts the server script, opens an MCP session and lists its tools. |
| `clean_schema`, `convert_mcp_tools_to_gemini` | Turns MCP tool definitions into Gemini function declarations. |
| `process_query` | Sends your question to Gemini. While Gemini asks for tools, runs them and returns the results, for up to 10 rounds. |
| `chat_loop` | Reads your questions until `quit`. Prints Gemini API errors and carries on. |
| `cleanup` | Closes the session and stops the server. |

### `Dockerfile`

1. Starts from a Python 3.13 image that includes `uv`.
2. Copies the dependency files and installs the locked versions.
3. Copies the server and client code.
4. Switches to a non-root user.
5. Starts the client by default.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `GEMINI_API_KEY not found` | Create `.env` (Step 2). With Docker, include the `-v` option (Step 4). |
| `503 UNAVAILABLE` | The Gemini model is busy. Try again later or change the model name in `client.py`. |
| `error during connect ... docker daemon is not running` | Start Docker Desktop. |
| `VIRTUAL_ENV ... does not match` | Harmless. Run `deactivate` to remove the warning. |
