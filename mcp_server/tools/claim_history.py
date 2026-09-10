"""MCP tool: claim_history."""

from mcp_server.data import CLAIM_HISTORY


def claim_history(claimant_id: str) -> dict:
    """Return prior claims on record for a claimant, synthetic data only."""
    return {"claimant_id": claimant_id, "prior_claims": CLAIM_HISTORY.get(claimant_id, [])}
