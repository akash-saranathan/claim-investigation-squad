# Build Plan — Fraud Investigation Copilot (AAIE_AGT_007_INS)

Source of truth: `docs/ref_doc.md` (not modified by this plan or by any later phase).

This plan sequences the work into five phases, each mapped to specific Acceptance
Criteria (AC-NN), Non-Functional Requirements (NFR-NN), and rubric parameters from
`docs/ref_doc.md` Sections 5, 7, and 9. Section 5 of this document is a full
traceability cross-check confirming every AC, NFR, and rubric parameter appears in
exactly one phase.

---

## 1. Phase Breakdown

### Phase 1 — Business Case & Requirements Docs
Branch: `feature/business-case` (off `main`)

**Delivers**
- `docs/business-case.md`: problem statement, actors, success metrics for the
  fraud-investigation workflow.
- `docs/acceptance-criteria.md`: AC-01–AC-12 restated in testable form, each tied
  to the test/artifact that will prove it (filled in as later phases land).
- `docs/single-vs-multi-agent.md`: the single-vs-multi-agent decision and
  LangGraph-vs-alternatives framework rationale.
- `sample_claims/`: initial synthetic flagged-claim JSON fixtures (no real data),
  used as fixtures for every later phase.

**Satisfies**
- AC: none directly implemented (ACs 01–12 are architecture/runtime criteria);
  this phase produces the testable restatement of all twelve.
- NFR-05 (synthetic data only, no PII in logs — governance stated here, enforced
  everywhere), NFR-06 (single-vs-multi + framework rationale documented).
- Rubric — Business & Requirements (10 marks): Business-case clarity (4),
  AC definition (3), Single-vs-multi justification (3).

### Phase 2 — LangGraph Core
Branch: `feature/langgraph-core` (off `feature/business-case`)

**Delivers**
- `src/graph/state.py`: typed state object (Pydantic) shared across nodes.
- `src/graph/supervisor.py` + `src/graph/workers/`: supervisor routing to
  signal-collection, network-analysis, evidence-summary, and referral workers.
- Conditional edges driven by state, in `src/graph/supervisor.py` alongside
  the dispatch function (see D-5): skips network-analysis for signal-free
  claims, routes high-risk claims through the referral worker.
- `src/graph/checkpoint.py`: `langgraph-checkpoint-sqlite` checkpointer wired into
  the graph for pause/resume.
- Pydantic schemas validated at every node handoff boundary.
- `docs/agent-pattern-rationale.md`: short rationale for the chosen agent pattern
  (supervisor + ReAct-style workers).
- `evidence/phase2_orchestration_transcript.md`: committed run transcript showing
  the supervisor routing a sample claim through workers end-to-end. Worker tool
  calls are stubbed at this stage — MCP tools don't exist until Phase 3 (see
  Deviation D-1 below).
- Structured JSON logging format established for graph node executions; every
  later phase's evidence files reuse this format.

**Satisfies**
- AC-01, AC-02, AC-03, AC-04, AC-05.
- NFR-04 (structured JSON logs/traces — format established here, populated in
  every subsequent phase).
- Rubric — Agent Architecture & LangGraph (24 marks, all 5 parameters) +
  Patterns & Multi-Agent, partial: Pattern implementation (6), Multi-agent
  orchestration + transcript (7).

### Phase 3 — Custom MCP Server, Context Engineering, Tiered Memory
Branch: `feature/mcp-context-memory` (off `feature/langgraph-core`)

**Delivers**
- `mcp_server/server.py` (stdio): ≥2 tools (`claim_history`, `fraud_rules`,
  `entity_lookup`) + 1 resource (`fraud_indicator_catalog`).
- `src/graph/` wiring updated to consume the MCP server via
  `langchain-mcp-adapters`, replacing Phase 2's stub tools in the worker nodes.
- **Gemini upgrade (see Section 1a):** `signal_collection` and
  `network_analysis` become live Gemini tool-calling steps bound to the MCP
  tools above — the model decides how to use tool results, replacing Phase
  2's hardcoded keyword/lookup stubs entirely. `evidence_summary` and
  `referral`/`clearance` are upgraded to real Gemini calls producing genuine
  natural-language reasoning and rationale, replacing Phase 2's templated
  string output. `src/config.py` (deferred from Phase 2) is added here to
  load `GEMINI_API_KEY` and model settings.
- `docs/mcp-integration-decision.md`: MCP vs. direct API vs. direct-DB vs. A2A
  writeup.
- `evidence/phase3_mcp_tool_call_transcript.md`: committed transcript showing the
  agent invoking an MCP tool.
- `src/context/`: write/select/compress/isolate strategy implementation,
  `summarization_middleware.py` for long-thread compression, `quarantine.py`
  isolating untrusted claim-narrative free text from the instruction channel.
- `docs/context-engineering.md`: short doc mapping the four strategies to code.
- `src/memory/`: short-term working memory + long-term/semantic memory
  (Chroma/FAISS via Sentence-Transformers embeddings), `eviction_policy.py`
  (TTL/LRU/importance-weighted, documented).
