"""Short-term working memory (AC-06): per-session, in-process, not persisted.

Facts recalled within the same session/process — the fast, cheap tier.
Cross-session recall is the long-term store's job (`long_term_store.py`,
AC-07), which is what actually survives a restart.
"""

from collections import defaultdict
from typing import Any

_STORE: dict[str, list[dict[str, Any]]] = defaultdict(list)


def remember(session_id: str, key: str, value: Any) -> None:
    _STORE[session_id].append({"key": key, "value": value})


def recall(session_id: str, key: str) -> Any | None:
    """Returns the most recently remembered value for `key`, or None."""
    for entry in reversed(_STORE.get(session_id, [])):
        if entry["key"] == key:
            return entry["value"]
    return None


def session_facts(session_id: str) -> list[dict[str, Any]]:
    return list(_STORE.get(session_id, []))


def clear_session(session_id: str) -> None:
    _STORE.pop(session_id, None)
