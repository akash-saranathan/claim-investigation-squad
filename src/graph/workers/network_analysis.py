"""Network-analysis worker.

`network_analysis_node` (default, deterministic graph) is a small embedded
synthetic entity-link table, so the graph topology and every existing test
can run without a live MCP server or an LLM call.

`network_analysis_node_live` is the Phase 3 Gemini upgrade (docs/plan.md
Section 1a): calls the MCP server's `entity_lookup` tool for real and asks
Gemini to interpret the result. Used only by `build_graph(live=True)`.
"""

import asyncio
import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.graph.state import ClaimInvestigationState, FlaggedClaim, NetworkAnalysisResult
from src.llm import get_llm
from src.mcp_client import get_mcp_tools

# Synthetic entity-link table, mirroring sample_claims/claim_001_strong_indicator.json.
_KNOWN_ENTITY_LINKS: dict[str, NetworkAnalysisResult] = {
    "ENT-SYN-4471": NetworkAnalysisResult(
        linked_entities=["ENT-SYN-4471", "SHOP-SYN-19"],
        shared_entity_prior_claims=["CLM-SYN-0009", "CLM-SYN-0014"],
    ),
}


def analyze_network(claim: FlaggedClaim) -> NetworkAnalysisResult:
    return _KNOWN_ENTITY_LINKS.get(
        claim.claimant_id,
        NetworkAnalysisResult(linked_entities=[claim.claimant_id]),
    )


def network_analysis_node(state: ClaimInvestigationState) -> dict:
    return {"network_result": analyze_network(state.claim)}


_LIVE_SYSTEM_PROMPT = (
    "You are the network-analysis step of a fraud investigation copilot. "
    "Given the entity_lookup MCP tool's result for this claimant, report "
    "which linked entities and shared prior claims it contains. Only report "
    "what the tool result actually contains — do not invent entities or "
    "claims."
)


async def _fetch_entity_lookup(claimant_id: str) -> dict:
    tools = await get_mcp_tools()
    entity_lookup = next(t for t in tools if t.name == "entity_lookup")
    result = await entity_lookup.ainvoke({"claimant_id": claimant_id})
    return json.loads(result[0]["text"])


def network_analysis_node_live(state: ClaimInvestigationState) -> dict:
    claim = state.claim
    tool_result = asyncio.run(_fetch_entity_lookup(claim.claimant_id))

    user_content = (
        f"entity_lookup tool result for claimant {claim.claimant_id}: "
        f"{json.dumps(tool_result)}"
    )

    llm = get_llm().with_structured_output(NetworkAnalysisResult)
    result = llm.invoke(
        [SystemMessage(content=_LIVE_SYSTEM_PROMPT), HumanMessage(content=user_content)]
    )
    return {"network_result": result}