- `tests/test_cross_session_persistence.py` +
  `evidence/phase3_memory_cross_session_test_output.log`: a new session recalling
  a fact written in a prior session, with committed output.

**Satisfies**
- AC-06, AC-07, AC-08, AC-09, AC-10.
- NFR-03 (context quarantine), NFR-08 (context-window compression).
- Rubric — Context Engineering (12, all 3), Memory Systems (14, all 3),
  MCP & Interoperability (14, all 3).

### Phase 4 — Agentic-RAG Tool & Reflection/Self-Healing Loop
Branch: `feature/rag-reflection` (off `feature/mcp-context-memory`)

**Delivers**
- `data/fraud_typology_corpus/`: synthetic fraud-indicator/typology reference
  documents.
- `src/rag/`: Chroma/FAISS-backed retrieval tool the agent decides to call
  in-loop (not a fixed pipeline step) for fraud-indicator/typology lookups.
  **Gemini upgrade (see Section 1a):** the call-or-don't-call decision must be
  a live Gemini tool-calling choice (the model is given the retrieval tool
  and decides whether the claim warrants it) — a Python `if` on a keyword or
  field would not satisfy "retrieval inside the loop, not a fixed step."
- `evidence/phase4_rag_decision_trace.md`: trace showing the agent choosing to
  call the RAG tool during a run, including a case where it chooses not to.
- `src/reflection/self_healing_loop.py`: re-plan/retry on tool failure or
  low-confidence output, with explicit timeout, retry, and exit conditions.
  **Gemini upgrade (see Section 1a):** the low-confidence judgment that
  triggers a retry must come from real model reasoning (e.g. a structured
  confidence field Gemini returns, or a separate reflection call critiquing
  the prior output) — a hardcoded numeric threshold alone is not sufficient,
  though a threshold may still gate the model-produced confidence value.
- `evidence/phase4_reflection_trace.md`: committed trace of the self-healing loop
  firing (e.g. simulated tool failure recovered).

**Satisfies**
- AC-11, AC-12.
- NFR-07 (graceful degradation: timeouts, retries, exit conditions).
- Rubric — Patterns & Multi-Agent, remainder: Reflection/self-healing (5).
  Agentic RAG & Reproducibility, partial: Agentic-RAG tool (4).

### Phase 5 — Reproducibility, Hygiene, AC-Traceability Pass, Good-to-Haves — DONE
Branch: `feature/polish-reproducibility` (off `feature/rag-reflection`)

**Delivers**
- `README.md`: full quick-start, single documented run command, architecture
  summary.
- `.env.example`: all required env vars (Gemini API key, model name, DB/index
  paths) with no real secrets; `.gitignore` covers `.env`, local SQLite/Chroma
  data.
- `src/interface/cli.py` formalized as the single-command driver referenced by
  the README — the primary, mandatory reproducibility path (NFR-02).
- `src/interface/streamlit_app.py`: a secondary UI over the same graph showing
  routing decisions and memory state. This is a confirmed build (not optional),
  targeting the "lightweight UI showing the graph's routing decisions and
  memory state" Good-to-Have (Section 8.2) — it does not replace the CLI, which
  must keep working standalone.
- AC-traceability pass: every AC-NN and NFR-NN cross-checked against a committed
  test or evidence artifact (Section 5 of this plan is the working checklist);
  `docs/acceptance-criteria.md` updated with the final artifact references.
- `evidence/phase5_full_run_log.json`: a full end-to-end run log of the final
  system.
- Remaining good-to-haves, time-permitting (do not block Pass/Merit):
  single-vs-multi comparison run, second MCP server or A2A demo,
  importance-weighted semantic memory, link-analysis across prior claims.

**Satisfies**
- No new ACs (closes out traceability for all twelve).
- NFR-01 (no secrets, `.env.example`), NFR-02 (single-command run, sample inputs,
  README quick-start).
- Rubric — Agentic RAG & Reproducibility, remainder: Reproducibility/secrets (4).

**AC-traceability pass results:** every one of the 12 ACs verified to
literally carry its own AC-NN identifier in its primary test/evidence file
(checked programmatically, not just assumed) — all 12 passed. The same
check on the 8 NFRs found two real gaps: `docs/business-case.md` never
literally said "NFR-05" and `docs/single-vs-multi-agent.md` never literally
said "NFR-06", despite both documents substantively satisfying those
requirements. Both fixed with an explicit identifier reference rather than
left implicit. `evidence/phase5_full_run_log.json` was generated from the
deterministic default graph (0 Gemini calls) since that's what the
documented single command (`python -m src.interface.cli`) actually
produces — the live-mode equivalent is already committed at
`evidence/phase3_gemini_live_verification.md` and the Phase 4 evidence
files, so this wasn't re-run live to avoid spending calls on a duplicate
demonstration.

