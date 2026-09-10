# Acceptance Criteria — Testable Form

Each criterion below restates the corresponding AC-NN from `docs/ref_doc.md`
Section 5.1 as a concrete, testable check, with the artifact that proves it.
Status reflects which build phase (see `plan.md` Section 1) has landed; the
artifact column is finalized once that phase's branch carries the work. See
`plan.md` Section 1a for which nodes are required to make live Gemini calls
(as opposed to deterministic stub logic) starting Phase 3, and why AC-11 and
AC-12 specifically cannot be satisfied without one.

| ID | Testable check | Phase | Evidence artifact | Status |
|---|---|---|---|---|
| AC-01 | `src/graph/state.py` defines a Pydantic model used as the shared state type on every graph node; `tests/test_state.py` asserts the model's required fields and that a node signature is typed against it. | 2 | `src/graph/state.py`, `tests/test_state.py` | done |
| AC-02 | Given a flagged claim, the supervisor node routes it to at least one of the signal-collection, network-analysis, evidence-summary, or referral workers, visible in `evidence/phase2_orchestration_transcript.md`. | 2 | `src/graph/supervisor.py`, `evidence/phase2_orchestration_transcript.md` | done |
| AC-03 | Two distinct conditional edges, both driven by `route_from_supervisor`: (1) network-analysis is skipped for signal-free claims; (2) a claim assessed HIGH risk routes to the `referral` node (drafts an SIU referral), a LOW/MEDIUM-risk claim routes to the `clearance` node instead (drafts a clearance note) — the ref_doc.md AC-03 example verbatim. `tests/test_routing.py` exercises all branches, including full-graph node-visit assertions proving `referral` and `clearance` are mutually exclusive per run. | 2 | `src/graph/supervisor.py`, `src/graph/workers/referral.py` (see `plan.md` D-5, D-6), `tests/test_routing.py`, `evidence/phase2_orchestration_transcript.md` | done |
| AC-04 | Every node-to-node handoff passes a validated Pydantic object; `tests/test_structured_output.py` asserts that malformed output is rejected before it reaches the next node. | 2 | node schemas, `tests/test_structured_output.py` | done |
| AC-05 | A claim investigation can be interrupted mid-graph and resumed from the same point using the configured checkpointer; `tests/test_checkpoint_resume.py` pauses a run, restarts the process, and resumes it. | 2 | `src/graph/checkpoint.py`, `tests/test_checkpoint_resume.py` | done |
| AC-06 | A fact written to working memory in one turn (e.g. an entity flag) is retrievable by a later turn in the same session; `tests/test_memory_recall.py` asserts recall (short-term exact-key recall + long-term semantic recall, proven with different wording than the stored fact). | 3 | `src/memory/short_term.py`, `src/memory/long_term_store.py`, `tests/test_memory_recall.py` | done |
| AC-07 | A new session, given only the persisted store, recalls a fact written by a prior session; `tests/test_cross_session_persistence.py` proves this with two independent store connections opened back-to-back (the second shares no in-memory state with the first — anything recalled came from disk), with its committed output log. | 3 | `tests/test_cross_session_persistence.py`, `evidence/phase3_memory_cross_session_test_output.log` | done |
| AC-08 | Memory entries are evicted or down-weighted according to a documented TTL / LRU / importance policy; `tests/test_eviction_policy.py` asserts an entry is evicted once its policy condition is met, and that a high-importance entry survives past TTL. | 3 | `src/memory/eviction_policy.py`, `tests/test_eviction_policy.py`, `docs/memory-policy.md` | done |
| AC-09 | The custom MCP server exposes at least 2 tools and 1 resource relevant to claim investigation; `tests/test_mcp_server.py` connects a real MCP client to the server as a subprocess over stdio and calls each over the actual protocol. | 3 | `mcp_server/`, `tests/test_mcp_server.py` | done |
| AC-10 | The agent, via `langchain-mcp-adapters`, invokes an MCP server tool as part of a claim investigation; `evidence/phase3_mcp_tool_call_transcript.md` is a committed transcript of that invocation. Worker nodes still use Phase 2 stub data as of this commit — wiring them to call these tools, with the model deciding tool use, is the pending Gemini upgrade (`plan.md` Section 1a). | 3 | `src/mcp_client.py`, `evidence/phase3_mcp_tool_call_transcript.md`, `tests/test_mcp_adapter_integration.py` | done |
| AC-11 | Given a claim needing a fraud-typology lookup, the agent decides to call the agentic-RAG tool rather than the tool being invoked unconditionally on every claim; `tests/test_rag_tool_invocation.py` and `evidence/phase4_rag_decision_trace.md` show the decision point. | 4 | `src/rag/`, `tests/test_rag_tool_invocation.py`, `evidence/phase4_rag_decision_trace.md` | pending |
| AC-12 | On a simulated tool failure or low-confidence output, the graph re-plans or retries rather than terminating with an unhandled error; `tests/test_reflection_loop.py` and `evidence/phase4_reflection_trace.md` show the recovery. | 4 | `src/reflection/self_healing_loop.py`, `evidence/phase4_reflection_trace.md`, `tests/test_reflection_loop.py` | pending |

See `plan.md` Section 5 for the full cross-check of every AC-NN, NFR-NN, and
rubric parameter against its phase and evidence artifact.
