# Agent Pattern Rationale

## Pattern: supervisor-router loop

The graph (`src/graph/build_graph.py`) uses a supervisor-router loop: a
`supervisor` hub node with no logic of its own, paired with a routing
function (`route_from_supervisor`, `src/graph/supervisor.py`) registered as a
LangGraph conditional edge. Every worker node returns control to the
supervisor when it finishes; the supervisor's routing function inspects the
shared state and dispatches to whichever specialized worker has not yet run,
in order: signal-collection -> network-analysis -> evidence-summary ->
referral -> end.

## Why this pattern, not a static linear pipeline

A fixed sequence of four function calls (no graph, no supervisor) would be
simpler to write, but it cannot express the conditional routing the rubric
and `docs/ref_doc.md` AC-03 explicitly require (see Section 7.2), and it
gives up the ability to skip a worker based on state — the network-analysis
skip path added for AC-03 is a direct consequence of routing being a
first-class, inspectable decision rather than an implicit sequence.

## Why this pattern, not a single ReAct agent

A single agent reasoning in a ReAct loop (thought -> tool call -> observation
-> ...) over one large prompt was considered and rejected here for the same
reasons given in `docs/single-vs-multi-agent.md`: it would mix every
subtask's context into one thread, working against the context-isolation and
compression goals of Phase 3, and it would make the four-worker structure the
rubric scores under "Multi-agent orchestration" implicit in the agent's
reasoning rather than explicit in the graph.

## Current worker implementation (Phase 2) vs. later phases

The four worker nodes currently contain small deterministic rule sets — a
keyword/threshold check in `signal_collection.py` and a lookup table in
`network_analysis.py` — standing in for what will become live calls through
the custom MCP server (`AC-09`/`AC-10`, Phase 3) and, where genuine judgment
is needed, Gemini-backed reasoning. This keeps Phase 2 testable end-to-end
without external dependencies (no API key, no running MCP server) while
proving out the graph topology, routing, and structured handoffs the
worker logic will run inside once Phase 3 replaces the stubs. The graph
shape itself — supervisor, four workers, conditional routing, checkpointer —
does not change between Phase 2 and later phases; only what each worker does
internally changes.
