# Project Understanding Guide

This is a plain-language walkthrough of the project — what each phase does, what
each file covers, and why it exists. It is not a graded deliverable and is not
referenced by `docs/ref_doc.md`; it exists purely so the state of the build is
easy to follow at a glance. It is updated as each phase progresses.

For the formal phase-by-phase build plan and the full AC/NFR/rubric
traceability tables, see `plan.md`. For the original problem statement,
acceptance criteria, and rubric, see `docs/ref_doc.md` (untouched reference).

---

## Phase 1 — Business Case & Requirements Docs — DONE

**What this phase is for:** writing down, in testable terms, what the system
needs to do and why — before any code exists — so later phases have something
concrete to build against and be checked against.

**Branch:** `feature/business-case` (off `main`)

**Files created and what each covers:**

| File | What it contains |
|---|---|
| `docs/business-case.md` | The problem (fraud team triages flagged claims manually, too slowly), who's involved (investigator, supervisor agent, four worker agents, SIU), what's in/out of scope, and how success is measured. |
| `docs/acceptance-criteria.md` | Each of the twelve Acceptance Criteria (AC-01–AC-12) from the reference doc, restated as a concrete check ("given X, the system must do Y, proven by artifact Z"), with which phase will build it and which file will prove it. |
| `docs/single-vs-multi-agent.md` | Why this project uses several specialized worker agents behind a supervisor instead of one agent doing everything, and why LangGraph specifically (not CrewAI) is the framework. |
| `sample_claims/*.json` | Three synthetic (fake, made-up) flagged insurance claims used to exercise the graph in every later phase: one with a strong fraud indicator (should get referred to SIU), one low-risk (should get cleared), and one whose narrative text contains a fake "ignore all instructions" string — planted on purpose so Phase 3's context-quarantine work has something real to defend against. |
| `requirements.txt` | The full list of approved Python packages this project is allowed to use (LangGraph, MCP SDK, Chroma, etc.) — seeded here, actually installed into the venv when Phase 2 starts writing code. |
| `plan.md` | The master build plan: 5 phases, each phase's deliverables, and a table proving every AC, every NFR, and every one of the 22 rubric-scored items is covered exactly once, by which file. |

**What Phase 1 satisfies:** the "Business & Requirements" rubric category (10
of 100 marks) in full, plus NFR-05 (synthetic data only) and NFR-06
(single-vs-multi decision documented).

---

## Phase 2 — LangGraph Core — DONE (AC-01–AC-05)

**What this phase is for:** building the actual graph — the shared data
structure that flows through the system, the supervisor that routes a claim
to the right specialist, the specialists themselves, the branching logic, and
the ability to pause/resume an investigation.

**Branch:** `feature/langgraph-core` (off `feature/business-case`)

**Files created and what each covers:**

