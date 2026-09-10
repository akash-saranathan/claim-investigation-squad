"""AC-12: reflection / self-healing loop.

`reflect_on_output` itself needs a live Gemini call (tested only for its
no-API-key guard here, same pattern as the other live-call modules). The
loop mechanics — retry on exception, retry on low confidence, the explicit
exit condition after max_retries — are fully deterministic and tested here
with `reflect_on_output` monkeypatched to canned judgments, so no API key
or live call is needed to prove the control flow is correct. The genuine
live-model confidence behavior is proven separately in
`evidence/phase4_reflection_trace.md`.
"""

import pytest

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
