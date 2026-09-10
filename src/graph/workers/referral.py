"""Referral worker.

Drafts the terminal decision for the claim: an SIU referral for high-risk
claims, or a clearance note otherwise (AC-03's routing example).
"""

from src.graph.state import (
    ClaimInvestigationState,
    EvidenceSummary,
    ReferralAction,
    ReferralDecision,
    RiskLevel,
)


def draft_referral(evidence_summary: EvidenceSummary) -> ReferralDecision:
    if evidence_summary.risk_level == RiskLevel.HIGH:
        return ReferralDecision(
            action=ReferralAction.REFER_TO_SIU,
            rationale=f"high risk: {evidence_summary.summary_text}",
        )
    return ReferralDecision(
        action=ReferralAction.CLEAR,
        rationale=f"{evidence_summary.risk_level.value} risk: {evidence_summary.summary_text}",
    )


def referral_node(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before referral runs"
    return {"referral_decision": draft_referral(state.evidence_summary)}
