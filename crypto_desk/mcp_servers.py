import os
import shutil
import sys

from agents.mcp import MCPServerStdio, create_static_tool_filter
from dotenv import load_dotenv

from .storage import PROJECT_ROOT

load_dotenv(override=True)

TIMEOUT = 120
MEMORY_DIR = PROJECT_ROOT / "memory"


def _python_module(module: str) -> dict:
    # MCP subprocesses only inherit a minimal environment by default, so pass ours on:
    # they need the API keys, STORAGE and the Google Cloud project settings.
    return {"command": sys.executable, "args": ["-m", module], "cwd": str(PROJECT_ROOT), "env": dict(os.environ)}


def _node_package(package: str) -> tuple[str, list[str]]:
    """Run a globally installed package directly (as in the Docker image), or fetch it with npx."""
    if binary := shutil.which(package):
        return binary, []
    return "npx", ["-y", package]


def trader_mcp_servers() -> list[MCPServerStdio]:
    """Accounts, market data and push notifications."""
    modules = ["crypto_desk.accounts_server", "crypto_desk.market_server", "crypto_desk.push_server"]
    return [MCPServerStdio(_python_module(m), client_session_timeout_seconds=TIMEOUT) for m in modules]


def researcher_mcp_servers(name: str) -> list[MCPServerStdio]:
    """Fetch, a per-trader memory graph and, when TAVILY_API_KEY is set, Tavily web search."""
    MEMORY_DIR.mkdir(exist_ok=True)
    memory_cmd, memory_args = _node_package("mcp-memory-libsql")
    servers = [
        MCPServerStdio(_python_module("mcp_server_fetch"), client_session_timeout_seconds=TIMEOUT),
        MCPServerStdio(
            {
                "command": memory_cmd,
                "args": memory_args,
                "env": {"LIBSQL_URL": f"file:./memory/crypto_{name.lower()}.db"},
                "cwd": str(PROJECT_ROOT),
            },
            client_session_timeout_seconds=TIMEOUT,
        ),
    ]
    if tavily_key := os.getenv("TAVILY_API_KEY"):
        tavily_cmd, tavily_args = _node_package("tavily-mcp")
        servers.append(
            MCPServerStdio(
                {"command": tavily_cmd, "args": tavily_args, "env": {"TAVILY_API_KEY": tavily_key}},
                client_session_timeout_seconds=TIMEOUT,
                tool_filter=create_static_tool_filter(allowed_tool_names=["tavily_search"]),
            )
        )
    return servers
