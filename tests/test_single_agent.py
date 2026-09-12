"""Good-to-Have (docs/ref_doc.md Section 8.2): single-agent comparison variant.

Mocked at the same module boundary `tests/test_rag_tool_invocation.py` uses
for `evidence_summary_node_live` — no live Gemini/MCP calls here. The actual
end-to-end behavior (real tool calls, real structured output) is proven
separately in `evidence/gth_single_vs_multi_comparison.md`.

What's specifically under test is the fix for a real bug found during live
verification: `create_react_agent`'s built-in `response_format` mechanism
makes its final structured-output request with the model's own turn
prefilled, which `gemini-3.5-flash-lite` rejects ("the final request turn
must be a user message or a function response"). The fix decouples
structured extraction into a separate call whose final message is a fresh
HumanMessage — these tests confirm that shape, not just that some structured
result comes back.
"""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.graph.state import (
    ClaimNarrative,
    EvidenceSummary,
    FlaggedClaim,
    NetworkAnalysisResult,
    ReferralAction,
    ReferralDecision,
    RiskLevel,
    SignalCollectionResult,
)
from src.single_agent.investigate import SingleAgentResult, investigate_single_agent


class _FakeReactAgent:
    def __init__(self, transcript):
        self._transcript = transcript
        self.ainvoke_calls = []

    async def ainvoke(self, input_):
        self.ainvoke_calls.append(input_)
        return {"messages": [*input_["messages"], *self._transcript]}


class _FakeStructuredLLM:
    def __init__(self, canned_result):
        self._canned = canned_result
        self.invoke_calls = []

    async def ainvoke(self, messages):
        self.invoke_calls.append(messages)
        return self._canned


class _FakeLLM:
    def __init__(self, canned_result):
        self._canned = canned_result
        self.created_extractors = []

    def with_structured_output(self, schema):
        extractor = _FakeStructuredLLM(self._canned)
        self.created_extractors.append(extractor)
        return extractor


def _make_claim() -> FlaggedClaim:
    return FlaggedClaim(
        claim_id="CLM-TEST",
        policy_number="POL-TEST",
        claimant_id="ENT-TEST",
        claim_type="auto_collision",
        claimed_amount=20000.0,
        incident_date="2026-01-01",
        narrative=ClaimNarrative(text="test narrative"),
        flagged_reason="test",
    )


def _canned_result() -> SingleAgentResult:
    return SingleAgentResult(
        signal_result=SignalCollectionResult(fraud_signals=["x"], matched_fraud_rules=["y"]),
        network_result=NetworkAnalysisResult(),
        evidence_summary=EvidenceSummary(summary_text="summary", risk_level=RiskLevel.LOW),
        referral_decision=ReferralDecision(action=ReferralAction.CLEAR, rationale="fine"),
    )


def test_create_react_agent_is_called_without_response_format(monkeypatch):
    import src.single_agent.investigate as mod

    captured_kwargs = {}

    def fake_create_react_agent(model, tools, **kwargs):
        captured_kwargs.update(kwargs)
        return _FakeReactAgent([AIMessage(content="investigation done")])

    monkeypatch.setattr(mod, "create_react_agent", fake_create_react_agent)
    monkeypatch.setattr(mod, "get_llm", lambda: _FakeLLM(_canned_result()))
    monkeypatch.setattr(mod, "get_mcp_tools", _async_return([]))

    investigate_single_agent(_make_claim())

    assert "response_format" not in captured_kwargs, (
        "response_format must not be passed to create_react_agent — that's "
        "exactly the mechanism that fails against gemini-3.5-flash-lite"
    )


def test_extraction_calls_final_message_is_a_fresh_human_message(monkeypatch):
    import src.single_agent.investigate as mod

    fake_agent = _FakeReactAgent([AIMessage(content="investigation done, no more tools needed")])
    monkeypatch.setattr(mod, "create_react_agent", lambda model, tools, **kw: fake_agent)

    fake_llm = _FakeLLM(_canned_result())
    monkeypatch.setattr(mod, "get_llm", lambda: fake_llm)
    monkeypatch.setattr(mod, "get_mcp_tools", _async_return([]))

    investigate_single_agent(_make_claim())

    assert len(fake_agent.ainvoke_calls) == 1, "the ReAct loop must run exactly once per claim"

    react_messages = fake_agent.ainvoke_calls[0]["messages"]
    assert isinstance(react_messages[0], SystemMessage)
    assert isinstance(react_messages[1], HumanMessage)

    assert len(fake_llm.created_extractors) == 1
    extraction_messages = fake_llm.created_extractors[0].invoke_calls[0]
    assert isinstance(extraction_messages[-1], HumanMessage), (
        "the structured-extraction call must end on a fresh HumanMessage, "
        "not a prefilled model turn — that's the exact condition "
        "gemini-3.5-flash-lite rejected before this fix"
    )


def test_investigate_single_agent_returns_the_structured_result(monkeypatch):
    import src.single_agent.investigate as mod

    fake_agent = _FakeReactAgent([AIMessage(content="done")])
    monkeypatch.setattr(mod, "create_react_agent", lambda model, tools, **kw: fake_agent)

    canned = _canned_result()
    monkeypatch.setattr(mod, "get_llm", lambda: _FakeLLM(canned))
    monkeypatch.setattr(mod, "get_mcp_tools", _async_return([]))

    result = investigate_single_agent(_make_claim())

    assert result is canned
    assert isinstance(result, SingleAgentResult)


def _async_return(value):
    async def _inner():
        return value

    return _inner
