# Single-vs-Multi-Agent Decision & Framework Choice

This document is the committed rationale required by NFR-06 (the
single-vs-multi-agent decision and framework choice must be documented with
rationale).

## 1. Decision: multi-agent, supervisor-routed

A flagged claim investigation splits into subtasks that draw on different
tools and produce different kinds of output: pulling claim history and
applicable fraud rules, checking for shared entities across prior claims,
summarizing the collected evidence, and drafting a referral or clearance. A
single agent handling all four responsibilities in one prompt would need to
carry every tool definition and every intermediate artifact in one context
window for the whole run, which works against the context-engineering goals
in this project (write/select/compress/isolate, `docs/context-engineering.md`
once Phase 3 lands) — a single large context makes selective compression and
isolation of untrusted narrative text harder to reason about, because
everything is mixed into one thread.

A supervisor routing to specialized workers keeps each worker's context
scoped to its subtask (signal collection, network analysis, evidence
summary, referral), makes conditional routing explicit and testable
(AC-03) rather than implicit in a single agent's judgment, and lets each
worker's output be validated as a structured object at a clear handoff
boundary (AC-04) instead of parsed out of one long transcript.

The rubric's own evaluation criteria (`docs/ref_doc.md` Section 9) score
graph topology, conditional routing, and multi-agent orchestration as
separate, sizeable categories — reinforcing that a supervisor + worker
topology is the intended shape of this solution, not only a design
preference.

## 2. Framework choice: LangGraph

LangGraph is the required framework (`docs/ref_doc.md` Section 4) and is used
as the sole orchestration layer for this project. It provides three things a
hand-rolled state machine would otherwise require reimplementing:

- An explicit typed state object passed between nodes (AC-01), rather than an
  ad hoc dictionary threaded through function calls.
- Conditional edges evaluated against that state (AC-03), so routing logic is
  declarative and inspectable rather than buried in an agent's free-text
  reasoning.
- A pluggable checkpointer (`langgraph-checkpoint-sqlite`) giving pause/resume
  for free (AC-05), which a single-agent chat loop would need custom
  persistence code to match.

CrewAI is listed as an optional comparison framework in
`docs/ref_doc.md` Section 4. It is not used as the primary framework here
because its crew/task abstraction is oriented around role-played agents
handing off natural-language task descriptions, whereas this project's
priority is typed state and structured validation at every handoff boundary —
LangGraph's explicit graph and state-schema model fits that requirement more
directly. A CrewAI-based single-agent or alternative-topology comparison run
is listed as a Good-to-Have (`docs/ref_doc.md` Section 8.2) rather than part
of the mandatory build.
