"""Checkpointer configuration for pause/resume (AC-05).

Wraps `SqliteSaver` with a serializer that explicitly allow-lists this
project's own Pydantic state types, so the checkpoint file can be
deserialized on a future LangGraph version without triggering the
"unregistered type" deprecation warning (which becomes a hard error once
`LANGGRAPH_STRICT_MSGPACK` is enforced by default upstream).
"""

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

_ALLOWED_STATE_TYPES = [
    ("src.graph.state", "ClaimNarrative"),
    ("src.graph.state", "FlaggedClaim"),
    ("src.graph.state", "SignalCollectionResult"),
    ("src.graph.state", "NetworkAnalysisResult"),
    ("src.graph.state", "EvidenceSummary"),
    ("src.graph.state", "ReferralDecision"),
    ("src.graph.state", "RiskLevel"),
    ("src.graph.state", "ReferralAction"),
]


@contextmanager
def sqlite_checkpointer(db_path: str) -> Iterator[SqliteSaver]:
    """Yields a SqliteSaver backed by `db_path`, closing the connection on exit.

    A fresh call with the same `db_path` (e.g. in a new process) reconnects
    to the same persisted checkpoints — this is what makes pause/resume
    survive a restart rather than only an in-memory continuation.
    """
    conn = sqlite3.connect(db_path, check_same_thread=False)
    serde = JsonPlusSerializer(allowed_msgpack_modules=_ALLOWED_STATE_TYPES)
    saver = SqliteSaver(conn, serde=serde)
    saver.setup()
    try:
        yield saver
    finally:
        conn.close()
