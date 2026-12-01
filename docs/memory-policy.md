# Memory Policy

## Tiers (AC-06)

**Short-term working memory** (`src/memory/short_term.py`) — an in-process,
per-session store. Facts written during a session are recalled within that
same session, cheaply, without a similarity search. It does not survive a
process restart; that is intentional — it is the "scratch space" for a
single ongoing investigation, not the durable record of it.

**Long-term / semantic memory** (`src/memory/long_term_store.py`) — a
Chroma collection persisted to disk, with Sentence-Transformers embeddings.
Facts written here survive process restarts and are recalled by semantic
similarity, not just exact key lookup — this is what makes cross-session
recall (AC-07) possible: a new process, with no in-memory state at all, can
still reconnect to the same persisted collection and find a fact written by
an earlier session.

## Cross-session persistence (AC-07)

Proven by `tests/test_cross_session_persistence.py`: one call opens a store,
writes a fact, and closes it (simulating a session ending); a second,
independent call opens a *new* store instance against the same persisted
path and recalls the fact — proving persistence to disk, not just
in-process continuation. Output is committed at
`evidence/phase3_memory_cross_session_test_output.log`.

## Eviction / importance policy (AC-08)

`src/memory/eviction_policy.py` implements a TTL policy with an
importance-weighted override: an entry is evicted once it is older than
`TTL_SECONDS` (30 days), *unless* its `importance` (0.0-1.0) meets or
exceeds `IMPORTANCE_KEEP_THRESHOLD` (0.8), in which case it survives
regardless of age.

Rationale for TTL + importance rather than plain LRU: claim investigations
are not accessed on a predictable cadence (a case can sit untouched for
weeks between SIU follow-ups), so recency of *access* is a poor eviction
signal here — a high-importance fact (e.g. a confirmed SIU referral
rationale) should survive a quiet period, while a low-importance routine
note (e.g. "no prior claims found") is safe to let expire once stale. Pure
LRU would evict the important-but-dormant fact and keep low-value ones that
happen to have been touched recently.

`importance` values: workers/callers set this when writing a memory (a
confirmed high-risk finding gets a high importance score; a routine
low-risk clearance note gets a low one). The exact scoring rule for each
call site is documented at the call site, not centrally, since what counts
as "important" differs between a signal-collection finding and a referral
decision.

## LangMem's role — read-only insights, not the write/store path

`langmem` is in the approved stack (`docs/ref_doc.md` Section 4) but does
**not** back any of the tiers above. It was investigated for that role
first — LangMem's search/store-facing utilities
(`create_search_memory_tool`, `create_memory_store_manager`,
`ReflectionExecutor`) all require a `langgraph.store.base.BaseStore`, which
has no Chroma-backed implementation available, and adapting one would mean
writing a full custom storage adapter — more invasive than it's worth for
what AC-06/07/08 actually require, and it would risk needing to
re-verify their already-closed evidence.

Instead, LangMem is used for exactly one thing: `src/memory/
langmem_insights.py` wraps `langmem.create_memory_manager()` — a
standalone extraction pipeline with no store dependency at all — to power
the Streamlit UI's "Memory Insights (LangMem)" panel. Given a completed
investigation, it returns what an LLM considers worth remembering, in its
own words — separate from, and never written to, the real long-term store
above. This is illustrative and read-only: `write_fact()`, the eviction
policy, and cross-session persistence are entirely untouched, unaware this
feature exists. It costs one Gemini call per investigation, only when a
user explicitly clicks "Extract insights" — never triggered automatically.
