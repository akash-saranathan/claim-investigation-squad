"""Memory eviction / importance policy (AC-08): TTL combined with
importance-weighted retention.

An entry is evicted once it is older than `TTL_SECONDS`, unless its
`importance` meets or exceeds `IMPORTANCE_KEEP_THRESHOLD` — a high-importance
fact (e.g. a confirmed SIU referral) survives past TTL; a low-importance one
(e.g. a routine clearance note) does not. Documented further in
`docs/memory-policy.md`.
"""

import time

TTL_SECONDS = 30 * 24 * 60 * 60  # 30 days
IMPORTANCE_KEEP_THRESHOLD = 0.8


def is_expired(written_at: float, importance: float, now: float | None = None) -> bool:
    now = time.time() if now is None else now
    age = now - written_at
    if age <= TTL_SECONDS:
        return False
    return importance < IMPORTANCE_KEEP_THRESHOLD


def select_evictions(entries: list[dict], now: float | None = None) -> list[dict]:
    """`entries`: dicts each carrying at least `written_at` (epoch seconds)
    and `importance` (0.0-1.0). Returns the subset that should be evicted."""
    now = time.time() if now is None else now
    return [e for e in entries if is_expired(e["written_at"], e["importance"], now=now)]
