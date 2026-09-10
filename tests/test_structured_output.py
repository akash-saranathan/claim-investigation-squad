"""AC-04: node outputs are validated structured (Pydantic) objects at handoff
boundaries — each worker constructs a typed submodel (which validates on
construction) rather than handing off a raw dict, and malformed values are
rejected before they could reach the next node."""

import pytest
from pydantic import ValidationError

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
from src.graph.workers.evidence_summary import evidence_summary_node
from src.graph.workers.network_analysis import network_analysis_node
from src.graph.workers.referral import clearance_node, referral_node
from src.graph.workers.signal_collection import signal_collection_node


def _claim() -> FlaggedClaim:
    return FlaggedClaim(
        claim_id="CLM-SYN-0001",
        policy_number="POL-SYN-88213",
        claimant_id="ENT-SYN-4471",
        claim_type="auto_collision",
        claimed_amount=18750.0,
        incident_date="2026-06-14",
        narrative=ClaimNarrative(text="Vehicle was rear-ended at a stoplight."),
        flagged_reason="claimant recurs across prior claims via same repair shop",
    )


def test_signal_collection_handoff_is_a_validated_object():
    state = ClaimInvestigationState(claim=_claim())
    result = signal_collection_node(state)
    assert isinstance(result["signal_result"], SignalCollectionResult)


def test_network_analysis_handoff_is_a_validated_object():
    state = ClaimInvestigationState(claim=_claim())
    result = network_analysis_node(state)
    assert isinstance(result["network_result"], NetworkAnalysisResult)


def test_evidence_summary_handoff_is_a_validated_object():
    state = ClaimInvestigationState(
        claim=_claim(),
        signal_result=SignalCollectionResult(fraud_signals=["x"], matched_fraud_rules=["r"]),
        network_result=NetworkAnalysisResult(),
    )
    result = evidence_summary_node(state)
    assert isinstance(result["evidence_summary"], EvidenceSummary)


def test_referral_handoff_is_a_validated_object():
    state = ClaimInvestigationState(
        claim=_claim(),
        evidence_summary=EvidenceSummary(summary_text="x", risk_level=RiskLevel.HIGH),
    )
    result = referral_node(state)
    assert isinstance(result["referral_decision"], ReferralDecision)
    assert result["referral_decision"].action == ReferralAction.REFER_TO_SIU


def test_clearance_handoff_is_a_validated_object():
    state = ClaimInvestigationState(
        claim=_claim(),
        evidence_summary=EvidenceSummary(summary_text="x", risk_level=RiskLevel.LOW),
    )
    result = clearance_node(state)
    assert isinstance(result["referral_decision"], ReferralDecision)
    assert result["referral_decision"].action == ReferralAction.CLEAR


def test_referral_decision_rejects_an_invalid_action():
    with pytest.raises(ValidationError):
        ReferralDecision(action="not_a_real_action", rationale="x")


def test_evidence_summary_rejects_an_invalid_risk_level():
    with pytest.raises(ValidationError):
        EvidenceSummary(summary_text="x", risk_level="extremely_high")


def test_final_state_reconstruction_rejects_a_corrupted_field():
    """Simulates a malformed handoff: a raw dict with a bad value must fail
    validation when reconstructed as the typed state, rather than silently
    propagating to the next node."""
    corrupted = {
        "claim": _claim().model_dump(),
        "signal_result": None,
        "network_result": None,
        "evidence_summary": {"summary_text": "x", "risk_level": "not_a_level"},
        "referral_decision": None,
    }
    with pytest.raises(ValidationError):
        ClaimInvestigationState.model_validate(corrupted)


def test_final_state_reconstruction_accepts_a_well_formed_handoff():
    well_formed = {
        "claim": _claim().model_dump(),
        "signal_result": SignalCollectionResult().model_dump(),
        "network_result": NetworkAnalysisResult().model_dump(),
        "evidence_summary": EvidenceSummary(summary_text="x", risk_level=RiskLevel.LOW).model_dump(),
        "referral_decision": ReferralDecision(
            action=ReferralAction.CLEAR, rationale="x"
        ).model_dump(),
    }
    state = ClaimInvestigationState.model_validate(well_formed)
    assert state.referral_decision.action == ReferralAction.CLEAR
