"""Supervisor node and routing function (AC-02).

The supervisor itself is a pass-through hub; `route_from_supervisor` is the
LangGraph conditional-edge function that inspects state and dispatches to
whichever specialized worker has not yet run, in order:
signal-collection -> network-analysis -> evidence-summary -> referral -> end.
"""

from langgraph.graph import END

from src.graph.state import ClaimInvestigationState

WORKER_SIGNAL_COLLECTION = "signal_collection"
WORKER_NETWORK_ANALYSIS = "network_analysis"
WORKER_EVIDENCE_SUMMARY = "evidence_summary"
WORKER_REFERRAL = "referral"


def supervisor_node(state: ClaimInvestigationState) -> dict:
    return {}


def route_from_supervisor(state: ClaimInvestigationState) -> str:
    if state.signal_result is None:
        return WORKER_SIGNAL_COLLECTION
    if state.network_result is None:
        return WORKER_NETWORK_ANALYSIS
    if state.evidence_summary is None:
        return WORKER_EVIDENCE_SUMMARY
    if state.referral_decision is None:
        return WORKER_REFERRAL
    return END
