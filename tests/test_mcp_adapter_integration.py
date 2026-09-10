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
