"""Supervisor node and routing function (AC-02).

The supervisor itself is a pass-through hub; `route_from_supervisor` is the
LangGraph conditional-edge function that inspects state and dispatches to
whichever specialized worker has not yet run, in order:
signal-collection -> network-analysis -> evidence-summary -> {referral |
clearance} -> end.
"""

from langgraph.graph import END

from src.graph.state import ClaimInvestigationState, RiskLevel

WORKER_SIGNAL_COLLECTION = "signal_collection"
WORKER_NETWORK_ANALYSIS = "network_analysis"
WORKER_EVIDENCE_SUMMARY = "evidence_summary"
WORKER_REFERRAL = "referral"
WORKER_CLEARANCE = "clearance"


def supervisor_node(state: ClaimInvestigationState) -> dict:
    return {}


def route_from_supervisor(state: ClaimInvestigationState) -> str:
    """AC-03: routes on state, not a fixed sequence.

    Two distinct conditional branches:
    1. Network analysis (an expensive entity-link lookup) is skipped for
       claims where signal-collection found no fraud signals at all.
    2. Once evidence is summarized, high-risk ("strong-indicator") claims
       route to the referral worker (drafts an SIU referral); low/medium-risk
       claims route to the clearance worker instead (drafts a clearance
       note) — this is the ref_doc.md AC-03 example verbatim: "refer
       strong-indicator claims to the SIU; clear low-risk claims with a
       note."
    """
    if state.signal_result is None:
        return WORKER_SIGNAL_COLLECTION
    if state.network_result is None:
        if not state.signal_result.fraud_signals:
            return WORKER_EVIDENCE_SUMMARY
        return WORKER_NETWORK_ANALYSIS
    if state.evidence_summary is None:
        return WORKER_EVIDENCE_SUMMARY
    if state.referral_decision is None:
        if state.evidence_summary.risk_level == RiskLevel.HIGH:
            return WORKER_REFERRAL
        return WORKER_CLEARANCE
    return END
