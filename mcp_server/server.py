"""Custom MCP server (AC-09): 3 tools + 1 resource over stdio.

Run standalone with `python -m mcp_server.server` (stdio transport, per the
Open-Source & No-Docker Rule — no external service). Consumed by the agent
via `langchain-mcp-adapters` (AC-10).
"""

from mcp.server.fastmcp import FastMCP

from mcp_server.resources.fraud_indicator_catalog import (
    fraud_indicator_catalog as _fraud_indicator_catalog,
)
from mcp_server.tools.claim_history import claim_history as _claim_history
from mcp_server.tools.entity_lookup import entity_lookup as _entity_lookup
from mcp_server.tools.fraud_rules import fraud_rules as _fraud_rules

mcp = FastMCP("fraud-investigation-copilot")


@mcp.tool()
def claim_history(claimant_id: str) -> dict:
    """Return prior claims on record for a claimant (synthetic data only)."""
    return _claim_history(claimant_id)


@mcp.tool()
def fraud_rules(claimed_amount: float, flagged_reason: str) -> dict:
    """Evaluate a claim's amount and flagged reason against the fraud rule set."""
    return _fraud_rules(claimed_amount, flagged_reason)


@mcp.tool()
def entity_lookup(claimant_id: str) -> dict:
    """Return entities and prior claims linked to a claimant (synthetic data only)."""
    return _entity_lookup(claimant_id)


@mcp.resource("fraud://indicator-catalog")
def fraud_indicator_catalog() -> str:
    """Fraud-indicator/typology reference catalog, as a JSON string resource."""
    return _fraud_indicator_catalog()


if __name__ == "__main__":
    mcp.run(transport="stdio")
