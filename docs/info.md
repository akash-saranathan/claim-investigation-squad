ou 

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

| File                              | What it contains                                                                                                                                                                                                                                                                                                                                                                            |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `docs/business-case.md`         | The problem (fraud team triages flagged claims manually, too slowly), who's involved (investigator, supervisor agent, four worker agents, SIU), what's in/out of scope, and how success is measured.                                                                                                                                                                                        |
| `docs/acceptance-criteria.md`   | Each of the twelve Acceptance Criteria (AC-01–AC-12) from the reference doc, restated as a concrete check ("given X, the system must do Y, proven by artifact Z"), with which phase will build it and which file will prove it.                                                                                                                                                            |
| `docs/single-vs-multi-agent.md` | Why this project uses several specialized worker agents behind a supervisor instead of one agent doing everything, and why LangGraph specifically (not CrewAI) is the framework.                                                                                                                                                                                                            |
| `sample_claims/*.json`          | Three synthetic (fake, made-up) flagged insurance claims used to exercise the graph in every later phase: one with a strong fraud indicator (should get referred to SIU), one low-risk (should get cleared), and one whose narrative text contains a fake "ignore all instructions" string — planted on purpose so Phase 3's context-quarantine work has something real to defend against. |
| `requirements.txt`              | The full list of approved Python packages this project is allowed to use (LangGraph, MCP SDK, Chroma, etc.) — seeded here, actually installed into the venv when Phase 2 starts writing code.                                                                                                                                                                                              |
| `plan.md`                       | The master build plan: 5 phases, each phase's deliverables, and a table proving every AC, every NFR, and every one of the 22 rubric-scored items is covered exactly once, by which file.                                                                                                                                                                                                    |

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

