"""AC-11: agentic-RAG tool.

Only the non-live parts run here: the retrieval index itself (local
embeddings, deterministic enough for a fixed 5-document corpus) and that
the decision step refuses to run without a real API key. The actual
agent-decides-to-call-or-not behavior needs a live Gemini call and is
proven separately in `evidence/phase4_rag_decision_trace.md` — deliberately
not tested here with a mocked response, same reasoning as
`tests/test_summarization_middleware.py`.

`test_evidence_summary_live_wiring_invokes_rag_decision` below is different
in kind from the others: it proves the *pipeline* calls
`decide_and_lookup_typology()`, not just that the function works in
isolation. This was a real gap (same pattern as AC-06's memory-wiring gap,
see `docs/info.md`) — the function was built and live-verified, but nothing
in `src/graph/` ever called it until this fix.
"""

import pytest

from src.graph.state import (
    ClaimInvestigationState,
    ClaimNarrative,
    EvidenceSummary,
    FlaggedClaim,
    NetworkAnalysisResult,
    RiskLevel,
    SignalCollectionResult,
)
from src.rag.fraud_indicator_index import search
from src.rag.rag_tool import decide_and_lookup_typology, fraud_typology_lookup


def test_search_finds_the_matching_typology_for_a_rapid_claim_query(tmp_path):
    results = search(
        "claim filed right after the policy was purchased",
        top_k=1,
        db_path=str(tmp_path / "rag_index_test"),
    )
    assert results[0]["id"] == "rapid_policy_claim"


def test_search_finds_the_matching_typology_for_a_repeat_claimant_query(tmp_path):
    results = search(
        "same repair shop appears across several different claimants",
        top_k=1,
        db_path=str(tmp_path / "rag_index_test"),
    )
    assert results[0]["id"] == "repeat_claimant_pattern"


def test_fraud_typology_lookup_tool_returns_nonempty_text():
    # Uses the default db_path (chroma_rag_db/ at repo root, git-ignored) —
    # this is the same index the tool uses in real operation.
    result = fraud_typology_lookup.invoke({"query": "documentation missing from a theft claim"})
    assert isinstance(result, str)
    assert len(result) > 0


def test_decide_and_lookup_typology_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.setattr("src.llm.GEMINI_API_KEY", None)
    with pytest.raises(RuntimeError):
        decide_and_lookup_typology("some evidence summary text")


class _FakeStructuredLLM:
    def __init__(self, canned_result):
        self._canned = canned_result

    def invoke(self, messages):
        return self._canned


class _FakeLLM:
    def __init__(self, canned_result):
        self._canned = canned_result

    def with_structured_output(self, schema):
        return _FakeStructuredLLM(self._canned)


def test_evidence_summary_live_wiring_invokes_rag_decision(monkeypatch):
    import src.graph.workers.evidence_summary as mod

    canned_summary = EvidenceSummary(summary_text="base summary text", risk_level=RiskLevel.HIGH)
    monkeypatch.setattr(mod, "get_llm", lambda: _FakeLLM(canned_summary))

    rag_calls = []

    def fake_decide(summary_text):
        rag_calls.append(summary_text)
        return {
            "called_tool": True,
            "lookup_result": "MOCKED_TYPOLOGY_REFERENCE_TEXT",
            "tool_call_args": {"query": "mocked"},
        }

    monkeypatch.setattr(mod, "decide_and_lookup_typology", fake_decide)

    claim = FlaggedClaim(
        claim_id="CLM-TEST",
        policy_number="POL-TEST",
        claimant_id="ENT-TEST",
        claim_type="auto_collision",
        claimed_amount=20000.0,
        incident_date="2026-01-01",
        narrative=ClaimNarrative(text="test"),
        flagged_reason="test",
    )
    state = ClaimInvestigationState(
        claim=claim,
        signal_result=SignalCollectionResult(fraud_signals=["x"], matched_fraud_rules=["y"]),
        network_result=NetworkAnalysisResult(),
    )

    result = mod.evidence_summary_node_live(state)

    assert rag_calls == ["base summary text"], "the node must call decide_and_lookup_typology"
    assert "MOCKED_TYPOLOGY_REFERENCE_TEXT" in result["evidence_summary"].summary_text
