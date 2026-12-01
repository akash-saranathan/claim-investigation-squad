# Claim Investigation Squad

A multi-agent system that investigates insurance claims. A LangGraph
supervisor routes each flagged claim to specialist workers: one collects
fraud signals, one checks links to other claims, one summarises the evidence,
and one decides whether to refer the claim for review or clear it. The workers
use a custom MCP tool server, engineered context, tiered memory, and an
agentic retrieval step over a fraud-typology knowledge base.

The project runs fully offline by default with deterministic rules. A `--live`
mode swaps in Google Gemini for the reasoning steps.

## Table of contents

- [Why it matters](#why-it-matters)
- [Key features](#key-features)
- [How it works](#how-it-works)
- [Design decisions](#design-decisions)
- [Results and evaluation](#results-and-evaluation)
- [Example output](#example-output)
- [Tech stack](#tech-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Testing](#testing)
- [Limitations](#limitations)
- [Documentation](#documentation)
- [License](#license)

## Why it matters

Claims teams review large volumes of claims, and most are routine. Suspicious
ones need the same checks every time: unusually high amounts, claimants who
recur across claims, shared repair shops, and narratives that do not match the
facts. Doing these checks by hand is slow and inconsistent. This project
automates the triage step. It collects the signals, links the claim to related
claims, and produces a recommendation with a written rationale. A person still
makes the final decision.

## Key features

- **Supervisor-routed workers.** Routing depends on the state of the claim,
  not a fixed pipeline. Signal-free claims skip network analysis.
- **Custom MCP tool servers.** One server exposes claim history, fraud rules
  and entity lookup. A second, independent server looks up policy details to
  detect a rapid policy-to-claim interval.
- **Quarantined narrative text.** Claimant-written narrative is treated as
  untrusted data and kept separate from instructions.
- **Tiered memory.** Short-term working memory per session, plus a Chroma
  long-term store with TTL and importance-weighted eviction. Memory persists
  across sessions.
- **Agentic retrieval.** The agent decides whether to query the
  fraud-typology index.
- **Reflection and self-healing.** Failed tool calls or low-confidence
  judgements are retried, with a retry cap and a timeout.
- **Cross-claim link analysis.** Finds entities shared by more than one claim,
  such as a claimant or repair shop.
- **Deterministic default.** Runs with no API key and no network access.
- **Optional live mode.** Uses Gemini for the reasoning steps with `--live`.

## How it works

```mermaid
flowchart LR
    A[Claim JSON] --> S{Supervisor}
    S -->|signals found| SC[Signal collection]
    SC -->|links to other claims| NA[Network analysis]
    SC --> ES[Evidence summary]
    NA --> ES
    ES -->|HIGH risk| R[Referral: draft SIU referral]
    ES -->|LOW or MEDIUM risk| C[Clearance: draft clearance note]
    S -->|no signals| ES
    SC <-->|MCP tools| M[(MCP servers)]
    ES <-->|typology lookup| G[(Fraud-typology index)]
```

| Stage | Module | What it does |
|---|---|---|
| Intake | `src/interface/cli.py` | Loads a claim JSON and starts the graph. |
| Quarantine | `src/context/quarantine.py` | Marks the claim narrative as untrusted data. |
| Supervisor | `src/graph/supervisor.py` | Routes the claim to the next worker based on state. |
| Signal collection | `src/graph/workers/signal_collection.py` | Calls MCP tools and matches fraud rules. |
| Network analysis | `src/graph/workers/network_analysis.py`, `src/analysis/link_analysis.py` | Finds shared entities across claims. |
| Evidence summary | `src/graph/workers/evidence_summary.py` | Writes a summary and risk level, using the typology lookup when the agent chooses to. |
| Referral or clearance | `src/graph/workers/referral.py` | Drafts an SIU referral for HIGH risk, or a clearance note otherwise. |
| Reflection | `src/reflection/self_healing_loop.py` | Retries failed calls and low-confidence results, within a cap. |
| Memory | `src/memory/` | Keeps working memory and the long-term store. |

The graph state is checkpointed to SQLite, so a run can pause and resume.

## Design decisions

- **LangGraph supervisor over a fixed pipeline.** Routing reflects the claim.
  A fixed chain would run every worker on every claim, including ones with
  nothing to check. See [docs/agent-pattern-rationale.md](docs/agent-pattern-rationale.md).
- **Deterministic default, live mode opt-in.** Tests and the default run need
  no API key, so results are repeatable and free. Gemini is used only when
  `--live` is passed. Each node has a deterministic version and a `_live`
  version. Routing stays deterministic in both, because it is plumbing rather
  than reasoning.
- **Separate MCP servers.** The policy lookup is its own server, so it can be
  changed or replaced without touching the claims tools. See
  [docs/mcp-integration-decision.md](docs/mcp-integration-decision.md).
- **Quarantine for narrative text.** Claim narratives come from claimants, so
  they can contain instructions. They are kept as data and never treated as
  commands. See [docs/context-engineering.md](docs/context-engineering.md).
- **Bounded reflection.** Retries have a cap and a timeout, so a failing tool
  cannot loop forever.
- **Single-agent comparison.** A single ReAct agent with the same tools is
  included to compare against the multi-agent design. See
  [docs/single-vs-multi-agent.md](docs/single-vs-multi-agent.md).
- **Memory policy.** Long-term memory has TTL and importance-based eviction.
  See [docs/memory-policy.md](docs/memory-policy.md).

## Results and evaluation

The only run recorded in this repository is on the three synthetic sample
claims, using the deterministic default. The full log is in
[evidence/phase5_full_run_log.json](evidence/phase5_full_run_log.json).

| Sample claim | Risk | Action | Main signals |
|---|---|---|---|
| `claim_001_strong_indicator` | high | refer to SIU | amount above the high-value threshold; claimant linked to prior claims |
| `claim_002_low_risk` | low | clear | no fraud signals or entity links |
| `claim_003_adversarial_narrative` | medium | clear | amount above the high-value threshold; no police report reference |

The test suite passes: 89 tests, run with `python -m pytest tests/` on the
deterministic default. It took about 4 minutes.

These numbers describe three hand-written claims. They do not measure accuracy
on real claims, and they do not measure the live Gemini mode.

## Example output

Excerpt from the referral decision for `claim_001_strong_indicator`, as
recorded in the run log:

```json
"referral_decision": {
  "action": "refer_to_siu",
  "rationale": "high risk: claimed amount 18750.00 exceeds high-value threshold; flagged reason indicates the claimant/entity recurs across prior claims; entity linked to prior claims: CLM-SYN-0009, CLM-SYN-0014"
}
```

## Tech stack

- **Orchestration:** LangGraph, `langgraph-checkpoint-sqlite`
- **Tools:** MCP (`mcp`), `langchain-mcp-adapters`
- **LLM:** Google Gemini via `langchain-google-genai`
- **Memory and retrieval:** LangMem, ChromaDB, sentence-transformers
- **Validation:** Pydantic
- **UI:** Streamlit
- **Agent-to-agent demo:** `a2a-sdk`
- **Tests:** pytest

## Repository structure

```
src/
  graph/           supervisor, state, checkpointing, workers
  context/         quarantine and summarisation middleware
  memory/          short-term, long-term store, eviction, LangMem insights
  rag/             fraud-typology index and retrieval tool
  reflection/      self-healing loop
  analysis/        cross-claim link analysis
  single_agent/    single-agent comparison
  interface/       CLI and Streamlit app
  config.py, llm.py, mcp_client.py
mcp_server/        claim history, fraud rules, entity lookup (stdio MCP server)
policy_mcp_server/ policy details (second stdio MCP server)
a2a_demo/          standalone referral recommendation agent over A2A
sample_claims/     three synthetic claims
data/              fraud-typology corpus
tests/             pytest suite
docs/              design notes
evidence/          committed run logs and traces
```

## Getting started

### 1. Clone

```
git clone https://github.com/akash-saranathan/claim-investigation-squad.git
cd claim-investigation-squad
```

### 2. Install

```
python -m venv venv
venv\Scripts\activate         # Windows
source venv/bin/activate      # macOS / Linux
pip install -r requirements.txt
```

### 3. Configure (optional, only for live mode)

Skip this step for the default run. For live mode, see
[Configuration](#configuration).

### 4. Run

Run every sample claim through the deterministic graph:

```
python -m src.interface.cli
```

Run one claim:

```
python -m src.interface.cli sample_claims/claim_001_strong_indicator.json
```

Run with live Gemini reasoning:

```
python -m src.interface.cli sample_claims/claim_001_strong_indicator.json --live
```

### Command reference

| Command | What it does |
|---|---|
| `python -m src.interface.cli` | Runs all claims in `sample_claims/` with the deterministic graph. |
| `python -m src.interface.cli <file>` | Runs one claim file. |
| `python -m src.interface.cli <file> --live` | Runs one claim with Gemini reasoning. Needs `GEMINI_API_KEY`. |
| `streamlit run src/interface/streamlit_app.py` | Opens the Streamlit UI: routing path, memory search, and the Memory Insights panel. |
| `python -m a2a_demo.run_demo` | Starts the A2A referral recommendation demo. |
| `python -m pytest tests/` | Runs the test suite. |

## Configuration

Copy `.env.example` to `.env` and set the values:

| Variable | Required | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Only for `--live` and the live Streamlit features | Google Gemini API key. |
| `GEMINI_MODEL` | No | Overrides the default model, `gemini-3.5-flash-lite`. |

`.env` is git-ignored. Never commit it.

## Testing

```
python -m pytest tests/
```

The suite uses the deterministic graph, so it makes no Gemini calls and works
with or without an API key.

## Limitations

- **Small evaluation.** Results cover three synthetic claims. No accuracy
  figures exist for real claims.
- **Synthetic data.** All claims, claimants, shops, policies and typologies are
  invented for this project.
- **Medium risk is cleared.** By design, LOW and MEDIUM claims go to clearance,
  not referral. A MEDIUM claim with real concerns would be cleared by the
  current rules.
- **Live mode not benchmarked here.** The repository has no recorded
  evaluation of live Gemini output.
- **Local storage only.** SQLite and Chroma files stay on the machine that runs
  the project. There is no shared or hosted store.
- **Prompt-injection resistance is not measured.** One adversarial sample is
  included, but that does not establish general resistance.
- **Not a claims system.** The output is a recommendation for a reviewer, not a
  coverage or payment decision.

## Documentation

- [docs/business-case.md](docs/business-case.md): problem, actors, scope and success measures
- [docs/agent-pattern-rationale.md](docs/agent-pattern-rationale.md): the supervisor-router pattern
- [docs/single-vs-multi-agent.md](docs/single-vs-multi-agent.md): supervisor-plus-workers against a single agent
- [docs/context-engineering.md](docs/context-engineering.md): how context is written, selected, compressed and isolated
- [docs/memory-policy.md](docs/memory-policy.md): memory tiers, TTL and eviction
- [docs/mcp-integration-decision.md](docs/mcp-integration-decision.md): choice of MCP servers and tools
- [evidence/](evidence/): committed run logs and traces, including
  [phase5_full_run_log.json](evidence/phase5_full_run_log.json)

## License

MIT. See [LICENSE](LICENSE).
