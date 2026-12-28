import asyncio
import os
import subprocess
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("terminal")

WORKSPACE_DIR = os.path.expanduser("~/mcp/workspace")
os.makedirs(WORKSPACE_DIR, exist_ok=True)
TIMEOUT = 30


def _kill(process: asyncio.subprocess.Process) -> None:
    """Stop a command and any processes it started."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
        )
    else:
        process.kill()


@mcp.tool()
async def run_command(command: str) -> str:
    """Run a terminal command in the workspace directory.

    Args:
        command: The command to run (cmd.exe syntax on Windows).
    """
    try:
        process = await asyncio.create_subprocess_shell(
            command,
            cwd=WORKSPACE_DIR,
            # The server talks to its client over stdin, so commands must not read it.
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), TIMEOUT)
        except asyncio.TimeoutError:
            _kill(process)
            await process.communicate()
            return f"Error: command timed out after {TIMEOUT} seconds"

        return (
            f"Exit code: {process.returncode}\n"
            f"Output:\n{stdout.decode(errors='replace')}\n"
            f"Errors:\n{stderr.decode(errors='replace')}"
        )
    except Exception as error:
        return f"Error: {error}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
