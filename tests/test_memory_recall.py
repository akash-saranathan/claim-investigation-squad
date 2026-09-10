"""AC-06: tiered memory (short-term working) recalls a fact from an earlier
turn within the same session."""

from src.memory import short_term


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
