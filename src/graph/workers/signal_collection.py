"""Signal-collection worker.

Phase 2 stand-in for the MCP `fraud_rules` / `claim_history` tools (Phase 3,
AC-09/AC-10) — a small deterministic rule set over fields already present on
the flagged claim, so the graph topology can be built and tested without a
live MCP server or an LLM call. Replaced by real MCP tool calls in Phase 3.
"""

from src.graph.state import ClaimInvestigationState, FlaggedClaim, SignalCollectionResult

_HIGH_VALUE_THRESHOLD = 15000.0

_REPEAT_ENTITY_MARKERS = ("repeat", "same repair shop", "appears on")
_MISSING_DOCUMENTATION_MARKERS = ("no police report", "no witness")


def collect_signals(claim: FlaggedClaim) -> SignalCollectionResult:
    reason = claim.flagged_reason.lower()
    fraud_signals: list[str] = []
    matched_fraud_rules: list[str] = []

    if claim.claimed_amount > _HIGH_VALUE_THRESHOLD:
        matched_fraud_rules.append("high_value_claim_threshold")
        fraud_signals.append(
            f"claimed amount {claim.claimed_amount:.2f} exceeds high-value threshold"
        )

    if any(marker in reason for marker in _REPEAT_ENTITY_MARKERS):
        matched_fraud_rules.append("repeat_entity_reference")
        fraud_signals.append(
            "flagged reason indicates the claimant/entity recurs across prior claims"
        )

    if any(marker in reason for marker in _MISSING_DOCUMENTATION_MARKERS):
        matched_fraud_rules.append("missing_supporting_documentation")
        fraud_signals.append(
            "flagged reason indicates missing police report or witness corroboration"
        )

    return SignalCollectionResult(
        fraud_signals=fraud_signals, matched_fraud_rules=matched_fraud_rules
    )


def signal_collection_node(state: ClaimInvestigationState) -> dict:
    return {"signal_result": collect_signals(state.claim)}
