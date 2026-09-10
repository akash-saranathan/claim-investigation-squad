"""Network-analysis worker.

Phase 2 stand-in for the MCP `entity_lookup` tool (Phase 3, AC-09/AC-10) — a
small embedded synthetic entity-link table, so the graph topology can be
built and tested without a live MCP server. Replaced by a real MCP tool call
in Phase 3.
"""

from src.graph.state import ClaimInvestigationState, FlaggedClaim, NetworkAnalysisResult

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
