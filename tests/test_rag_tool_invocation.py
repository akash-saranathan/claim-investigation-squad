"""AC-11: agentic-RAG tool.

Only the non-live parts run here: the retrieval index itself (local
embeddings, deterministic enough for a fixed 5-document corpus) and that
the decision step refuses to run without a real API key. The actual
agent-decides-to-call-or-not behavior needs a live Gemini call and is
proven separately in `evidence/phase4_rag_decision_trace.md` — deliberately
not tested here with a mocked response, same reasoning as
`tests/test_summarization_middleware.py`.
"""

import pytest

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
