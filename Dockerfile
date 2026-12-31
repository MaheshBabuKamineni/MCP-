FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app

# Install dependencies first, so code changes don't reinstall them
COPY pyproject.toml uv.lock ./
COPY cleints/mcp-client/pyproject.toml cleints/mcp-client/
COPY ["cleints/MCP-CLIENT 2/pyproject.toml", "cleints/MCP-CLIENT 2/"]
RUN uv sync --locked --all-packages --no-dev --no-install-workspace

# Copy the server and the client
COPY terminal.py ./
COPY cleints/mcp-client/client.py cleints/mcp-client/

# Run as a normal user, because the server executes shell commands
RUN useradd --create-home app
USER app

# Put the virtual environment's python first, so the client starts the server with it
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

CMD ["python", "cleints/mcp-client/client.py", "terminal.py"]
