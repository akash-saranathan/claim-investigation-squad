"""MCP tool: entity_lookup."""

from mcp_server.data import ENTITY_LINKS


def entity_lookup(claimant_id: str) -> dict:
    """Return entities and prior claims linked to a claimant, synthetic data only."""
    return ENTITY_LINKS.get(
        claimant_id,
        {"linked_entities": [claimant_id], "shared_entity_prior_claims": []},
    )
