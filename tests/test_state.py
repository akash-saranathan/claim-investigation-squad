"""AC-01: typed state object shared across graph nodes."""

import pytest
from pydantic import ValidationError

from src.graph.state import (
    ClaimInvestigationState,
    ClaimNarrative,
    FlaggedClaim,
    ReferralAction,
    ReferralDecision,
)


def _sample_claim() -> FlaggedClaim:
    return FlaggedClaim(
        claim_id="CLM-SYN-0001",
        policy_number="POL-SYN-88213",
        claimant_id="ENT-SYN-4471",
        claim_type="auto_collision",
        claimed_amount=18750.0,
        incident_date="2026-06-14",
        narrative=ClaimNarrative(text="Vehicle was rear-ended at a stoplight."),
        flagged_reason="repeat repair shop reference across prior claims",
    )


def test_state_holds_a_flagged_claim_and_defaults_worker_fields_to_none():
    state = ClaimInvestigationState(claim=_sample_claim())

    assert state.claim.claim_id == "CLM-SYN-0001"
    assert state.signal_result is None
    assert state.network_result is None
    assert state.evidence_summary is None
    assert state.referral_decision is None


def test_narrative_defaults_to_untrusted():
    claim = _sample_claim()

    assert claim.narrative.trusted is False


def test_state_rejects_a_claim_missing_a_required_field():
    with pytest.raises(ValidationError):
        FlaggedClaim(
            claim_id="CLM-SYN-0002",
            policy_number="POL-SYN-40125",
            claimant_id="ENT-SYN-5502",
            claim_type="property_water_damage",
            # claimed_amount omitted
            incident_date="2026-07-02",
            narrative=ClaimNarrative(text="Burst pipe under the kitchen sink."),
            flagged_reason="routine threshold review",
        )


def test_state_accepts_a_populated_referral_decision():
    state = ClaimInvestigationState(claim=_sample_claim())
    state.referral_decision = ReferralDecision(
        action=ReferralAction.REFER_TO_SIU,
        rationale="repeat repair shop reference across prior claims",
    )

    assert state.referral_decision.action == ReferralAction.REFER_TO_SIU
