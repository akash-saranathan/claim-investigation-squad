"""AC-09: custom MCP server exposes >= 2 tools and 1 resource.

Connects a real MCP client to the server over stdio (the server is launched
as a subprocess exactly as it would be by any MCP consumer), so this
exercises the actual protocol — tool discovery, tool invocation, and
resource reads — not just the underlying Python functions directly.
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
        command=sys.executable, args=["-m", "mcp_server.server"], cwd=REPO_ROOT
    )


async def _run(coro_fn):
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await coro_fn(session)


def _tool_payload(call_tool_result) -> dict:
    """Parses a tool result's JSON text content into a dict.

    This server version doesn't populate `structuredContent` for plain-dict
    return types, so the payload is read from the text content block, same as
    any MCP client (including langchain-mcp-adapters) would.
    """
    assert call_tool_result.isError is not True, call_tool_result.content
    return json.loads(call_tool_result.content[0].text)


def test_server_exposes_at_least_two_tools():
    async def body(session: ClientSession):
        return await session.list_tools()

    result = asyncio.run(_run(body))
    tool_names = {t.name for t in result.tools}
    assert {"claim_history", "fraud_rules", "entity_lookup"}.issubset(tool_names)
    assert len(tool_names) >= 2


def test_server_exposes_at_least_one_resource():
    async def body(session: ClientSession):
        return await session.list_resources()

    result = asyncio.run(_run(body))
    assert len(result.resources) >= 1
    assert any(str(r.uri) == "fraud://indicator-catalog" for r in result.resources)


def test_claim_history_tool_returns_prior_claims_for_a_known_claimant():
    async def body(session: ClientSession):
        return await session.call_tool("claim_history", {"claimant_id": "ENT-SYN-4471"})

    payload = _tool_payload(asyncio.run(_run(body)))
    assert payload["prior_claims"], "expected at least one prior claim for ENT-SYN-4471"


def test_fraud_rules_tool_flags_a_high_value_repeat_entity_claim():
    async def body(session: ClientSession):
        return await session.call_tool(
            "fraud_rules",
            {
                "claimed_amount": 18750.0,
                "flagged_reason": "claimant appears on two other closed claims with the same repair shop",
            },
        )

    payload = _tool_payload(asyncio.run(_run(body)))
    assert "high_value_claim_threshold" in payload["matched_fraud_rules"]
    assert "repeat_entity_reference" in payload["matched_fraud_rules"]


def test_entity_lookup_tool_returns_linked_entities():
    async def body(session: ClientSession):
        return await session.call_tool("entity_lookup", {"claimant_id": "ENT-SYN-4471"})

    payload = _tool_payload(asyncio.run(_run(body)))
    assert "SHOP-SYN-19" in payload["linked_entities"]


def test_unknown_claimant_returns_empty_rather_than_erroring():
    async def body(session: ClientSession):
        return await session.call_tool("entity_lookup", {"claimant_id": "ENT-SYN-9999"})

    payload = _tool_payload(asyncio.run(_run(body)))
    assert payload["shared_entity_prior_claims"] == []


def test_fraud_indicator_catalog_resource_is_readable_json():
    async def body(session: ClientSession):
        return await session.read_resource("fraud://indicator-catalog")

    result = asyncio.run(_run(body))
    assert len(result.contents) == 1
    catalog = json.loads(result.contents[0].text)
    assert isinstance(catalog, list)
    assert any(entry["id"] == "high_value_claim_threshold" for entry in catalog)
