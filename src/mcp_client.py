"""langchain-mcp-adapters client wiring for the custom MCP servers (AC-10).

`get_mcp_tools()` is the shared entry point both the committed evidence
script/tests here and the worker nodes (see `docs/plan.md` Section 1a) use to
reach the MCP servers' tools as LangChain-compatible tool objects.
`MultiServerMCPClient` natively supports more than one server — `mcp_server/`
(AC-09/AC-10) and `policy_mcp_server/` (Good-to-Have: a second, SQLite-backed
MCP server, `docs/ref_doc.md` Section 8.2) — merging both servers' tools into
one flat list, so callers don't need to know which server a given tool came
from.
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
    },
    "policy_lookup": {
        "transport": "stdio",
        "command": sys.executable,
        "args": ["-m", "policy_mcp_server.server"],
        "cwd": REPO_ROOT,
    },
}


def get_mcp_client() -> MultiServerMCPClient:
    return MultiServerMCPClient(MCP_SERVER_CONNECTION)


async def get_mcp_tools() -> list:
    """Returns the MCP server's tools as LangChain-compatible tool objects."""
    client = get_mcp_client()
    return await client.get_tools()
