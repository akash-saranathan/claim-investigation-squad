"""langchain-mcp-adapters client wiring for the custom MCP server (AC-10).

`get_mcp_tools()` is the shared entry point both the committed evidence
script/tests here and, once Phase 3's Gemini upgrade lands (see
`docs/plan.md` Section 1a), the worker nodes themselves will use to reach the
MCP server's tools as LangChain-compatible tool objects.
"""

import sys
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient

REPO_ROOT = str(Path(__file__).resolve().parent.parent)

MCP_SERVER_CONNECTION = {
    "fraud_investigation": {
        "transport": "stdio",
        "command": sys.executable,
        "args": ["-m", "mcp_server.server"],
        "cwd": REPO_ROOT,
    }
}


def get_mcp_client() -> MultiServerMCPClient:
    return MultiServerMCPClient(MCP_SERVER_CONNECTION)


async def get_mcp_tools() -> list:
    """Returns the MCP server's tools as LangChain-compatible tool objects."""
    client = get_mcp_client()
    return await client.get_tools()
