# MCP Integration Decision

`docs/ref_doc.md` Section 4 fixes MCP as the required interoperability layer
(MCP Python SDK server + `langchain-mcp-adapters`). This doc records why that
is the right choice for this project's three domain lookups (claim history,
fraud rules, entity links), compared to the alternatives.

## Alternatives considered

**Direct API calls.** If claim history / fraud rules / entity links were
real backend services, the workers could call them with `requests` or a
generated client directly. Rejected here because it couples every worker to
a specific transport and auth scheme per service, and gives up the
uniform, model-introspectable tool schema that `langchain-mcp-adapters`
derives automatically from the MCP server's tool definitions — the agent
would need hand-written tool wrappers duplicating what MCP already provides.

**Direct database access.** The Open-Source & No-Docker Rule
(`docs/ref_doc.md` Section 3.4) rules out an external database service
outright — everything must run from pip + Python alone. Even setting that
aside, direct DB access from worker code would bypass any rule/validation
layer the server enforces (e.g., the fraud rule thresholds in
`mcp_server/data.py`) and would need its own schema/connection management
duplicated across every consumer.

**A2A (agent-to-agent).** A2A is the right fit when two independent agents
(potentially different frameworks, different ownership) need to negotiate
and communicate as peers. Here there is one agent (the claim-investigation
graph) consuming three simple, stateless domain lookups — there's no second
agent to peer with, so A2A would add a protocol layer with nothing on the
other end to justify it.

## Why MCP + langchain-mcp-adapters

- The three lookups (`claim_history`, `fraud_rules`, `entity_lookup`) and the
  one resource (`fraud_indicator_catalog`) are exactly what MCP's
  tools/resources model is for: small, named, schema-described capabilities
  a model can discover and call, without the agent needing hand-written
  bindings per capability.
- `langchain-mcp-adapters` converts the server's tools into LangChain
  `Tool` objects (`src/mcp_client.py`) with no per-tool glue code — adding a
  fourth MCP tool later requires no change on the agent side at all.
- Running over stdio (`mcp_server/server.py`, `python -m mcp_server.server`)
  keeps the whole system inside the Open-Source & No-Docker Rule: no network
  port, no external service, launched as a subprocess exactly like any other
  local dependency.
- It stays swappable: the server itself doesn't know or care whether its
  data eventually comes from a real claims database — only
  `mcp_server/data.py` would need to change, not the agent or the adapter
  wiring.

## Current status (Phase 3)

The server (`mcp_server/`) and the adapter client (`src/mcp_client.py`) are
built and tested end-to-end over the real MCP protocol — see
`tests/test_mcp_server.py`, `tests/test_mcp_adapter_integration.py`, and
`evidence/phase3_mcp_tool_call_transcript.md`. The worker nodes
(`src/graph/workers/`) still use Phase 2's deterministic stub data rather
than calling these tools; that rewiring is the Phase 3 Gemini upgrade
tracked in `plan.md` Section 1a, pending a `GEMINI_API_KEY`.