**Good-to-haves actually delivered in Phase 5** (not required, but landed as
a side effect of earlier decisions): the Streamlit secondary UI (committed
`src/interface/streamlit_app.py`, smoke-tested headless) and
importance-weighted semantic memory (`src/memory/eviction_policy.py`'s
TTL+importance override over the Chroma/Sentence-Transformers store already
built for AC-06/AC-08). The remaining three Good-to-Have items — single-vs-
multi comparison run, second MCP server, and cross-claim link-analysis —
were not attempted in Phase 5 and were picked up afterward; see Phase 6
below.

### Phase 6 — Agent Enhancements (Good-to-Have completion) — DONE
Branch: `feature/agent-enhancements` (off `feature/polish-reproducibility`, i.e. Phase 5)

Not part of the original 5-phase breakdown — added afterward specifically to
complete the remaining `docs/ref_doc.md` Section 8.2 Good-to-Have items that
Phase 5 left unattempted (see the note above). All 5 Good-to-Have items are
covered once this phase is done; none of it changes any mandatory AC, NFR,
or rubric-parameter scoring — Good-to-Haves differentiate Merit/Distinction
per Section 8, they are not part of the 100 base marks.

**Delivers**
- `docs/snippets/`: UI screenshots.
- `policy_mcp_server/`: a second, independent SQLite-backed MCP server
  (stdio, its own process) exposing `get_policy_details(policy_number)` —
  Good-to-Have #2. Registered alongside the original `mcp_server/` in
  `src/mcp_client.py`'s `MultiServerMCPClient` connection dict, so
  `get_mcp_tools()` returns tools from both servers. Wired into
  `signal_collection_node_live`, which now checks policy start date against
  incident date for a "rapid policy-to-claim interval" signal — a genuinely
  new capability, not a decorative duplicate, since nothing previously had
  access to a policy's start date. See `evidence/gth_second_mcp_server.md`.
- `src/analysis/link_analysis.py`: cross-claim link-analysis — Good-to-Have
  #4. Deliberately distinct from the existing per-claim `entity_lookup`
  worker call: this answers "which entities appear across *every* claim we
  know about" rather than "what is this one claimant linked to." Wired into
  `src/interface/streamlit_app.py` as a new UI section.
- `src/single_agent/investigate.py`: the single-vs-multi comparison run —
  Good-to-Have #1. One `create_react_agent` given every MCP tool the
  four-worker pipeline splits across nodes. See
  `evidence/gth_single_vs_multi_comparison.md` and
  `docs/single-vs-multi-agent.md` Section 3 for the write-up and finding.
- `tests/test_policy_mcp_server.py`, `tests/test_link_analysis.py`,
  `tests/test_single_agent.py`, plus 2 new tests added to
  `tests/test_mcp_adapter_integration.py` — 13 new tests, all deterministic
  and mocked/local (no live-call cost in the regular suite).

**Two real bugs found and fixed during this phase's live verification:**

1. The reflection step's confidence judgment scored the new rapid-policy
   signal at exactly the retry threshold (0.6), reasoning it was "not
   present in the input data" — technically true from the reflector's point
   of view, since `_attempt_signal_collection`'s `describe_output` only
   included the produced result, not the actual tool results that grounded
   it. Fixed by having the function return both the tool results and the
   result, and including both in what the reflector sees. Confidence rose
   to 0.95 on re-verification, with reasoning now correctly citing the
   actual policy/incident dates. See `evidence/gth_second_mcp_server.md`.
2. The single-agent variant's first live run failed after 4 genuine tool
   calls with `ValueError: Model 'gemini-3.5-flash-lite' does not support
   model prefilling` — `create_react_agent`'s built-in `response_format`
   mechanism requests structured output in a way this Gemini model rejects
   after tool-calling turns. Fixed by not passing `response_format` to
   `create_react_agent` at all; instead the ReAct loop runs to completion in
   plain text, then a separate `get_llm().with_structured_output(...)` call
   extracts the structured result, its message list ending on a fresh
   `HumanMessage`. See `evidence/gth_single_vs_multi_comparison.md`.

**Satisfies**
- No new ACs, NFRs, or mandatory rubric parameters (all optional
  Good-to-Have work). Completes `docs/ref_doc.md` Section 8.2 in full (all
  5 items now delivered across Phases 5 and 6).

**Bonus, beyond what Section 8.2 requires — A2A demonstration.** Section
8.2's bullet reads "a second MCP server ... **or** an A2A demonstration" —
already satisfied above by `policy_mcp_server/` alone. `a2a_demo/` builds
the A2A alternative anyway, as purely additive extra work: a standalone
"Referral Recommendation Agent" served over the real A2A protocol (agent
card discovery + JSON-RPC message send, via the official `a2a-sdk`), with
its own client role and a live-verified end-to-end run.
`tests/test_a2a_demo.py` adds 5 more tests. One real bug was found on the
first live attempt (a Gemini response shape not accounted for) and fixed —
see `evidence/gth_a2a_demonstration.md` for the full transcript and bug
writeup. Nothing outside `a2a_demo/`, `tests/test_a2a_demo.py`, this
evidence file, and one new pinned line in `requirements.txt` was touched.

