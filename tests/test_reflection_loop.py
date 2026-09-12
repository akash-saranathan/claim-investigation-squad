"""AC-12: reflection / self-healing loop.

`reflect_on_output` itself needs a live Gemini call (tested only for its
no-API-key guard here, same pattern as the other live-call modules). The
loop mechanics — retry on exception, retry on low confidence, the explicit
exit condition after max_retries — are fully deterministic and tested here
with `reflect_on_output` monkeypatched to canned judgments, so no API key
or live call is needed to prove the control flow is correct. The genuine
live-model confidence behavior is proven separately in
`evidence/phase4_reflection_trace.md`.

The two `test_signal_collection_live_wiring_*` tests below are different in
kind: they prove the *pipeline* (`signal_collection_node_live`) actually
calls `run_with_self_healing()`, not just that the loop works standalone.
This was a real gap (same pattern as AC-06's memory-wiring gap, see
`docs/info.md`) — the loop was built and live-verified, but nothing in
`src/graph/` ever called it until this fix.
"""

import pytest

from src.graph.state import ClaimInvestigationState, ClaimNarrative, FlaggedClaim, SignalCollectionResult
from src.reflection.self_healing_loop import (
    MAX_RETRIES,
    ReflectionJudgment,
    reflect_on_output,
    run_with_self_healing,
)


def test_retries_after_a_tool_failure_and_succeeds(monkeypatch):
    monkeypatch.setattr(
        "src.reflection.self_healing_loop.reflect_on_output",
        lambda output, input_: ReflectionJudgment(confidence=0.9, reasoning="well-grounded"),
    )

    calls = {"count": 0}

    def flaky_attempt():
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("simulated MCP tool failure")
        return "recovered result"

    outcome = run_with_self_healing(flaky_attempt, describe_output=str, original_input="claim data")

    assert outcome["succeeded"] is True
    assert outcome["result"] == "recovered result"
    assert outcome["trace"][0]["outcome"] == "tool_failure"
    assert outcome["trace"][1]["outcome"] == "produced_output"


def test_retries_after_low_confidence_and_succeeds_on_better_attempt(monkeypatch):
    judgments = [
        ReflectionJudgment(confidence=0.3, reasoning="thin evidence, low confidence"),
        ReflectionJudgment(confidence=0.85, reasoning="well-supported on retry"),
    ]

    def fake_reflect(output, input_):
        return judgments.pop(0)

    monkeypatch.setattr("src.reflection.self_healing_loop.reflect_on_output", fake_reflect)

    attempt_num = {"count": 0}

    def attempt():
        attempt_num["count"] += 1
        return f"attempt {attempt_num['count']} result"

    outcome = run_with_self_healing(attempt, describe_output=str, original_input="claim data")

    assert outcome["succeeded"] is True
    assert outcome["result"] == "attempt 2 result"
    assert [t["outcome"] for t in outcome["trace"]] == ["produced_output", "produced_output"]
    assert outcome["trace"][0]["confidence"] == 0.3
    assert outcome["trace"][1]["confidence"] == 0.85


def test_exits_explicitly_after_exhausting_retries_on_persistent_low_confidence(monkeypatch):
    monkeypatch.setattr(
        "src.reflection.self_healing_loop.reflect_on_output",
        lambda output, input_: ReflectionJudgment(confidence=0.1, reasoning="never confident"),
    )

    outcome = run_with_self_healing(
        lambda: "same result every time", describe_output=str, original_input="claim data"
    )

    assert outcome["succeeded"] is False
    assert len(outcome["trace"]) == MAX_RETRIES + 1  # explicit exit, does not loop forever


def test_exits_explicitly_after_exhausting_retries_on_persistent_tool_failure(monkeypatch):
    def always_fails():
        raise RuntimeError("tool permanently unavailable")

    outcome = run_with_self_healing(always_fails, describe_output=str, original_input="claim data")

    assert outcome["succeeded"] is False
    assert outcome["last_error"] == "tool permanently unavailable"
    assert len(outcome["trace"]) == MAX_RETRIES + 1


def test_reflect_on_output_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.setattr("src.llm.GEMINI_API_KEY", None)
    with pytest.raises(RuntimeError):
        reflect_on_output("some output", "some input")


def _claim() -> FlaggedClaim:
    return FlaggedClaim(
        claim_id="CLM-TEST",
        policy_number="POL-TEST",
        claimant_id="ENT-TEST",
        claim_type="auto_collision",
        claimed_amount=20000.0,
        incident_date="2026-01-01",
        narrative=ClaimNarrative(text="test"),
        flagged_reason="test",
    )


def test_signal_collection_live_wiring_invokes_self_healing_loop(monkeypatch):
    import src.graph.workers.signal_collection as mod

    calls = []

    def fake_run_with_self_healing(attempt_fn, describe_output, original_input):
        calls.append(original_input)
        return {
            "result": (
                {"fraud_rules": {}, "claim_history": {}, "policy_details": {}},
                SignalCollectionResult(fraud_signals=["mocked"], matched_fraud_rules=["mocked_rule"]),
            ),
            "succeeded": True,
            "trace": [],
            "last_error": None,
        }

    monkeypatch.setattr(mod, "run_with_self_healing", fake_run_with_self_healing)

    result = mod.signal_collection_node_live(ClaimInvestigationState(claim=_claim()))

    assert len(calls) == 1, "the node must call run_with_self_healing"
    assert result["signal_result"].fraud_signals == ["mocked"]


def test_signal_collection_live_falls_back_to_deterministic_rules_when_self_healing_fails(
    monkeypatch,
):
    """NFR-07 graceful degradation, exercised through the actual node: when
    the self-healing loop exhausts its retries, the live node falls back to
    the deterministic rule set rather than propagating a failure."""
    import src.graph.workers.signal_collection as mod

    def fake_run_with_self_healing(attempt_fn, describe_output, original_input):
        return {"result": None, "succeeded": False, "trace": [], "last_error": "simulated exhaustion"}

    monkeypatch.setattr(mod, "run_with_self_healing", fake_run_with_self_healing)

    claim = _claim()
    result = mod.signal_collection_node_live(ClaimInvestigationState(claim=claim))

    assert result["signal_result"] == mod.collect_signals(claim)
