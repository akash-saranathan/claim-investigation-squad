"""Second custom MCP server (Good-to-Have, `docs/ref_doc.md` Section 8.2):
database-backed (SQLite), stdio transport, separate process from
`mcp_server/` (the AC-09/AC-10 server).

Run standalone with `python -m policy_mcp_server.server`.
"""

from mcp.server.fastmcp import FastMCP

from policy_mcp_server.data import get_policy_details as _get_policy_details

mcp = FastMCP("policy-lookup")


@mcp.tool()
def get_policy_details(policy_number: str) -> dict:
    """Return a policy's coverage limit and start date (synthetic data only).
    Returns an empty dict if the policy number is not on record."""
    result = _get_policy_details(policy_number)
    return result if result is not None else {}


if __name__ == "__main__":
    mcp.run(transport="stdio")
