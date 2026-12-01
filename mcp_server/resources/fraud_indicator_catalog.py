"""MCP resource: fraud_indicator_catalog."""

import json

from mcp_server.data import FRAUD_INDICATOR_CATALOG


def fraud_indicator_catalog() -> str:
    """Return the fraud-indicator/typology catalog as a JSON string resource."""
    return json.dumps(FRAUD_INDICATOR_CATALOG, indent=2)
