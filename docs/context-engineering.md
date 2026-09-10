# Context Engineering

The four strategies (`docs/ref_doc.md` Section 3.3), mapped to where each
lives in this codebase.

## Write

State written by each worker is scoped to exactly the field that worker
owns (`src/graph/state.py`) — `signal_collection` writes `signal_result`,
`network_analysis` writes `network_result`, and so on. Nothing writes
outside its own field, so state accumulates without one worker's output
silently overwriting another's context. Longer-lived facts (beyond a single
graph run) are written to the tiered memory layer (`src/memory/`,
AC-06/AC-07) rather than kept only in graph state, which is scoped to one
claim's run.

## Select

Each worker's node function reads only the state fields it needs, not the
whole accumulated state object — `evidence_summary_node` reads
`signal_result` and `network_result`, not the claim's raw narrative or the
eventual referral decision. Once workers are Gemini-backed (Phase 3 upgrade,
`plan.md` Section 1a), this becomes the boundary that decides what actually
goes into that worker's prompt — the full state is available in Python, but
only the selected fields are serialized into context sent to the model.

## Compress

`src/context/summarization_middleware.py` (Gemini-backed) compresses long
threads before they reach a node's context window (NFR-08) — see that
file's own note on live-verification status. `evidence_summary` is itself a
compression step in miniature: it reduces two workers' full structured
output down to one risk level and a short narrative, which is what the
referral/clearance step actually consumes rather than re-reading the raw
signal and network results.

## Isolate

`src/context/quarantine.py` (NFR-03) is the one place claim narrative text
is allowed to enter a prompt-shaped context — always inside a fixed, labeled
boundary, never concatenated in unmarked. See that module's docstring and
`tests/test_quarantine.py` for the adversarial-narrative proof. This is
distinct from `select` above: isolation is about *how* untrusted content is
represented once it's included, not about whether to include it.
