"""Memory-insights panel (LangMem `create_memory_manager`).

Only the deterministic parts run here: conversation-building from a claim's
state, and that `extract_insights` refuses to run without a real API key
(the same guard pattern as every other live-call module). The actual
extraction quality needs a live Gemini call and is not tested with a mocked
response, same reasoning as `tests/test_summarization_middleware.py`.
"""

import pytest

from src.graph.state import (
    ClaimInvestigationState,
    ClaimNarrative,
    EvidenceSummary,
    FlaggedClaim,
    ReferralAction,
    ReferralDecision,
    RiskLevel,
)
from src.memory.langmem_insights import _build_conversation, extract_insights


def _claim() -> FlaggedClaim:
    return FlaggedClaim(
        claim_id="CLM-TEST",
        policy_number="POL-TEST",
        claimant_id="ENT-TEST",
        claim_type="auto_collision",
        claimed_amount=20000.0,
        incident_date="2026-01-01",
        narrative=ClaimNarrative(text="test"),
        flagged_reason="test flagged reason",
    )


def test_build_conversation_includes_claim_fields_for_a_fresh_state():
    state = ClaimInvestigationState(claim=_claim())
    messages = _build_conversation(state)

    assert len(messages) == 1
    assert "CLM-TEST" in messages[0].content
    assert "test flagged reason" in messages[0].content


def test_build_conversation_includes_the_final_decision_when_present():
    state = ClaimInvestigationState(
        claim=_claim(),
        evidence_summary=EvidenceSummary(summary_text="high risk found", risk_level=RiskLevel.HIGH),
        referral_decision=ReferralDecision(action=ReferralAction.REFER_TO_SIU, rationale="because reasons"),
    )
    messages = _build_conversation(state)

    contents = " ".join(m.content for m in messages)
    assert "high risk found" in contents
    assert "refer_to_siu" in contents
    assert "because reasons" in contents


def test_extract_insights_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.setattr("src.llm.GEMINI_API_KEY", None)
    with pytest.raises(RuntimeError):
        extract_insights(ClaimInvestigationState(claim=_claim()))
