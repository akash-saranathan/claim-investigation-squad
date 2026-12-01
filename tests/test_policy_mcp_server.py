"""Good-to-Have (docs/ref_doc.md Section 8.2): a second, database-backed MCP
server. Same protocol-level testing approach as `test_mcp_server.py` — a
real MCP client connects to the server as a subprocess over stdio.
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

REPO_ROOT = str(Path(__file__).resolve().parent.parent)


def _server_params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable, args=["-m", "policy_mcp_server.server"], cwd=REPO_ROOT
    )


async def _run(coro_fn):
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await coro_fn(session)


def _tool_payload(call_tool_result) -> dict:
    assert call_tool_result.isError is not True, call_tool_result.content
    return json.loads(call_tool_result.content[0].text)


def test_server_exposes_the_policy_lookup_tool():
    async def body(session: ClientSession):
        return await session.list_tools()

    result = asyncio.run(_run(body))
    assert "get_policy_details" in {t.name for t in result.tools}


def test_get_policy_details_returns_a_known_policy():
    async def body(session: ClientSession):
        return await session.call_tool("get_policy_details", {"policy_number": "POL-SYN-77890"})

    payload = _tool_payload(asyncio.run(_run(body)))
    assert payload["claimant_id"] == "ENT-SYN-6688"
    assert payload["policy_start_date"] == "2026-07-20"


def test_get_policy_details_returns_empty_for_an_unknown_policy():
    async def body(session: ClientSession):
        return await session.call_tool("get_policy_details", {"policy_number": "POL-DOES-NOT-EXIST"})

    payload = _tool_payload(asyncio.run(_run(body)))
    assert payload == {}