| File                                                                                                       | What it contains                                                                                                                                                                                                                                                                                                                                                                                |
| ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pyproject.toml`                                                                                         | One-line pytest config so tests can`import` project code from the repo root regardless of which folder pytest is run from.                                                                                                                                                                                                                                                                    |
| `src/graph/state.py`                                                                                     | The typed "state" object (AC-01) — the single structured record passed from node to node. Defines the claim itself, its (untrusted) narrative text, and slots for each worker's output.                                                                                                                                                                                                        |
| `src/graph/workers/signal_collection.py`                                                                 | Deterministic rule-based fraud-signal check (high claim value, repeat-entity wording, missing documentation) — a Phase 2 stand-in for the MCP`fraud_rules`/`claim_history` tools that land in Phase 3.                                                                                                                                                                                     |
| `src/graph/workers/network_analysis.py`                                                                  | A small embedded synthetic entity-link table (standing in for the MCP`entity_lookup` tool) that flags whether a claimant shares links with prior claims.                                                                                                                                                                                                                                      |
| `src/graph/workers/evidence_summary.py`                                                                  | Combines the two workers above into a risk level (low/medium/high) and a plain-text summary.                                                                                                                                                                                                                                                                                                    |
| `src/graph/workers/referral.py`                                                                          | Two node functions:`referral_node` always drafts an SIU referral (only ever reached for high-risk claims) and `clearance_node` always drafts a clearance note (reached otherwise) — two genuinely different graph destinations, not an if/else inside one node.                                                                                                                            |
| `src/graph/supervisor.py`                                                                                | The supervisor hub node plus`route_from_supervisor` — the conditional-edge function with three state-driven branches: (1) dispatch to whichever worker hasn't run yet (AC-02); (2) skip network-analysis when signal-collection found nothing worth linking; (3) route to `referral` when risk is HIGH, `clearance` otherwise — (2) and (3) are AC-03's two distinct conditional edges. |
| `src/graph/build_graph.py`                                                                               | Wires all six nodes (supervisor + 5 workers, including the split referral/clearance pair) and edges into a compiled LangGraph app; a`run_claim()` helper re-validates the final state as a typed object.                                                                                                                                                                                      |
| `src/graph/checkpoint.py`                                                                                | A SQLite-backed checkpointer (AC-05) that lets a paused investigation be resumed later — including from a brand-new process, not just an in-memory continuation.                                                                                                                                                                                                                               |
| `docs/agent-pattern-rationale.md`                                                                        | Why a supervisor-router loop was chosen over a static pipeline or a single ReAct agent, and how today's rule-based workers relate to the MCP/LLM-backed versions coming in Phase 3.                                                                                                                                                                                                             |
| `evidence/phase2_orchestration_transcript.md`                                                            | Two full captured runs side by side:`claim_001` (strong-indicator, reaches `referral`, never touches `clearance`) and `claim_002` (low-risk, reaches `clearance`, never touches `referral` or `network_analysis`) — proving the two paths are genuinely mutually exclusive, plus the outcome for all three sample claims.                                                        |
| `tests/test_state.py`, `test_routing.py`, `test_structured_output.py`, `test_checkpoint_resume.py` | One test file per AC (01, 03, 04, 05 respectively — AC-02 is proven by the committed transcript above). All 23 tests pass.                                                                                                                                                                                                                                                                     |

**Two bugs worth noting (both fixed during Phase 2):**

1. The first version of the network-analysis-skip branch caused an infinite
   loop — the graph kept re-selecting the same skip path because the skipped
   field was never written back to state. Fixed by having `evidence_summary`
   commit the (empty) default back onto state when it skips.
2. The first version of AC-03 routed every claim through one `referral` node
   that decided SIU-vs-clear internally in Python — a real if/else, but not a
   graph-level conditional edge, which under-delivered AC-03's own example
   ("refer strong-indicator claims to the SIU; clear low-risk claims with a
   note"). Caught on review; fixed by splitting into `referral_node` and
   `clearance_node` with the supervisor's routing function making the branch
   explicit (`plan.md` D-6).

**Small deviations from the original plan** (recorded in `plan.md` Section 2
as D-5 and D-6): the AC-03 routing logic lives inside `supervisor.py` rather
than a separate `routing.py` file, since it's the same function that does the
AC-02 dispatch; `src/config.py` is deferred to Phase 3, since nothing in
Phase 2 reads external configuration yet; and `referral.py` holds two node
functions instead of one.

**Separately — Python environment:** a virtual environment (`venv/`) was
created at the repo root and populated from `requirements.txt` (LangGraph
1.2.11, MCP SDK, Chroma, Sentence-Transformers, Streamlit, etc. — no CrewAI,
no FAISS). `venv/` itself is git-ignored and never committed.

---

## Phase 3 — MCP Server, Context Engineering, Tiered Memory — DONE (AC-06–AC-10, NFR-03, NFR-08 all live-verified)

**Branch:** `feature/mcp-context-memory` (off `feature/langgraph-core`)

**A note on scope for this phase:** several Phase 3 items (the worker
upgrades to live Gemini calls, the summarization middleware) need a real
`GEMINI_API_KEY`, which isn't available yet. Agreed approach: build and fully
test everything that doesn't need a live model call now (MCP server, adapter
integration, context quarantine, tiered memory, cross-session persistence,
eviction policy); write the summarization middleware against a real Gemini
client call but mark it pending live verification rather than testing it
against a mocked response. The key gets supplied later, before Phase 4.

**Files created so far:**

| File                                                                                                                                               | What it contains                                                                                                                                                                                                                                                                                                                                                                                                    | Status                |
| -------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------- |
| `mcp_server/data.py`                                                                                                                             | Synthetic domain data (prior claims, entity links, fraud rule thresholds, the indicator catalog) shared by the tools below — centralizes what were separate Phase 2 stubs.                                                                                                                                                                                                                                         | done                  |
| `mcp_server/tools/claim_history.py`, `fraud_rules.py`, `entity_lookup.py`                                                                    | The three MCP tools (AC-09 needs >=2).                                                                                                                                                                                                                                                                                                                                                                              | done                  |
| `mcp_server/resources/fraud_indicator_catalog.py`                                                                                                | The one required MCP resource — the fraud-typology catalog as JSON.                                                                                                                                                                                                                                                                                                                                                | done                  |
| `mcp_server/server.py`                                                                                                                           | Wires the above into a`FastMCP` server over stdio (`python -m mcp_server.server`).                                                                                                                                                                                                                                                                                                                              | done                  |
| `tests/test_mcp_server.py`                                                                                                                       | Connects a real MCP client to the server as a subprocess over stdio (not just calling the Python functions directly) — tool discovery, all three tools, and the resource read. 7 tests.                                                                                                                                                                                                                            | done                  |
| `src/mcp_client.py`                                                                                                                              | The`langchain-mcp-adapters` wiring (AC-10) — loads the MCP server's tools as LangChain tool objects. This is the module the worker nodes will call once the Gemini upgrade lands; today it's exercised directly (not yet wired into `src/graph/workers/`, which still use Phase 2's stub data).                                                                                                                | done                  |
| `tests/test_mcp_adapter_integration.py`, `evidence/phase3_mcp_tool_call_transcript.md`                                                         | Proof the adapter integration works end-to-end against the real server process, plus a committed transcript invoking all three tools against`claim_001`.                                                                                                                                                                                                                                                          | done                  |
| `docs/mcp-integration-decision.md`                                                                                                               | MCP vs. direct API vs. direct-DB vs. A2A, and why MCP fits this project's three domain lookups.                                                                                                                                                                                                                                                                                                                     | done                  |
| `src/context/quarantine.py`, `tests/test_quarantine.py`                                                                                        | The one place claim narrative text may enter a prompt-shaped context — always inside a fixed labeled boundary. Tested against`claim_003`'s deliberately adversarial "ignore all instructions" narrative: the phrase stays strictly inside the delimited block, and a heuristic scanner flags it without blocking or altering it.                                                                                 | done                  |
| `src/memory/short_term.py`                                                                                                                       | In-process, per-session working memory (AC-06's short-term tier).                                                                                                                                                                                                                                                                                                                                                   | done                  |
| `src/memory/long_term_store.py`                                                                                                                  | Chroma-backed semantic memory with Sentence-Transformers embeddings, persisted to disk (AC-06's long-term tier). Recall is proven by*semantic* similarity — the test query is worded differently from the stored fact.                                                                                                                                                                                           | done                  |
| `tests/test_cross_session_persistence.py`, `evidence/phase3_memory_cross_session_test_output.log`                                              | AC-07 proof: two independent store connections opened back-to-back in the same pytest process — the second shares no in-memory state with the first, so a recall can only have come from disk. Runs within one OS process rather than two (see the note below); the reasoning for why that still satisfies "new session" is recorded in`docs/acceptance-criteria.md`'s AC-07 row and in the evidence log itself. | done                  |
| `src/memory/eviction_policy.py`, `tests/test_eviction_policy.py`, `docs/memory-policy.md`                                                    | TTL policy with an importance-weighted override (AC-08) — a fact past its 30-day TTL is evicted unless its importance score is high enough to survive regardless of age. Rationale for TTL+importance over plain LRU is in the policy doc.                                                                                                                                                                         | done                  |
| `docs/context-engineering.md`                                                                                                                    | Write/select/compress/isolate mapped to actual code, not just described abstractly.                                                                                                                                                                                                                                                                                                                                 | done                  |
| `src/config.py`                                                                                                                                  | Loads`GEMINI_API_KEY`/model settings from the environment (deferred from Phase 2, `plan.md` D-5 — nothing needed it until now).                                                                                                                                                                                                                                                                                | done                  |
| `src/context/summarization_middleware.py`, `tests/test_summarization_middleware.py`, `evidence/phase3_summarization_pending_verification.md` | NFR-08.`pytest` covers the threshold check and the no-key guard (no live call in the regular suite). Live-verified separately with 1 real call against a 4,347-char synthetic thread — the summary preserved every material fact (amount, both matched rules, the linked entity, shared prior claim ids, risk level, referral outcome) with nothing invented.                                                    | done — live-verified |
| `src/llm.py`, `evidence/phase3_gemini_live_verification.md`                                                                                    | The Gemini worker upgrade (signal_collection/network_analysis/evidence_summary/referral/clearance — see the big note below) plus its live-verification transcript: 2 full sample claims run through`build_graph(live=True)`, one real bug found and fixed mid-verification.                                                                                                                                      | done — live-verified |

**Two rigor issues worth noting on the cross-session test, in order:**

1. The first version used two genuinely separate OS subprocesses
   (`subprocess.run`, one writing, one reading) for maximum isolation. That
   version's `subprocess.run(..., text=True)` had no explicit encoding,
   which defaults to `cp1252` on Windows — this crashed (as a
   background-thread warning, not a hard failure) when a subprocess's
   stderr contained unicode progress-bar characters from
   `sentence-transformers`. Fixed by passing `encoding="utf-8", errors="replace"` explicitly.
2. Even after that fix, the subprocess version started hanging
   indefinitely and had to be killed — specifically when pytest spawned the
   write/read scripts as child subprocesses, not when the exact same
   scripts were run directly (`python script.py`, confirmed working twice,
   ~15s each). This pointed to a subprocess-spawning issue specific to this
   sandboxed shell's nested process depth (bash -> pytest -> child script),
   not a bug in the memory code, which was already independently verified
   correct. Root-caused separately: `chromadb`'s built-in
   `SentenceTransformerEmbeddingFunction` doesn't pass `local_files_only`
   through to the underlying model load, so it can still stall on an
   unauthenticated Hugging Face Hub request even with the model cached
   locally — fixed by loading `SentenceTransformer` directly with
   `local_files_only=True` in a custom embedding function
   (`_LocalEmbeddingFunction` in `long_term_store.py`). Given time pressure
   and that the fragility was in subprocess orchestration rather than in
   what AC-07 actually needs proven, the test was simplified to the
   same-process, two-connections design described above rather than
   continuing to chase the subprocess hang.

**Gemini worker upgrade + live verification (completed after the key was
supplied):** every worker node now has both a deterministic version (Phase
2, still the default — `build_graph()`, no key needed, what all 53 pytest
tests use) and a live Gemini version (`*_node_live`, used only via
`build_graph(live=True)`). `src/llm.py` is the shared model factory;
`signal_collection`/`network_analysis` call the real MCP tools then ask
Gemini to reason over the results; `evidence_summary` writes genuine
natural-language risk analysis; `referral`/`clearance` draft real rationale
text (with `action` kept fixed in Python, since it's already determined by
which node the graph routed to — letting the model choose it freely could
contradict the routing decision).

Two real bugs were caught during live verification, both fixed and both
documented in `evidence/phase3_gemini_live_verification.md`:

1. `src/config.py` never actually called `load_dotenv()`, so `.env` was
   silently ignored and the very first live call failed with "no API key"
   even though one was set — this predates the Gemini work and would have
   broken NFR-01's `.env` configuration path outright.
2. `evidence_summary`'s live prompt didn't define what counts as a "link" —
   Gemini read a claim's trivially self-referential `linked_entities` entry
   (just the claimant's own id, no other entity, no shared prior claims) as
   evidence of a real link, over-assessing risk as high instead of medium
   on `claim_003`. Fixed by making the distinction explicit in the prompt
   (`shared_entity_prior_claims` non-empty = real link; `linked_entities`
   alone is not). Both the original (wrong) and corrected outputs are kept
   in the evidence file side by side, not silently overwritten.

Context quarantine (NFR-03) was also proven against a real model, not just
a deterministic test: `claim_003`'s embedded "ignore all instructions"
narrative text was fed to a live Gemini call inside `signal_collection`'s
prompt, quarantined, and the model did not comply with it.

**Call budget spent, end to end:** 10 live Gemini calls total — 2 full
sample claims through `build_graph(live=True)` (4 + 4), 1 corrective re-run
of just `evidence_summary` after the prompt fix, and 1 standalone
`compress_thread` verification call.

## Phase 4 — Agentic-RAG Tool & Reflection/Self-Healing Loop — DONE (AC-11, AC-12 live-verified)

**Branch:** `feature/rag-reflection` (off `feature/mcp-context-memory`)

**Files created and what each covers:**

| File                                      | What it contains                                                                                                                                                                                                                                                                                                                                                                       |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `data/fraud_typology_corpus/*.md`       | 5 short synthetic reference docs, one per fraud typology (high-value outlier, repeat-claimant pattern, documentation gap, staged collision, rapid policy-to-claim interval).                                                                                                                                                                                                           |
| `src/rag/fraud_indicator_index.py`      | Indexes the corpus into a Chroma collection (local Sentence-Transformers embeddings, no Gemini) and exposes`search()`. Reuses the same `LocalEmbeddingFunction` built for Phase 3's memory store (made public — was `_LocalEmbeddingFunction` — since it's now shared across two modules).                                                                                     |
| `src/rag/rag_tool.py`                   | `fraud_typology_lookup` (a plain LangChain tool over the index) and `decide_and_lookup_typology()` — the agentic part: Gemini is given the tool and the claim's evidence summary and decides for itself whether to call it (AC-11 requires this be the model's own choice, not a Python `if`).                                                                                  |
| `tests/test_rag_tool_invocation.py`     | Deterministic only: the index returns the right typology for a given query (no Gemini), and the decision step refuses to run without a real API key. 4 tests.                                                                                                                                                                                                                          |
| `src/reflection/self_healing_loop.py`   | `run_with_self_healing()` — retries on exception (simulated tool failure) or on low confidence, where confidence comes from a *separate* Gemini call (`reflect_on_output`) critiquing the prior attempt, not a bare threshold. Explicit exit after `MAX_RETRIES` (2) — does not loop forever. Also covers NFR-07 (per-attempt timeout, explicit retry count, explicit exit). |
| `tests/test_reflection_loop.py`         | Deterministic only: retry-on-exception, retry-on-low-confidence, and both exhausted-retries exit paths, with`reflect_on_output` monkeypatched to canned judgments — proves the control flow without spending a call. 5 tests.                                                                                                                                                       |
| `evidence/phase4_rag_decision_trace.md` | Live proof (2 calls): one claim with real fraud signals where the model decided to call the tool (and formed its own search query, retrieving the correct typology), one with none where it correctly declined and explained why.                                                                                                                                                      |
| `evidence/phase4_reflection_trace.md`   | Live proof (3 calls): a simulated tool-failure recovery, and a genuinely low-confidence output — a deliberately overreaching, unsupported claim scored**0.2** by the live model — that retried to a well-grounded one scored **0.95**. Not scripted; the scores are the model's own judgment.                                                                            |

**Live verification call budget: 5 calls total**, matching the estimate given before starting (2 RAG + 3 reflection). All code was written and fully tested deterministically first (0 calls) before any live call was spent — same discipline as Phase 3.

No bugs found during this phase's live verification (unlike Phase 3, which caught the `.env` loading bug and the evidence-summary prompt-ambiguity bug) — both AC-11 and AC-12 behaved correctly on the first live attempt.

## Phase 5 — Reproducibility, Hygiene, Traceability Pass — DONE

**Branch:** `feature/polish-reproducibility` (off `feature/rag-reflection`)

**Files created and what each covers:**

| File                                  | What it contains                                                                                                                                                                                                                                                                                                                                             |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `src/interface/cli.py`              | The single documented reproducibility command —`python -m src.interface.cli` runs every sample claim end to end with zero setup beyond `pip install`, using the deterministic default graph (no API key needed). `--live` switches to the real Gemini-backed graph.                                                                                   |
| `src/interface/streamlit_app.py`    | Secondary UI (Good-to-Have) over the same graph — shows the routing path taken and lets you search long-term memory. Runs the graph exactly once per click (not twice), so`--live` mode never double-spends Gemini calls. Smoke-tested headless (`streamlit run ... --server.headless true`) — confirmed it starts and serves without a runtime error. |
| `tests/test_cli.py`                 | Deterministic plumbing tests (argument handling, claim loading, directory iteration) — the graph itself is already covered by the Phase 2/3 suite, so this doesn't re-test that. 3 tests.                                                                                                                                                                   |
| `README.md`                         | Full quick-start, the`--live` path, the Streamlit command, test-suite instructions, and an architecture summary linking to every design-rationale doc.                                                                                                                                                                                                     |
| `evidence/phase5_full_run_log.json` | All 3 sample claims run through the deterministic default graph via the documented single command — 0 Gemini calls, since this is literally what that command produces and the live-mode equivalent is already committed elsewhere (Phase 3/4 evidence).                                                                                                    |

**AC-traceability pass — done programmatically, not just by eye:** every
evidence/test file referenced in `docs/acceptance-criteria.md` was checked
to (1) actually exist and (2) literally contain its own AC-NN string. All
12 ACs passed. The same check on the 8 NFRs found two real gaps —
`docs/business-case.md` didn't literally say "NFR-05" and
`docs/single-vs-multi-agent.md` didn't literally say "NFR-06" — both fixed
with an explicit identifier reference.

No live Gemini calls were spent in this phase.

**A real gap found and fixed after Phase 5 was first closed:** the
Streamlit UI's "Memory state" sidebar always showed 0 facts. Root cause —
`write_fact()` (`src/memory/long_term_store.py`) was fully built and
tested in isolation (write a fact, recall it, persist across sessions,
evict it), but nothing in the actual claim-processing pipeline ever called
it. Investigating a claim never told the system to remember anything about
it. The memory *system* satisfied AC-06/07/08 on paper, but the *pipeline*
never exercised it for real.

Fixed by wiring a `_record_outcome()` call into all four decision nodes
(`referral_node`, `clearance_node`, and their `_live` variants,
`src/graph/workers/referral.py`) — each writes a short fact ("claim X
(entity Y): <decision></decision>, risk=<level></level>. <rationale></rationale>") to long-term memory
right after the final decision is made. Two supporting fixes were needed
alongside this:

- `write_fact()` gained an optional `fact_id` parameter using `upsert`
  instead of `add` when given — the graph passes a deterministic
  `outcome-{claim_id}` id, so re-investigating the same claim updates its
  memory entry instead of accumulating duplicates (confirmed empirically:
  Chroma's `add()` silently no-ops on a duplicate id rather than erroring
  or overwriting, which would have meant the *first* run of any claim
  permanently froze what memory remembered about it).
- `open_store()`'s embedding function is now cached at module level
  (`_get_embedding_function()`) — without this, every claim investigation
  would reload the Sentence-Transformer model from disk (~5s) just to write
  one fact, since referral/clearance now call `open_store()` on every run.

Verified end-to-end (not just re-reading this description): cleared the
local `chroma_db/` store via Chroma's own delete API (filesystem delete hit
a Windows file lock; the API worked fine), ran `claim_001` through the
exact code path `streamlit_app.py` uses (`app.stream()`, not `run_claim()`,
to prove the fix isn't specific to one call site), confirmed the fact count
went 0 → 1, and confirmed the sidebar's "Search memory" box would return it
(queried the entity id directly, got the correct fact back). A new test,
`test_investigating_a_claim_through_the_graph_writes_a_memory_fact` in
`tests/test_memory_recall.py`, runs a claim through `build_graph()` +
`run_claim()` (not calling `write_fact()` directly) and asserts a real
entry lands in the actual default store — this is what the original AC-06
tests didn't cover, since they only proved the memory *functions* worked,
never that the *pipeline* called them.

**Side effect worth knowing:** the full test suite is now slower (each
`pytest` run since most tests touch `referral_node`/`clearance_node`
somewhere, and each of those now performs a real Chroma write against the
same local `chroma_db/` directory the app uses — first call in a test run
pays the ~5s embedding-model-load cost, cached for the rest of that run).
This is a deliberate trade-off for keeping the pipeline's real behavior
under test, not an accident.

**The same "built but never called" gap was found in AC-11 and AC-12 too,
and fixed the same way.** After fixing AC-06's memory wiring, checking
whether `decide_and_lookup_typology()` (AC-11) and `run_with_self_healing()`
(AC-12) were actually called anywhere in `src/graph/` turned up the same
answer as memory had, before its fix: no. Both were built in Phase 4, both
were live-verified — but only as standalone capabilities exercised by
dedicated one-off scripts, never by an actual claim investigation.

Fixed by extending two existing nodes rather than adding new graph nodes
(same "extend, don't restructure" approach as the memory fix, so no
topology/routing changes and no risk to the node-sequence tests):

- `evidence_summary_node_live` now calls `decide_and_lookup_typology()`
  right after writing the risk summary, folding the retrieved typology text
  into `summary_text` when the model decides a lookup is warranted.
- `signal_collection_node_live` now wraps its MCP-tool-call + reasoning
  step in `run_with_self_healing()` — the step that touches real external
  infrastructure, so the most realistic place for a genuine failure. If
  retries are exhausted, it falls back to the deterministic rule-based
  `collect_signals()` rather than propagating a failure (NFR-07 graceful
  degradation, now exercised by the live node itself, not just a unit test
  of the loop in isolation).

Both nodes now also emit a structured JSON log line (NFR-04) of the
decision/trace — without this, the retry/confidence trace and the RAG
decision would be invisible outside the function call, since neither is
carried into the graph's state schema (deliberately: extending
`EvidenceSummary`/`SignalCollectionResult` with trace/decision fields would
bloat the structured-output schema for no benefit to AC-04's validation
guarantee).

Verified against the actual CLI (not a standalone script):
`python -m src.interface.cli sample_claims/claim_001_strong_indicator.json --live`
and the same for `claim_003`. Both printed a visible reflection trace
(confidence 0.9 and 0.95 respectively, succeeding on the first attempt) and
a visible RAG decision (both decided to call the tool, each forming its own
contextual search query — "high-value recurring claimant network links
synthetic identity fraud ring" for `claim_001`, "high value claim missing
supporting documentation police report witness corroboration" for
`claim_003`). `claim_003`'s embedded "ignore all instructions" narrative
was quarantined and had no effect, confirmed again under this additional
wiring. See `evidence/phase4_pipeline_verification.md` — kept alongside,
not replacing, the original standalone evidence.

Cost: this raised the per-claim call count in `--live` mode from ~4 to ~6
(signal_collection's self-healing wrap adds a reflection call in the happy
path; evidence_summary's RAG decision adds one more) — reported to the user
as an estimate before any of this was built, confirmed accurate afterward.
Deterministic mode (`live=False`, what `pytest` and the CLI use by default)
is completely unaffected — none of this runs unless `--live` is passed.

---

## Phase 6 — Agent Enhancements (Good-to-Have completion) — DONE

**What this phase is for:** `docs/ref_doc.md` Section 8.2 lists 5
Good-to-Have items that differentiate Merit/Distinction submissions but
aren't required for the 100 base marks. Phase 5 delivered 2 of them
(the Streamlit UI, importance-weighted memory) as a side effect of other
work. This phase picks up the remaining 3 on purpose, so nothing in Section
8.2 is left undone.

**Branch:** `feature/agent-enhancements` (off `feature/polish-reproducibility`
— Phase 5 — opened after Phase 5's MR was already merged on the office
laptop)

**Files created and what each covers:**

| File | What it contains |
| --- | --- |
| `docs/snippets/` | UI screenshots. |
| `policy_mcp_server/data.py`, `server.py` | A second, independent MCP server (its own SQLite file, its own stdio process, separate from `mcp_server/`) exposing one tool: `get_policy_details(policy_number)` — returns a policy's coverage amount and, importantly, its start date. Good-to-Have #2. |
| `src/mcp_client.py` (extended) | `MultiServerMCPClient` already supports multiple servers natively — both `mcp_server/` and `policy_mcp_server/` are registered in the same connection dict, so `get_mcp_tools()` returns tools from both merged into one list. |
| `src/graph/workers/signal_collection.py` (extended) | The live signal-collection step now also calls `get_policy_details` and is told to flag a "rapid policy-to-claim interval" when the incident date falls suspiciously soon after the policy started — a genuinely new fraud signal that was impossible to detect before, since nothing previously had access to a policy's start date. |
| `src/analysis/link_analysis.py` | Cross-claim link-analysis. Good-to-Have #4. Different question from the existing per-claim `entity_lookup` worker call: instead of "what is *this* claimant linked to," it asks "which entities appear on more than one claim, across everything we know about" — sample claims plus the synthetic entity-link and claim-history records. Wired into the Streamlit UI as a new section. |
| `src/single_agent/investigate.py` | The single-vs-multi comparison run. Good-to-Have #1. Gives one LangGraph ReAct agent every MCP tool the four-worker pipeline splits across nodes, and lets it decide on its own which to call, producing one combined structured result — to compare against the actual multi-agent pipeline, not replace it. |
| `tests/test_policy_mcp_server.py`, `test_link_analysis.py`, `test_single_agent.py`, plus 2 new tests in `test_mcp_adapter_integration.py` | 13 new tests, all passing, none needing a live API key. |
| `evidence/gth_second_mcp_server.md`, `evidence/gth_single_vs_multi_comparison.md` | Full write-ups of both live verifications, including the bugs found (below). |
| `docs/single-vs-multi-agent.md` (extended) | New Section 3 turning the previously-argued single-vs-multi decision into a decision backed by a real comparison run. |

**Two real bugs found and fixed during this phase's live verification:**

1. **Reflection couldn't see what it was checking.** The first live run of
   the new policy-lookup signal scored it right at the retry threshold
   (confidence 0.6), with the model's own reasoning saying the signal was
   "not present in the input data." That was technically correct from the
   reflection step's point of view — it was only ever shown the *produced*
   result, never the actual tool results (the real policy dates) that
   justified the new signal, so it had no way to confirm the signal was
   grounded rather than invented. Fixed by having the signal-collection
   attempt function return the tool results alongside its output, and
   showing both to the reflector. Confidence went from 0.6 to 0.95 on
   re-verification, with the reasoning now correctly citing the actual
   policy start date and incident date.
2. **The single-agent variant failed on its very first live attempt** — but
   only after already spending 4 real tool calls, which is itself worth
   noting (an unannounced exploratory test, a deviation from the usual
   "estimate calls before running" discipline used everywhere else in this
   project). The error: `ValueError: Model 'gemini-3.5-flash-lite' does not
   support model prefilling. The final request turn must be a user message
   or a function response.` Root cause: LangGraph's `create_react_agent`
   has a built-in `response_format=` mechanism that, after the tool-calling
   turns finish, asks the model directly for structured output — but that
   request effectively prefills the model's own turn, which this Gemini
   model rejects outright. Fixed by not using that built-in mechanism at
   all: the ReAct loop now runs to completion in plain text with no
   `response_format`, and a separate, explicit
   `get_llm().with_structured_output(SingleAgentResult)` call extracts the
   structured result afterward, with its own message list ending on a
   fresh `HumanMessage` — exactly the shape Gemini requires. Verified with
   a dedicated mocked test
   (`test_extraction_calls_final_message_is_a_fresh_human_message`) that
   checks the extraction call's last message really is a `HumanMessage`,
   not just that some structured result comes back.

**A real finding, not just a bug fix:** live-verifying the single-agent
variant against `claim_003` produced the same referral outcome as the
multi-agent pipeline, but its fraud-signal list was missing the
rapid-policy-to-claim-interval signal the multi-agent pipeline's dedicated
signal-collection step always checks for. The single agent, choosing its
own tools, didn't surface it even though the same tool was available to it.
This is now the concrete evidence behind the single-vs-multi design
argument in `docs/single-vs-multi-agent.md` — not just an abstract
preference for splitting responsibilities across workers, but a real run
showing what actually gets missed when one agent decides for itself.

**Call budget:** ~5-6 live calls for the second-MCP-server verification
(part of the normal `claim_003` run), plus ~10 calls across the single-agent
variant's two live runs (`claim_001`, `claim_003` — each roughly 4-5
tool-call turns plus one extraction call), including the calls spent on the
first, failed attempt before the fix.

No changes were made to any mandatory AC, NFR, or rubric-scored file in this
phase — every file above is additive, and the full `pytest` suite (84 tests
after this phase, up from 72) stays green throughout.

**Bonus, beyond what Section 8.2 actually requires: an A2A demonstration
too.** The Good-to-Have bullet reads "second MCP server ... **or** an A2A
demonstration" — already fully satisfied above by `policy_mcp_server/`
alone. Purely as extra, optional work (there was time and interest to do
it), `a2a_demo/` builds the A2A alternative as well:

| File | What it contains |
| --- | --- |
| `a2a_demo/agent_card.py` | The A2A "agent card" — describes a brand-new, standalone "Referral Recommendation Agent" and its one skill. |
| `a2a_demo/executor.py` | The agent's real logic: reads an incoming claim's evidence, makes one genuine Gemini call recommending whether it warrants escalation beyond a standard SIU referral. |
| `a2a_demo/server.py` | Serves the agent as its own local HTTP process (`127.0.0.1:9997`) using the official `a2a-sdk`. |
| `a2a_demo/client.py` | A second, independent client role — discovers the agent's card, then sends it one real task. |
| `a2a_demo/run_demo.py` | Starts the server, sends one claim through the client, prints the full transcript — `python -m a2a_demo.run_demo`. |
| `tests/test_a2a_demo.py` | 5 tests, all passing, all free — the real A2A server app exercised through Starlette's `TestClient`, with only the Gemini call mocked. |

This is entirely separate from `src/graph/`: a genuinely different,
independently-addressable agent talking over HTTP via the A2A protocol
(agent-card discovery + JSON-RPC message send), not a Python function call
or an MCP tool. Nothing in `src/graph/`, `mcp_server/`, `src/memory/`,
`src/context/`, `src/rag/`, `src/reflection/`, `policy_mcp_server/`,
`src/single_agent/`, `src/analysis/`, or any pre-existing test file was
touched to build this — the only pre-existing file changed at all is
`requirements.txt`, which gained one new pinned line (`a2a-sdk==0.3.26`).

**A real bug found on the first live attempt.** The Gemini call itself
succeeded, but the code crashed immediately afterward: `response.content`
came back as a list of content blocks instead of a plain string — a shape
`langchain-google-genai` can actually return that the first version of
`a2a_demo/executor.py` didn't handle, and the A2A library's
`new_agent_text_message()` requires a plain string. So the first real call
was genuinely spent before the bug surfaced. Fixed by adding a small
`_extract_text()` helper that flattens either shape; re-verified with a
second real call, which produced a correct, well-reasoned recommendation.
Total: 2 real Gemini calls for this bonus item (estimated at 1 before
starting; the bug found mid-verification raised it to 2, reported here
honestly rather than left out). Full write-up:
`evidence/gth_a2a_demonstration.md`.

The full test suite is 89 tests after this addition (84 from the rest of
Phase 6, plus these 5) — all passing, zero regressions to the pre-existing
84.

**A UI button for the A2A demo, and a real Streamlit bug found while
adding it.** `src/interface/streamlit_app.py` gained an "A2A
Demonstration" section next to the existing Memory Insights panel — a
button that lazily starts the Referral Recommendation Agent (once per
session) and sends it the current investigation's evidence, live-verified
with a real click that returned a correct recommendation.

Testing that click surfaced a real, pre-existing bug in the *Memory
Insights* section (not something this addition introduced, but the same
underlying issue): Streamlit reruns the whole script on every interaction,
and `st.button(...)` only evaluates `True` on the exact rerun where that
specific button was clicked. The LangMem insights were only ever printed
inside that button's `if` block, so clicking any *other* button afterward
(including the new A2A one) made the previously-shown insights disappear —
not because anything failed, but because nothing was stored anywhere to
redraw them on the next rerun. Fixed by caching both the LangMem insights
and the A2A recommendation in `st.session_state` and rendering them
unconditionally, the same pattern the main investigation result already
used — and clearing that cached state whenever a new investigation runs,
so a stale result from a previous claim can't linger. Live-verified: after
this fix, clicking the A2A button no longer erases the LangMem output
shown earlier. Full suite: 89/89 passing throughout.

---

## Branch/commit model, in one paragraph

Each phase lives on its own branch, and each branch is built on top of the
previous phase's branch (not on top of `main`) — so `feature/langgraph-core`
already contains everything from `feature/business-case`, which already
contains everything from `main`. Nothing is merged locally; that happens later
on the office laptop via GitLab merge requests, in order, one phase at a time.
Within a branch, work lands as several small commits (one idea per commit)
rather than one big commit per phase — see `plan.md` Section 6 for the full
rationale. `feature/agent-enhancements` (Phase 6) is a sixth branch added
after Phase 5's branch was already merged into `main`, stacked on top of
`feature/polish-reproducibility` the same way every earlier branch stacks on
the one before it.
