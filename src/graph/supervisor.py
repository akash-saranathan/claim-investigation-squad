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
    """AC-03: routes on state, not a fixed sequence.

    Network analysis (an expensive entity-link lookup) is skipped for claims
    where signal-collection found no fraud signals at all — nothing worth
    linking. High- and medium-signal claims still go through the full path.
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
        return WORKER_REFERRAL
    return END
