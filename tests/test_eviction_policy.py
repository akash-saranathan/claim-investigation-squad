"""AC-08: memory eviction / importance policy."""

from src.memory.eviction_policy import (
    IMPORTANCE_KEEP_THRESHOLD,
    TTL_SECONDS,
    is_expired,
    select_evictions,
)

NOW = 1_700_000_000.0


def test_entry_within_ttl_is_not_expired_regardless_of_importance():
    assert is_expired(written_at=NOW - 10, importance=0.1, now=NOW) is False


def test_entry_past_ttl_with_low_importance_is_expired():
    written_at = NOW - TTL_SECONDS - 1
    assert is_expired(written_at=written_at, importance=0.1, now=NOW) is True


def test_entry_past_ttl_with_high_importance_is_retained():
    written_at = NOW - TTL_SECONDS - 1
    assert is_expired(written_at=written_at, importance=IMPORTANCE_KEEP_THRESHOLD, now=NOW) is False


def test_entry_exactly_at_ttl_boundary_is_not_yet_expired():
    written_at = NOW - TTL_SECONDS
    assert is_expired(written_at=written_at, importance=0.0, now=NOW) is False


def test_select_evictions_returns_only_expired_low_importance_entries():
    entries = [
        {"id": "recent", "written_at": NOW - 10, "importance": 0.1},
        {"id": "old_low_importance", "written_at": NOW - TTL_SECONDS - 100, "importance": 0.2},
        {"id": "old_high_importance", "written_at": NOW - TTL_SECONDS - 100, "importance": 0.9},
    ]

    evicted = select_evictions(entries, now=NOW)

    assert [e["id"] for e in evicted] == ["old_low_importance"]
