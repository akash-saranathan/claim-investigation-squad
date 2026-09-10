"""AC-03: conditional edges route on state."""

from langgraph.graph import END

from src.graph.build_graph import build_graph
from src.graph.state import (
    ClaimInvestigationState,
    ClaimNarrative,
    EvidenceSummary,
    FlaggedClaim,
    NetworkAnalysisResult,
    ReferralAction,
    ReferralDecision,
    RiskLevel,
    SignalCollectionResult,
)
from src.graph.supervisor import (
    WORKER_EVIDENCE_SUMMARY,
    WORKER_NETWORK_ANALYSIS,
    WORKER_REFERRAL,
    WORKER_SIGNAL_COLLECTION,
    route_from_supervisor,
)


def _base_claim() -> FlaggedClaim:
    return FlaggedClaim(
        claim_id="CLM-SYN-0002",
        policy_number="POL-SYN-40125",
        claimant_id="ENT-SYN-5502",
        claim_type="property_water_damage",
        claimed_amount=2100.0,
        incident_date="2026-07-02",
        narrative=ClaimNarrative(text="A burst pipe under the kitchen sink."),
        flagged_reason="routine automated review",
    )


def test_routes_to_signal_collection_first():
    state = ClaimInvestigationState(claim=_base_claim())
    assert route_from_supervisor(state) == WORKER_SIGNAL_COLLECTION


def test_skips_network_analysis_when_no_fraud_signals():
    state = ClaimInvestigationState(
        claim=_base_claim(),
        signal_result=SignalCollectionResult(fraud_signals=[], matched_fraud_rules=[]),
    )
    assert route_from_supervisor(state) == WORKER_EVIDENCE_SUMMARY


def test_routes_to_network_analysis_when_fraud_signals_present():
    state = ClaimInvestigationState(
        claim=_base_claim(),
        signal_result=SignalCollectionResult(
            fraud_signals=["high value"], matched_fraud_rules=["high_value_claim_threshold"]
        ),
    )
    assert route_from_supervisor(state) == WORKER_NETWORK_ANALYSIS


def test_routes_to_referral_once_evidence_summary_is_set():
    state = ClaimInvestigationState(
        claim=_base_claim(),
        signal_result=SignalCollectionResult(),
        network_result=NetworkAnalysisResult(),
        evidence_summary=EvidenceSummary(summary_text="none", risk_level=RiskLevel.LOW),
    )
    assert route_from_supervisor(state) == WORKER_REFERRAL


def test_routes_to_end_once_referral_decision_is_set():
    state = ClaimInvestigationState(
        claim=_base_claim(),
        signal_result=SignalCollectionResult(),
        network_result=NetworkAnalysisResult(),
        evidence_summary=EvidenceSummary(summary_text="none", risk_level=RiskLevel.LOW),
        referral_decision=ReferralDecision(action=ReferralAction.CLEAR, rationale="low risk"),
    )
    assert route_from_supervisor(state) == END


def test_full_graph_skips_network_analysis_for_a_signal_free_claim():
    app = build_graph()
    visited = [
        node
        for update in app.stream(
            ClaimInvestigationState(claim=_base_claim()), stream_mode="updates"
        )
        for node in update
    ]

    assert WORKER_NETWORK_ANALYSIS not in visited
    assert visited.count(WORKER_SIGNAL_COLLECTION) == 1
    assert visited.count(WORKER_REFERRAL) == 1
