# Fraud Investigation Copilot

Multi-agent claim investigation system built on LangGraph, with a custom
MCP tool server, engineered context, tiered memory, and an agentic-RAG
fraud-typology lookup.

## Quick start

```
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

python -m src.interface.cli
```

That single command runs every claim in `sample_claims/` through the graph
end to end and prints each one's full state and outcome — no API key
required (it uses the deterministic default graph). This is the
reproducibility path referenced by NFR-02.

To run a single claim instead of the whole directory:

```
python -m src.interface.cli sample_claims/claim_001_strong_indicator.json
```

### Running with live Gemini reasoning

By default the graph uses deterministic, rule-based worker logic so the
system runs for free with no API key. To use the real Gemini-backed
reasoning (genuine natural-language analysis, live MCP tool calls, the
agentic-RAG decision, and the reflection/self-healing loop):

1. Copy `.env.example` to `.env` and fill in `GEMINI_API_KEY` (never commit
   `.env` — it's already git-ignored).
2. Run with `--live`:

```
python -m src.interface.cli sample_claims/claim_001_strong_indicator.json --live
```

### Secondary UI

A Streamlit interface over the same graph shows the routing path taken,
lets you search long-term memory, and (after a `--live` run) offers a
read-only "Memory Insights" panel powered by LangMem's
`create_memory_manager` — separate from, and never written to, the real
memory store:

```
streamlit run src/interface/streamlit_app.py
```

This is a secondary, optional interface — the CLI above is the primary,
mandatory reproducibility path and works standalone without it. A few
screenshots of this UI are in `docs/snippets/`.

## Running the test suite

```
python -m pytest tests/
```

The test suite is deterministic and free — none of the tests make a live
Gemini call (the default graph is used throughout), so it runs the same way
with or without `GEMINI_API_KEY` configured.

## Architecture summary

- **Graph** (`src/graph/`): a LangGraph supervisor dispatches a flagged
  claim to four specialized workers — signal-collection, network-analysis,
  evidence-summary, and referral/clearance — via state-driven conditional
  edges (not a fixed pipeline). A SQLite checkpointer supports pause/resume.
- **MCP server** (`mcp_server/`): a custom stdio MCP server exposing
  `claim_history`, `fraud_rules`, and `entity_lookup` tools plus a
  `fraud_indicator_catalog` resource, consumed via `langchain-mcp-adapters`.
  A second, independent MCP server (`policy_mcp_server/`) exposes
  `get_policy_details` and is registered alongside the first via
  `MultiServerMCPClient` — used to detect a rapid policy-to-claim interval.
- **Context engineering** (`src/context/`): write/select/compress/isolate —
  a quarantine boundary for untrusted claim narrative text, and Gemini-backed
  summarization middleware for long threads.
- **Memory** (`src/memory/`): short-term (in-process) working memory plus a
  Chroma-backed long-term semantic store with TTL + importance-weighted
  eviction, proven to persist across sessions.
- **Agentic RAG** (`src/rag/`): a fraud-typology lookup tool the agent
  decides whether to call, not a fixed step.
- **Reflection/self-healing** (`src/reflection/`): retries on tool failure
  or on a genuinely low model-judged confidence score, with an explicit
  retry cap and timeout — not an infinite loop.
- **Cross-claim link analysis** (`src/analysis/link_analysis.py`): surfaces
  entities that appear across more than one claim (shared claimant, shared
  repair shop, etc.) — a genuinely different question from the per-claim
  network-analysis worker above, shown in the Streamlit UI.
- **Single-vs-multi comparison** (`src/single_agent/investigate.py`): a
  single ReAct agent given every MCP tool the four-worker pipeline splits
  across nodes, to compare against the graph above. See
  `docs/single-vs-multi-agent.md` and
  `evidence/gth_single_vs_multi_comparison.md`.
- **A2A demonstration** (`a2a_demo/`, optional bonus beyond what's
  required): a standalone "Referral Recommendation Agent" served over the
  real A2A protocol, independent from the graph above. Run with
  `python -m a2a_demo.run_demo`. See `evidence/gth_a2a_demonstration.md`.

Every node has two implementations: a deterministic default (fast, free, no
API key — what the CLI and test suite use unless `--live` is passed) and a
live Gemini-backed variant (`*_node_live`, used by `--live`). `supervisor`
and its routing function stay deterministic in both modes — routing between
nodes is plumbing, not reasoning, so there's no `_live` variant of it.

## Documentation

- `docs/business-case.md` — problem, actors, scope, success metrics
- `docs/acceptance-criteria.md` — every AC-NN in testable form with its evidence
- `docs/single-vs-multi-agent.md` — why a supervisor + workers, why LangGraph,
  plus the Good-to-Have single-vs-multi comparison run's result (Section 3)
- `docs/agent-pattern-rationale.md` — the supervisor-router pattern
- `docs/context-engineering.md`, `docs/memory-policy.md`,
  `docs/mcp-integration-decision.md` — design rationale for each subsystem
- `evidence/` — committed run transcripts, tool-call logs, and
  live-verification traces, including `gth_second_mcp_server.md`,
  `gth_single_vs_multi_comparison.md`, and `gth_a2a_demonstration.md` for
  the Good-to-Have and bonus write-ups