A follow-up added a button for this demo to `src/interface/streamlit_app.py`
itself (lazily starts the agent once per session, sends the current
investigation's evidence, shows the response) — live-verified with a real
click. Testing it surfaced a real, pre-existing Streamlit bug (not
introduced by this addition): output shown inside one `st.button()` block
disappeared after clicking a different button, since Streamlit reruns the
whole script per interaction and nothing was cached. Fixed by storing both
the LangMem insights and the A2A recommendation in `st.session_state` and
rendering them unconditionally, clearing that cache whenever a new
investigation runs. See `docs/info.md`'s Phase 6 section for the full
writeup.

---

## 1a. LLM Integration Requirements (Gemini)

As of the end of Phase 2, every node in the graph — including `supervisor`'s
routing function — is deterministic Python with zero live model calls. That
was correct and sufficient for AC-01, AC-02, AC-03, AC-04, AC-05, which are
structural (typed state, graph topology, routing, validation, checkpointing)
and don't require reasoning. It stops being sufficient once later phases
require the *content* of a node's decision to be genuine model reasoning
rather than a scripted rule. This section is the explicit, trackable
commitment for which nodes change and when.

**Stays deterministic Python forever (this is normal, not a shortcut):**
`supervisor` / `route_from_supervisor`. Routing/dispatch between nodes is
plumbing, not reasoning — LangGraph conditional edges are conventionally
plain functions inspecting state even in fully agentic production systems.
Making the dispatcher itself call an LLM would add latency and cost for no
rubric benefit; nothing in AC-02/AC-03 requires it.

**Upgraded from stub to live Gemini calls in Phase 3 — DONE, live-verified:**
- `signal_collection`, `network_analysis` — Gemini tool-calling steps bound
  to the MCP server's tools via `src/mcp_client.py`, replacing Phase 2's
  hardcoded keyword-match and lookup-table stubs. The model decides how to
  use tool results, not a Python `if`. Live-verified against
  `gemini-3.5-flash-lite` — see `evidence/phase3_gemini_live_verification.md`.
- `evidence_summary`, `referral`/`clearance` — real Gemini calls producing
  genuine natural-language reasoning and rationale, replacing Phase 2's
  templated string output. Live-verified; one real prompt-clarity bug was
  found and fixed during verification (see the evidence file — Gemini
  initially misread a trivial `linked_entities` self-reference as a genuine
  network link, over-assessing risk; fixed by making explicit in the prompt
  that only a non-empty `shared_entity_prior_claims` counts as a link).
- `src/config.py` loads `GEMINI_API_KEY` and model settings via
  `python-dotenv` (deferred from Phase 2 per D-5). Note: the first version
  read `os.environ` directly without calling `load_dotenv()`, so `.env` was
  never actually loaded — caught during live verification and fixed.
- **Important scope note, unchanged from the original design:** these live
  variants (`*_node_live` functions) are wired in only via
  `build_graph(live=True)`. The default (`build_graph()`, `live=False`) still
  uses the Phase 2 deterministic functions and is what the full `pytest`
  suite (53 tests) exercises — no API key needed to run the test suite, no
  uncontrolled per-test-run API spend. `live=True` is used by the
  live-verification evidence run and will be what the real CLI/Streamlit
  interface uses once built in Phase 5.
- **Call budget spent on this verification pass:** 9 calls total (2 full
  claims through the live graph: 4 + 4, plus 1 corrective re-run), separate
  from the 1 call spent verifying `compress_thread` below.

**Live Gemini calls in Phase 4 — DONE, live-verified (5 calls total):**
- AC-11 (agentic-RAG): `src/rag/rag_tool.py`'s `decide_and_lookup_typology()`
  gives Gemini the retrieval tool via `bind_tools` and lets it decide.
  Live-verified with 2 calls — a claim with genuine fraud signals (decided
  to call, formed its own search query, retrieved the correct typology) and
  a claim with none (decided not to call, explained why). See
  `evidence/phase4_rag_decision_trace.md`.
- AC-12 (reflection/self-healing): `src/reflection/self_healing_loop.py`'s
  `reflect_on_output()` is a separate Gemini call critiquing the prior
  attempt; `CONFIDENCE_RETRY_THRESHOLD` gates that model-produced value, not
  a bare heuristic. Live-verified with 3 calls — a simulated tool-failure
  recovery, and a genuinely low-confidence output (an overreaching,
  unsupported claim, scored 0.2 by the model) that retried to a
  well-grounded one (scored 0.95). See
  `evidence/phase4_reflection_trace.md`.

**Post-Phase-5 fix: both were wired into the actual graph.** The two
capabilities above were built and live-verified, but — discovered while
investigating AC-06's analogous memory-wiring gap during Phase 5 —
`decide_and_lookup_typology()` and `run_with_self_healing()` were never
called anywhere in `src/graph/`. Fixed by extending `evidence_summary_node_
live` (calls the RAG decision after writing the summary) and
`signal_collection_node_live` (wraps its tool-call/reasoning step in the
self-healing loop, with a deterministic fallback on exhausted retries). Adds
~2 Gemini calls per claim in `--live` mode (estimated before starting,
confirmed accurate: ~4 -> ~6 per claim); `live=False` (the `pytest`/CLI
default) is unaffected. Verified against the actual CLI for `claim_001` and
`claim_003` — see `evidence/phase4_pipeline_verification.md` and
`docs/info.md` for the full account.

---

## 2. Deviations From the Proposed Breakdown

- **D-1 (Phase 2 orchestration transcript uses stub tools).** Rubric parameter
  "Multi-agent orchestration + transcript" (7 marks) is scored on graph topology
  and hand-offs, not specifically on MCP tool content — AC-10's MCP-tool-call
  transcript is a separate, later requirement. Building the orchestration
  transcript in Phase 2 with stub worker tools (real MCP tools land in Phase 3)
  lets Phase 2 close out cleanly instead of blocking on Phase 3. No AC or rubric
  parameter is double-counted: AC-10 and the "Adapter integration + tool-call
  log" parameter are scored only in Phase 3 against the real MCP transcript.
- **D-2 (marks are not evenly distributed across phases).** Phase 2 carries 37
  of 100 marks, Phase 3 carries 40, Phase 5 carries only 4. This is a direct
  consequence of how `docs/ref_doc.md` Section 9 weights categories (Agent
  Architecture, Memory, and MCP dominate) — it is not a redefinition of phase
  scope, just an honest reflection of where the rubric concentrates marks.
- **D-3 (NFR-04, logging format).** Structured JSON logging is a cross-cutting
  requirement (every phase's evidence is a JSON/markdown log). It is assigned to
  Phase 2 because that is where the log *format* is established; every later
  phase's evidence artifacts are instances of that format, not separate
  deliveries of NFR-04.
- **D-4 (NFR-05, synthetic data).** Assigned to Phase 1 because the synthetic-
  data rule is stated and the seed `sample_claims/` fixtures are created there;
  every later phase reuses/extends those fixtures rather than re-establishing
  the rule.
- **D-5 (no standalone `routing.py`; `config.py` moved to Phase 3).**
  Implementation found that the AC-03 routing function is inseparable from the
  AC-02 supervisor dispatch function — both are the same conditional-edge
  callback (`route_from_supervisor`), so splitting them into `supervisor.py`
  and `routing.py` would have meant one importing the other for no benefit.
  The routing function stays in `src/graph/supervisor.py`; `docs/acceptance-
  criteria.md`'s AC-03 evidence artifact is updated to match. Separately,
  `src/config.py` (env var / settings loading) is deferred from Phase 2 to
  Phase 3, since nothing in Phase 2 reads external configuration — the Phase 2
  workers are deterministic stubs with no API key or MCP endpoint to
  configure (see Phase 2's "Delivers" note above). It will be added when
  Phase 3 introduces the Gemini API key and MCP server connection.

- **D-6 (referral split into two graph nodes: `referral` and `clearance`).**
  The first AC-03 implementation routed every claim through a single
  `referral` node that decided SIU-vs-clear internally (an if/else in Python,
  not a graph-level edge) — this under-delivered AC-03's own example ("refer
  strong-indicator claims to the SIU; clear low-risk claims with a note") as
  an actual conditional edge. Fixed by splitting `src/graph/workers/
  referral.py` into `referral_node` (always drafts an SIU referral, only
  reached when risk is HIGH) and `clearance_node` (always drafts a clearance
  note, reached otherwise), with the supervisor's routing function making the
  HIGH-vs-not branch explicit. `docs/acceptance-criteria.md`'s AC-03 row and
  `evidence/phase2_orchestration_transcript.md` (which now shows both paths
  side by side) are updated accordingly.

No other deviations from the proposed 5-phase breakdown were needed — the
reference document's scope maps cleanly onto it.

---

## 3. Proposed Repository Structure

```
mcp_proj/
├── README.md                              Phase 5
├── .env.example                           Phase 5
├── .gitignore                             main's first commit (seed), extended per phase
├── requirements.txt                       Phase 1 (seed), extended per phase
├── docs/
│   ├── ref_doc.md                         existing — untouched
│   ├── plan.md                            this file
│   ├── info.md                            plain-language phase-by-phase walkthrough
│   ├── business-case.md                   Phase 1
│   ├── acceptance-criteria.md             Phase 1 (seed), finalized Phase 5
│   ├── single-vs-multi-agent.md           Phase 1
│   ├── agent-pattern-rationale.md         Phase 2
│   ├── context-engineering.md             Phase 3
│   ├── mcp-integration-decision.md        Phase 3
│   └── memory-policy.md                   Phase 3
├── src/
│   ├── config.py                          Phase 3 (moved from Phase 2 — see D-5)
│   ├── graph/
│   │   ├── state.py                       Phase 2 — AC-01
│   │   ├── supervisor.py                  Phase 2 — AC-02, AC-03 (routing function lives here — see D-5)
│   │   ├── workers/
│   │   │   ├── signal_collection.py       Phase 2
│   │   │   ├── network_analysis.py        Phase 2
│   │   │   ├── evidence_summary.py        Phase 2
│   │   │   └── referral.py                Phase 2 — referral_node + clearance_node (two outcomes)
│   │   ├── checkpoint.py                  Phase 2 — AC-05
│   │   └── build_graph.py                 Phase 2
│   ├── context/
│   │   ├── write_select_compress.py       Phase 3
│   │   ├── summarization_middleware.py    Phase 3 — NFR-08
│   │   └── quarantine.py                  Phase 3 — NFR-03
│   ├── memory/
│   │   ├── short_term.py                  Phase 3 — AC-06
│   │   ├── long_term_store.py             Phase 3 — AC-06
│   │   ├── eviction_policy.py             Phase 3 — AC-08
│   │   └── session_recall.py              Phase 3 — AC-07
│   ├── rag/
│   │   ├── fraud_indicator_index.py       Phase 4 — AC-11
│   │   └── rag_tool.py                    Phase 4 — AC-11
│   ├── reflection/
│   │   └── self_healing_loop.py           Phase 4 — AC-12, NFR-07
│   ├── analysis/
│   │   └── link_analysis.py               Phase 6 — Good-to-Have #4 (cross-claim link-analysis)
│   ├── single_agent/
│   │   └── investigate.py                 Phase 6 — Good-to-Have #1 (single-vs-multi comparison)
│   └── interface/
│       ├── cli.py                         Phase 2 (minimal), formalized Phase 5 — primary, mandatory (NFR-02)
│       └── streamlit_app.py               Phase 5 — secondary UI on the same graph (Good-to-Have, Section 8.2); Phase 6 adds the link-analysis section
├── mcp_server/
│   ├── server.py                          Phase 3 — AC-09
│   ├── tools/
│   │   ├── claim_history.py               Phase 3
│   │   ├── fraud_rules.py                 Phase 3
│   │   └── entity_lookup.py               Phase 3
│   └── resources/
│       └── fraud_indicator_catalog.py     Phase 3
├── policy_mcp_server/
│   ├── data.py                            Phase 6 — synthetic policy data
│   └── server.py                          Phase 6 — Good-to-Have #2 (second MCP server)
├── a2a_demo/
│   ├── agent_card.py                      Phase 6 — bonus, beyond Section 8.2 (A2A demonstration)
│   ├── executor.py                        Phase 6 — bonus
│   ├── server.py                          Phase 6 — bonus
│   ├── client.py                          Phase 6 — bonus
│   └── run_demo.py                        Phase 6 — bonus, live-verification entry point
├── data/
│   └── fraud_typology_corpus/             Phase 4 — synthetic RAG source docs
├── sample_claims/
│   └── *.json                             Phase 1 (seed), extended per phase
├── evidence/
│   ├── phase2_orchestration_transcript.md Phase 2
│   ├── phase3_mcp_tool_call_transcript.md Phase 3
│   ├── phase3_memory_cross_session_test_output.log   Phase 3
│   ├── phase4_rag_decision_trace.md       Phase 4
│   ├── phase4_reflection_trace.md         Phase 4
│   ├── phase5_full_run_log.json           Phase 5
│   ├── gth_second_mcp_server.md           Phase 6
│   ├── gth_single_vs_multi_comparison.md  Phase 6
│   └── gth_a2a_demonstration.md           Phase 6 — bonus, beyond Section 8.2
└── tests/
    ├── test_state.py                      Phase 2 — AC-01
    ├── test_routing.py                    Phase 2 — AC-03
    ├── test_structured_output.py          Phase 2 — AC-04
    ├── test_checkpoint_resume.py          Phase 2 — AC-05
    ├── test_memory_recall.py              Phase 3 — AC-06
    ├── test_cross_session_persistence.py  Phase 3 — AC-07
    ├── test_eviction_policy.py            Phase 3 — AC-08
    ├── test_mcp_server.py                 Phase 3 — AC-09
    ├── test_mcp_adapter_integration.py    Phase 3 — AC-10
    ├── test_rag_tool_invocation.py        Phase 4 — AC-11
    ├── test_reflection_loop.py            Phase 4 — AC-12
    ├── test_policy_mcp_server.py          Phase 6 — Good-to-Have #2
    ├── test_link_analysis.py              Phase 6 — Good-to-Have #4
    ├── test_single_agent.py               Phase 6 — Good-to-Have #1
    └── test_a2a_demo.py                   Phase 6 — bonus, beyond Section 8.2
```

---

## 4. Evidence Artifacts Required Per Phase (Evidence-in-Repo Rule)

| Phase | Committed evidence artifacts |
|---|---|
| 1 | `docs/business-case.md`, `docs/acceptance-criteria.md`, `docs/single-vs-multi-agent.md`, seed `sample_claims/*.json` |
| 2 | `evidence/phase2_orchestration_transcript.md`, `tests/test_state.py` + output, `tests/test_routing.py` + output, `tests/test_structured_output.py` + output, `tests/test_checkpoint_resume.py` + output, `docs/agent-pattern-rationale.md` |
| 3 | `evidence/phase3_mcp_tool_call_transcript.md`, `evidence/phase3_memory_cross_session_test_output.log`, `tests/test_memory_recall.py`, `tests/test_cross_session_persistence.py`, `tests/test_eviction_policy.py`, `tests/test_mcp_server.py`, `tests/test_mcp_adapter_integration.py`, `docs/context-engineering.md`, `docs/mcp-integration-decision.md`, `docs/memory-policy.md` |
| 4 | `evidence/phase4_rag_decision_trace.md`, `evidence/phase4_reflection_trace.md`, `tests/test_rag_tool_invocation.py`, `tests/test_reflection_loop.py` |
| 5 | `README.md`, `.env.example`, `evidence/phase5_full_run_log.json`, finalized `docs/acceptance-criteria.md` |
| 6 (Good-to-Have) | `evidence/gth_second_mcp_server.md`, `evidence/gth_single_vs_multi_comparison.md`, `tests/test_policy_mcp_server.py`, `tests/test_link_analysis.py`, `tests/test_single_agent.py`, `docs/single-vs-multi-agent.md` Section 3 |
| 6 (bonus, beyond Section 8.2) | `evidence/gth_a2a_demonstration.md`, `tests/test_a2a_demo.py` |

---

## 5. Full Traceability Table

### 5.1 Acceptance Criteria

| ID | Phase | Evidence artifact |
|---|---|---|
| AC-01 | 2 | `src/graph/state.py`, `tests/test_state.py` |
| AC-02 | 2 | `src/graph/supervisor.py`, `evidence/phase2_orchestration_transcript.md` |
| AC-03 | 2 | `src/graph/supervisor.py`, `tests/test_routing.py` |
| AC-04 | 2 | node Pydantic schemas, `tests/test_structured_output.py` |
| AC-05 | 2 | `src/graph/checkpoint.py`, `tests/test_checkpoint_resume.py` |
| AC-06 | 3 | `src/memory/short_term.py`, `long_term_store.py`, `tests/test_memory_recall.py` |
| AC-07 | 3 | `tests/test_cross_session_persistence.py`, `evidence/phase3_memory_cross_session_test_output.log` |
| AC-08 | 3 | `src/memory/eviction_policy.py`, `tests/test_eviction_policy.py` |
| AC-09 | 3 | `mcp_server/`, `tests/test_mcp_server.py` |
| AC-10 | 3 | `evidence/phase3_mcp_tool_call_transcript.md`, `tests/test_mcp_adapter_integration.py` |
| AC-11 | 4 | `src/rag/`, `tests/test_rag_tool_invocation.py`, `evidence/phase4_rag_decision_trace.md` |
| AC-12 | 4 | `src/reflection/self_healing_loop.py`, `evidence/phase4_reflection_trace.md`, `tests/test_reflection_loop.py` |

### 5.2 Non-Functional Requirements

| ID | Phase | Evidence artifact |
|---|---|---|
| NFR-01 | 5 | `.env.example` (created early, on `feature/mcp-context-memory`, ahead of Phase 5 — practical pull-forward so a real `.env` could be configured for the Gemini key as soon as `src/config.py` existed; `README.md`/`.gitignore` secrets coverage still finalized in Phase 5) |
| NFR-02 | 5 | `README.md` quick-start, `sample_claims/`, `evidence/phase5_full_run_log.json` |
| NFR-03 | 3 | `src/context/quarantine.py` |
| NFR-04 | 2 | structured JSON logging format (`src/graph/` node execution logs), reused by every later evidence artifact |
| NFR-05 | 1 | `docs/business-case.md` (synthetic-data statement), seed `sample_claims/*.json` |
| NFR-06 | 1 | `docs/single-vs-multi-agent.md` |
| NFR-07 | 4 | `src/reflection/self_healing_loop.py` |
| NFR-08 | 3 | `src/context/summarization_middleware.py` — **verified live** against `gemini-3.5-flash-lite`; see `evidence/phase3_summarization_pending_verification.md` (filename kept for history; content now shows the verified run) |

### 5.3 Rubric Parameters (22 / 100)

| # | Parameter | Marks | Phase | Evidence artifact |
|---|---|---|---|---|
| 1 | Business-case clarity | 4 | 1 | `docs/business-case.md` |
| 2 | AC definition | 3 | 1 | `docs/acceptance-criteria.md` |
| 3 | Single-vs-multi justification | 3 | 1 | `docs/single-vs-multi-agent.md` |
| 4 | Typed state | 5 | 2 | `src/graph/state.py` |
| 5 | Graph topology | 6 | 2 | `src/graph/build_graph.py`, `evidence/phase2_orchestration_transcript.md` |
| 6 | Conditional routing | 6 | 2 | `src/graph/supervisor.py`, `tests/test_routing.py` |
| 7 | Checkpointing (Deterministic) | 4 | 2 | `src/graph/checkpoint.py`, `tests/test_checkpoint_resume.py` |
| 8 | Structured output | 3 | 2 | node schemas, `tests/test_structured_output.py` |
| 9 | Pattern implementation | 6 | 2 | `docs/agent-pattern-rationale.md`, `src/graph/supervisor.py` |
| 10 | Multi-agent orchestration + transcript | 7 | 2 | `evidence/phase2_orchestration_transcript.md` |
| 11 | Reflection / self-healing | 5 | 4 | `src/reflection/self_healing_loop.py`, `evidence/phase4_reflection_trace.md` |
| 12 | Write/select/compress/isolate | 5 | 3 | `docs/context-engineering.md`, `src/context/` |
| 13 | Compression middleware | 4 | 3 | `src/context/summarization_middleware.py` |
| 14 | Context quarantine | 3 | 3 | `src/context/quarantine.py` |
| 15 | Tiered memory | 5 | 3 | `src/memory/short_term.py`, `long_term_store.py` |
| 16 | Cross-session persistence (Deterministic) | 6 | 3 | `tests/test_cross_session_persistence.py`, `evidence/phase3_memory_cross_session_test_output.log` |
| 17 | Eviction policy | 3 | 3 | `src/memory/eviction_policy.py` |
| 18 | Custom MCP server (Deterministic) | 6 | 3 | `mcp_server/` |
| 19 | Adapter integration + tool-call log | 5 | 3 | `evidence/phase3_mcp_tool_call_transcript.md` |
| 20 | Integration decision | 3 | 3 | `docs/mcp-integration-decision.md` |
| 21 | Agentic-RAG tool | 4 | 4 | `src/rag/`, `tests/test_rag_tool_invocation.py` |
| 22 | Reproducibility / secrets | 4 | 5 | `README.md`, `.env.example` |

**Marks per phase:** Phase 1 = 10, Phase 2 = 37, Phase 3 = 40, Phase 4 = 9,
Phase 5 = 4. Total = 100. ✓

**Coverage check:** all 12 ACs, all 8 NFRs, and all 22 rubric parameters appear
in exactly one phase above. No item is unassigned or double-assigned.

---

## 6. Git & Branching Strategy

**Branch structure — a linear stack, each branch off the previous:**

```
main
 └─ feature/business-case              (Phase 1)
     └─ feature/langgraph-core          (Phase 2)
         └─ feature/mcp-context-memory  (Phase 3)
             └─ feature/rag-reflection  (Phase 4)
                 └─ feature/polish-reproducibility  (Phase 5)
                     └─ feature/agent-enhancements  (Phase 6 — Good-to-Have completion, added after Phase 5's MR was merged)
```

Every branch is ultimately off `main` (transitively, through the stack) but is
created off the tip of the phase that precedes it, not off `main` directly —
except `feature/business-case`, which is the only branch created off `main`.

**`main`'s first commit** contains only `README.md` (placeholder) and
`.gitignore` — nothing else. No further commits are made directly to `main`
after this; `.gitignore` from the first commit already excludes `.env` and any
local SQLite/Chroma data files (see the note below), so there is no window
between repo creation and the Phase 1 seed commit where a secret or local data
file could land in history unignored.

**Work happens only on phase branches.** Each phase's commits land on its own
branch, in small single-purpose commits, until every AC/NFR/rubric item
assigned to that phase (Section 5) is covered by a committed artifact on that
branch.

**Merging happens later, on the office laptop, via GitLab MR** — not locally.
For each phase branch, in strict branch order (`feature/business-case` first,
then `feature/langgraph-core`, and so on): open an MR against `main`, merge
using the merge-commit method with squash disabled, so the merge is a true
`--no-ff`-equivalent merge commit that preserves the branch's individual
commits. No branch is merged out of order, and no branch is merged before the
one it stacks on has itself been merged into `main`.

**Rubric linkage.** This workflow satisfies `docs/ref_doc.md` Section 8.1's
requirement: *"PR-driven Git history: at least 3 PR-driven merges
(`git merge --no-ff`); no direct pushes to main."* Five phase branches merged
via five GitLab MRs (merge-commit method) exceeds the minimum of 3, and the
only commit made directly to `main` outside of an MR is the single initial
placeholder commit, which precedes any branch work and contains no
application code or evidence artifacts. `feature/agent-enhancements` (Phase
6) is a sixth branch, opened after Phase 5's MR was already merged, and gets
its own sixth MR — it does not change the "at least 3" requirement, which
was already satisfied by the original five.
