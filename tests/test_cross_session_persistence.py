"""AC-07: memory persists across sessions.

Proven with two independent store connections opened back-to-back: the
first writes a fact and is discarded entirely (no reference kept, nothing
shared in memory); the second is a brand-new `PersistentClient`/collection
object pointed at the same on-disk path. Since the second connection shares
no Python object state with the first, anything it recalls came from disk,
not from anything still resident in memory — that is the property AC-07
requires ("a new session, given only the persisted store, recalls a fact
written by a prior session").
"""

from src.memory.long_term_store import open_store, recall, write_fact

WRITE_FACT_TEXT = "claimant ENT-SYN-4471 was linked to repair shop SHOP-SYN-19 on a prior claim"
RECALL_QUERY = "what shop was ENT-SYN-4471 connected to?"


def test_a_new_session_recalls_a_fact_written_by_a_prior_session(tmp_path):
    db_path = str(tmp_path / "chroma_cross_session_test")

    print("--- session 1 (write) ---")
    session_1_store = open_store(db_path=db_path)
    write_fact(session_1_store, session_id="session-1", fact_text=WRITE_FACT_TEXT, importance=0.9)
    print(f"wrote fact: {WRITE_FACT_TEXT!r}")
    del session_1_store  # session 1 ends; nothing carries forward in memory

    print("--- session 2 (new store connection, same on-disk path) ---")
    session_2_store = open_store(db_path=db_path)
    facts = recall(session_2_store, RECALL_QUERY)
    print(f"recalled: {facts}")

    assert facts, "expected session 2 to recall the fact session 1 wrote"
    assert "SHOP-SYN-19" in facts[0]["text"]
    assert facts[0]["metadata"]["session_id"] == "session-1"
