"""AC-06: tiered memory (short-term working + long-term/semantic) recalls a
fact from an earlier turn."""

from src.graph.build_graph import build_graph, run_claim
from src.graph.state import ClaimInvestigationState, ClaimNarrative, FlaggedClaim
from src.memory import long_term_store, short_term


def test_recall_returns_none_for_an_unknown_key():
    short_term.clear_session("session-a")
    assert short_term.recall("session-a", "risk_note") is None


def test_recall_returns_a_fact_remembered_earlier_in_the_session():
    short_term.clear_session("session-b")
    short_term.remember("session-b", "risk_note", "claimant linked to SHOP-SYN-19")
    assert short_term.recall("session-b", "risk_note") == "claimant linked to SHOP-SYN-19"


def test_recall_returns_the_most_recent_value_for_a_repeated_key():
    short_term.clear_session("session-c")
    short_term.remember("session-c", "risk_note", "first note")
    short_term.remember("session-c", "risk_note", "second note")
    assert short_term.recall("session-c", "risk_note") == "second note"


def test_sessions_do_not_leak_facts_into_each_other():
    short_term.clear_session("session-d")
    short_term.clear_session("session-e")
    short_term.remember("session-d", "risk_note", "only in d")
    assert short_term.recall("session-e", "risk_note") is None


def test_session_facts_lists_everything_remembered_in_order():
    short_term.clear_session("session-f")
    short_term.remember("session-f", "a", 1)
    short_term.remember("session-f", "b", 2)
    facts = short_term.session_facts("session-f")
    assert [f["key"] for f in facts] == ["a", "b"]


def test_long_term_store_recalls_a_fact_by_semantic_similarity(tmp_path):
    """Proves semantic recall, not just exact-string lookup: the query
    wording differs from the stored fact's wording."""
    collection = long_term_store.open_store(db_path=str(tmp_path / "chroma_test"))
    long_term_store.write_fact(
        collection,
        session_id="session-g",
        fact_text="claimant ENT-SYN-4471 was linked to repair shop SHOP-SYN-19 on a prior claim",
        importance=0.9,
    )

    results = long_term_store.recall(collection, "what shop was ENT-SYN-4471 connected to?")

    assert results
    assert "SHOP-SYN-19" in results[0]["text"]


def test_investigating_a_claim_through_the_graph_writes_a_memory_fact():
    """End-to-end proof that the *pipeline* calls write_fact(), not just
    that write_fact() itself works in isolation (the test above only
    proves the latter — this was the actual gap: the memory system was
    fully built and tested, but nothing in the graph ever called it, so a
    real investigation never made the system remember anything). Uses the
    real default store (same one the CLI/Streamlit use — the graph nodes
    don't accept a db_path override, matching how AC-09's MCP-backed
    workers are tested against real infrastructure rather than a mock)."""
    claim = FlaggedClaim(
        claim_id="CLM-SYN-TEST-MEMORY-WIRING",
        policy_number="POL-SYN-TEST",
        claimant_id="ENT-SYN-TEST-MEMORY-WIRING",
        claim_type="auto_collision",
        claimed_amount=1000.0,
        incident_date="2026-01-01",
        narrative=ClaimNarrative(text="test claim for memory-wiring verification"),
        flagged_reason="test",
    )

    app = build_graph(live=False)
    result = run_claim(app, ClaimInvestigationState(claim=claim))

    collection = long_term_store.open_store()
    stored = collection.get(ids=[f"outcome-{claim.claim_id}"])

    assert stored["ids"] == [f"outcome-{claim.claim_id}"]
    assert claim.claim_id in stored["documents"][0]
    assert result.referral_decision.action.value in stored["documents"][0]
