"""Synthetic domain data backing the MCP server's tools and resource.

All entries are synthetic (Synthetic-Data Rule, docs/ref_doc.md Section 3.4)
and mirror `sample_claims/`. This centralizes what were, in Phase 2, separate
hardcoded stubs inside the worker nodes themselves.
"""

CLAIM_HISTORY: dict[str, list[dict]] = {
    "ENT-SYN-4471": [
        {"claim_id": "CLM-SYN-0009", "claim_type": "auto_collision", "outcome": "paid"},
        {"claim_id": "CLM-SYN-0014", "claim_type": "auto_collision", "outcome": "paid"},
    ],
}

ENTITY_LINKS: dict[str, dict] = {
    "ENT-SYN-4471": {
        "linked_entities": ["ENT-SYN-4471", "SHOP-SYN-19"],
        "shared_entity_prior_claims": ["CLM-SYN-0009", "CLM-SYN-0014"],
    },
}

_HIGH_VALUE_THRESHOLD = 15000.0
_REPEAT_ENTITY_MARKERS = ("repeat", "same repair shop", "appears on")
_MISSING_DOCUMENTATION_MARKERS = ("no police report", "no witness")

FRAUD_INDICATOR_CATALOG = [
    {
        "id": "high_value_claim_threshold",
        "typology": "high_value_outlier",
        "description": "Claimed amount exceeds the high-value review threshold.",
    },
    {
        "id": "repeat_entity_reference",
        "typology": "repeat_claimant_pattern",
        "description": "Claimant or a linked entity (e.g. repair shop) recurs across prior claims.",
    },
    {
        "id": "missing_supporting_documentation",
        "typology": "documentation_gap",
        "description": "Claim narrative indicates missing police report or witness corroboration.",
    },
]


def evaluate_fraud_rules(claimed_amount: float, flagged_reason: str) -> dict:
    reason = flagged_reason.lower()
    matched_rules: list[str] = []
    signals: list[str] = []

    if claimed_amount > _HIGH_VALUE_THRESHOLD:
        matched_rules.append("high_value_claim_threshold")
        signals.append(f"claimed amount {claimed_amount:.2f} exceeds high-value threshold")

    if any(marker in reason for marker in _REPEAT_ENTITY_MARKERS):
        matched_rules.append("repeat_entity_reference")
        signals.append("flagged reason indicates the claimant/entity recurs across prior claims")

    if any(marker in reason for marker in _MISSING_DOCUMENTATION_MARKERS):
        matched_rules.append("missing_supporting_documentation")
        signals.append("flagged reason indicates missing police report or witness corroboration")

    return {"matched_fraud_rules": matched_rules, "fraud_signals": signals}
