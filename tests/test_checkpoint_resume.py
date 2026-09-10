"""AC-05: a checkpointer persists graph state so a claim case can be paused
and resumed. The graph is interrupted before the `referral` node, then
resumed from a brand-new `SqliteSaver` connection against the same database
file and thread_id, standing in for a process restart rather than an
in-memory continuation."""

import os

from src.graph.build_graph import build_graph
from src.graph.checkpoint import sqlite_checkpointer
from src.graph.state import ClaimInvestigationState, ClaimNarrative, FlaggedClaim, ReferralAction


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


def test_investigation_pauses_before_referral_and_resumes_from_a_new_connection(tmp_path):
    db_path = str(tmp_path / "checkpoint_resume_test.sqlite")
    config = {"configurable": {"thread_id": "claim-checkpoint-test-1"}}

    with sqlite_checkpointer(db_path) as checkpointer:
        app = build_graph(checkpointer=checkpointer, interrupt_before=["referral"])
        app.invoke(ClaimInvestigationState(claim=_claim()), config=config)

        paused = app.get_state(config)
        assert paused.next == ("referral",)
        assert paused.values["evidence_summary"] is not None
        assert paused.values.get("referral_decision") is None

    assert os.path.exists(db_path)

    # A brand-new checkpointer/connection against the same file and thread_id,
    # standing in for a fresh process resuming a previously paused case.
    with sqlite_checkpointer(db_path) as reconnected_checkpointer:
        resumed_app = build_graph(
            checkpointer=reconnected_checkpointer, interrupt_before=["referral"]
        )

        reloaded = resumed_app.get_state(config)
        assert reloaded.next == ("referral",)

        result = resumed_app.invoke(None, config=config)

        assert result["referral_decision"] is not None
        assert result["referral_decision"].action == ReferralAction.REFER_TO_SIU
