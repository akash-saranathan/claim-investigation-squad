"""MCP tool: fraud_rules."""

from mcp_server.data import evaluate_fraud_rules


def fraud_rules(claimed_amount: float, flagged_reason: str) -> dict:
    """Evaluate a claim against the fraud rule set and return matched rules/signals."""
    return evaluate_fraud_rules(claimed_amount, flagged_reason)
