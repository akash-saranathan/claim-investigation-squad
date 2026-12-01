# Good-to-Have: Second MCP Server (`docs/ref_doc.md` Section 8.2)

`policy_mcp_server/` is a second, independent MCP server (SQLite-backed,
stdio transport, its own process — separate from `mcp_server/`, the
AC-09/AC-10 server) exposing `get_policy_details(policy_number)`.

This is a genuinely new capability, not a decorative duplicate: nothing in
the system previously had access to a policy's start date, so the "Rapid
Policy-to-Claim Interval" typology already present in
`data/fraud_typology_corpus/rapid_policy_claim.md` could never actually be
detected. `claim_003`'s synthetic policy (`POL-SYN-77890`) is seeded to
start 2026-07-20, only 12 days before its incident date (2026-08-01),
specifically to exercise this.

## Protocol-level tests (`tests/test_policy_mcp_server.py`)

Same pattern as `mcp_server/`'s tests — a real MCP client connects to the
server as a subprocess over stdio: tool discovery, a known policy lookup,
an unknown policy returning empty rather than erroring. 3/3 passing.

## Shared adapter integration (`src/mcp_client.py`)

`MultiServerMCPClient` natively supports multiple servers — both
`mcp_server/` and `policy_mcp_server/` are registered in the same
connection dict, so `get_mcp_tools()` returns tools from both servers
merged into one list. Confirmed via
`tests/test_mcp_adapter_integration.py::test_adapter_exposes_the_second_
servers_policy_tool_too` and `test_adapter_can_invoke_get_policy_details_tool`.

## Wired into the live pipeline (`signal_collection_node_live`)

`get_policy_details` is now called alongside `fraud_rules`/`claim_history`
in every live signal-collection step, with the system prompt telling Gemini
to treat a short policy-to-incident interval as a `rapid_policy_claim`
signal when genuinely present.

## Live verification (1 call spent on this specific check — part of the
normal ~6-call `claim_003` run)

`python -m src.interface.cli sample_claims/claim_003_adversarial_narrative.json --live`

Result — the new signal correctly fired:

```json
"fraud_signals": [
  "claimed amount 31200.00 exceeds high-value threshold",
  "flagged reason indicates missing police report or witness corroboration",
  "rapid policy-to-claim interval"
],
"matched_fraud_rules": [
  "high_value_claim_threshold",
  "missing_supporting_documentation",
  "rapid_policy_claim"
]
```

The RAG step also correctly retrieved the matching "Rapid Policy-to-Claim
Interval" typology reference on its own, without being told which typology
applied.

## A real finding caught and fixed during this verification

The first live run's reflection judgment scored this exactly at the retry
threshold (confidence 0.6) with reasoning stating the rapid-policy signal
was *"not present in the input data"* — technically true from the
reflection step's point of view: `original_input` (the string passed to
`reflect_on_output`) only contained bare claim fields, not the actual tool
results, so the reflector had no way to verify the new signal was grounded
in real `get_policy_details` data rather than invented.

Fixed by changing `_attempt_signal_collection` to return the tool results
alongside the produced `SignalCollectionResult`, and having `describe_output`
include both — so the reflection step can actually check a signal against
the data that justified it. Re-verified: confidence rose from **0.6 to
0.95**, with the reasoning now correctly citing the actual dates ("policy
start date (2026-07-20) and incident date (2026-08-01)") instead of calling
the signal unsupported.
