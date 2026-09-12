"""AC-10: the agent consumes the MCP server via langchain-mcp-adapters.

Loads the server's tools as LangChain tool objects through
`src/mcp_client.py` (the same module the worker nodes will call once the
Phase 3 Gemini upgrade lands — see docs/plan.md Section 1a) and invokes one,
proving the adapter integration itself works end-to-end, independent of
whether a model has decided to call it yet.
"""

import asyncio
import json

from src.mcp_client import get_mcp_tools


def test_adapter_exposes_the_servers_tools_as_langchain_tools():
    tools = asyncio.run(get_mcp_tools())
    tool_names = {t.name for t in tools}
    assert {"claim_history", "fraud_rules", "entity_lookup"}.issubset(tool_names)


def test_adapter_exposes_the_second_servers_policy_tool_too():
    """Good-to-Have (Section 8.2): the second, SQLite-backed MCP server's
    tool is reachable through the same shared multi-server client."""
    tools = asyncio.run(get_mcp_tools())
    tool_names = {t.name for t in tools}
    assert "get_policy_details" in tool_names


def test_adapter_can_invoke_get_policy_details_tool():
    async def body():
        tools = await get_mcp_tools()
        get_policy_details = next(t for t in tools if t.name == "get_policy_details")
        return await get_policy_details.ainvoke({"policy_number": "POL-SYN-77890"})

    result = asyncio.run(body())
    payload = json.loads(result[0]["text"])
    assert payload["policy_start_date"] == "2026-07-20"


def test_adapter_can_invoke_entity_lookup_tool():
    async def body():
        tools = await get_mcp_tools()
        entity_lookup = next(t for t in tools if t.name == "entity_lookup")
        return await entity_lookup.ainvoke({"claimant_id": "ENT-SYN-4471"})

    result = asyncio.run(body())
    payload = json.loads(result[0]["text"])
    assert "SHOP-SYN-19" in payload["linked_entities"]


def test_adapter_can_invoke_fraud_rules_tool():
    async def body():
        tools = await get_mcp_tools()
        fraud_rules = next(t for t in tools if t.name == "fraud_rules")
        return await fraud_rules.ainvoke(
            {
                "claimed_amount": 18750.0,
                "flagged_reason": "claimant appears on two other closed claims with the same repair shop",
            }
        )

    result = asyncio.run(body())
    payload = json.loads(result[0]["text"])
    assert "high_value_claim_threshold" in payload["matched_fraud_rules"]