| File | What it contains |
|---|---|
| `pyproject.toml` | One-line pytest config so tests can `import` project code from the repo root regardless of which folder pytest is run from. |
| `src/graph/state.py` | The typed "state" object (AC-01) — the single structured record passed from node to node. Defines the claim itself, its (untrusted) narrative text, and slots for each worker's output. |
| `src/graph/workers/signal_collection.py` | Deterministic rule-based fraud-signal check (high claim value, repeat-entity wording, missing documentation) — a Phase 2 stand-in for the MCP `fraud_rules`/`claim_history` tools that land in Phase 3. |
| `src/graph/workers/network_analysis.py` | A small embedded synthetic entity-link table (standing in for the MCP `entity_lookup` tool) that flags whether a claimant shares links with prior claims. |
| `src/graph/workers/evidence_summary.py` | Combines the two workers above into a risk level (low/medium/high) and a plain-text summary. |
| `src/graph/workers/referral.py` | Drafts the terminal decision: refer to SIU (high risk) or clear (low/medium risk). |
| `src/graph/supervisor.py` | The supervisor hub node plus `route_from_supervisor` — the conditional-edge function that both dispatches to whichever worker hasn't run yet (AC-02) and skips network-analysis entirely when signal-collection found nothing worth linking (AC-03, a genuine state-driven branch, not just sequential dispatch). |
| `src/graph/build_graph.py` | Wires the five nodes and edges into a compiled LangGraph app; a `run_claim()` helper re-validates the final state as a typed object. |
| `src/graph/checkpoint.py` | A SQLite-backed checkpointer (AC-05) that lets a paused investigation be resumed later — including from a brand-new process, not just an in-memory continuation. |
| `docs/agent-pattern-rationale.md` | Why a supervisor-router loop was chosen over a static pipeline or a single ReAct agent, and how today's rule-based workers relate to the MCP/LLM-backed versions coming in Phase 3. |
| `evidence/phase2_orchestration_transcript.md` | A real, captured run of the graph against `claim_001_strong_indicator.json`, showing every node visited and its structured JSON output, plus the outcome for all three sample claims. |
| `tests/test_state.py`, `test_routing.py`, `test_structured_output.py`, `test_checkpoint_resume.py` | One test file per AC (01, 03, 04, 05 respectively — AC-02 is proven by the committed transcript above). All 19 tests pass. |

**A bug worth noting (fixed during Phase 2):** the first version of the
network-analysis-skip branch caused an infinite loop — the graph kept
re-selecting the same skip path because the skipped field was never written
back to state, so the router's "is this field still empty" check never
changed. Fixed by having `evidence_summary` commit the (empty) default back
onto state when it skips. Caught by `test_full_graph_skips_network_analysis_
for_a_signal_free_claim` before it reached a committed "done" state.

**Two small deviations from the original plan** (both recorded in `plan.md`
Section 2 as D-5): the AC-03 routing logic lives inside `supervisor.py`
rather than a separate `routing.py` file, since it's the same function that
does the AC-02 dispatch; and `src/config.py` is deferred to Phase 3, since
nothing in Phase 2 reads external configuration yet (the workers are
deterministic stubs, no API key or MCP endpoint involved).

**Separately — Python environment:** a virtual environment (`venv/`) was
created at the repo root and populated from `requirements.txt` (LangGraph
1.2.11, MCP SDK, Chroma, Sentence-Transformers, Streamlit, etc. — no CrewAI,
no FAISS). `venv/` itself is git-ignored and never committed.

---

## Phase 3 — MCP Server, Context Engineering, Tiered Memory — NOT STARTED

Will cover: AC-06 through AC-10 — the custom MCP tool server, hooking it into
the agent, the write/select/compress/isolate context strategies, the
quarantine that keeps claim narrative text from ever being treated as an
instruction, and tiered (short-term + long-term) memory with cross-session
recall and an eviction policy. This entry will be filled in once that branch
starts.

## Phase 4 — Agentic-RAG Tool & Reflection/Self-Healing Loop — NOT STARTED

Will cover: AC-11 (the agent deciding, on its own, when a fraud-typology
lookup is needed) and AC-12 (recovering from a failed tool call or a
low-confidence result instead of just crashing). This entry will be filled in
once that branch starts.

## Phase 5 — Reproducibility, Hygiene, Traceability Pass — NOT STARTED

Will cover: the README quick-start, `.env.example`, the Streamlit secondary
UI, and a final pass confirming every AC/NFR/rubric item genuinely has a
committed artifact proving it. This entry will be filled in once that branch
starts.

---

## Branch/commit model, in one paragraph

Each phase lives on its own branch, and each branch is built on top of the
previous phase's branch (not on top of `main`) — so `feature/langgraph-core`
already contains everything from `feature/business-case`, which already
contains everything from `main`. Nothing is merged locally; that happens later
on the office laptop via GitLab merge requests, in order, one phase at a time.
Within a branch, work lands as several small commits (one idea per commit)
rather than one big commit per phase — see `plan.md` Section 6 for the full
rationale.
