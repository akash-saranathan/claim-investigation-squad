"""Referral worker.

Two node functions, reached via a genuine conditional edge on risk_level
(`src/graph/supervisor.py`): `referral_node` always drafts an SIU referral
and is only ever reached for high-risk claims; `clearance_node` always
drafts a clearance note and is only ever reached for low/medium-risk claims.
This is the graph-level realization of AC-03's own example ("refer
strong-indicator claims to the SIU; clear low-risk claims with a note") —
distinct from, and in addition to, the earlier network-analysis skip edge.
"""

from src.graph.state import (
    ClaimInvestigationState,
    EvidenceSummary,
    ReferralAction,
    ReferralDecision,
)


def _decision(evidence_summary: EvidenceSummary, action: ReferralAction) -> ReferralDecision:
    return ReferralDecision(
        action=action,
        rationale=f"{evidence_summary.risk_level.value} risk: {evidence_summary.summary_text}",
    )


def referral_node(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before referral runs"
    return {"referral_decision": _decision(state.evidence_summary, ReferralAction.REFER_TO_SIU)}


def clearance_node(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before clearance runs"
    return {"referral_decision": _decision(state.evidence_summary, ReferralAction.CLEAR)}
