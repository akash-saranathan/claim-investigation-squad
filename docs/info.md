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

## Phase 2 — LangGraph Core — IN PROGRESS

**What this phase is for:** building the actual graph — the shared data
structure that flows through the system, the supervisor that routes a claim
to the right specialist, the specialists themselves, the branching logic, and
the ability to pause/resume an investigation.

**Branch:** `feature/langgraph-core` (off `feature/business-case`)

**Files created so far:**

| File | What it contains | Status |
|---|---|---|
| `pyproject.toml` | One-line pytest config so tests can `import` project code from the repo root regardless of which folder pytest is run from. | done |
| `src/graph/state.py` | The typed "state" object (AC-01) — the single structured record that gets passed from node to node as a claim moves through the graph. Defines: the claim itself, its (untrusted) narrative text, and empty slots for each worker's output (signal-collection result, network-analysis result, evidence summary, referral decision) that get filled in as the graph runs. | written, not yet test-verified |
| `tests/test_state.py` | Automated checks proving the state object works as intended: a fresh state starts with worker fields empty, a claim missing a required field is rejected outright (this is what "structured/validated" means in practice), and narrative text defaults to untrusted. | written, not yet run (waiting on the Python environment below) |

**Still to build in this phase:** AC-02 (supervisor routes to the four
worker agents), AC-03 (conditional/branching edges), AC-04 (structured
validation at every node handoff — partly already in place via the state
model, needs a dedicated test), AC-05 (checkpointer for pause/resume). These
are being done one at a time, each with its own test, rather than all at once.

**Separately — Python environment setup (supporting infrastructure, not an
AC/NFR itself):** a virtual environment (`venv/`) is being created at the
repo root and populated with everything in `requirements.txt`, so the tests
above can actually be executed. `venv/` itself is git-ignored and never
committed — only the code that depends on it is.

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
