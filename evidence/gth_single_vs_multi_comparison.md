# Good-to-Have: Single-vs-Multi-Agent Comparison (`docs/ref_doc.md` Section 8.2, NFR-06)

`src/single_agent/investigate.py` gives one Gemini ReAct agent
(`langgraph.prebuilt.create_react_agent`) every MCP tool the four-worker
multi-agent pipeline (`src/graph/`) uses split across separate nodes —
`fraud_rules`, `claim_history`, `entity_lookup`, `get_policy_details` — and
lets it decide on its own which to call and produce one combined structured
result. This exists purely to compare against the multi-agent pipeline; see
`docs/single-vs-multi-agent.md` for the design decision this informs. It
does not replace `src/graph/`, which remains the system under evaluation.

## A real bug found and fixed during the first live run

The first live attempt (`claim_001`) failed after genuinely making 4 real
tool calls, on the final step:

```
ValueError: Model 'gemini-3.5-flash-lite' does not support model
prefilling. The final request turn must be a user message or a function
response.
```

Root cause: `create_react_agent`'s built-in `response_format=` mechanism
asks the model for structured output as a final turn appended directly
after the tool-calling turns — which this Gemini model rejects, since that
request effectively prefills the model's own turn rather than ending on a
user/tool-result turn.

Fix: decouple structured extraction from the ReAct loop entirely.
`_run()` no longer passes `response_format` to `create_react_agent`; instead
it lets the ReAct loop finish in plain text, then makes one separate
`get_llm().with_structured_output(SingleAgentResult)` call whose message
list ends on a fresh `HumanMessage` (the extraction prompt) appended after
the full transcript. This is covered by
`tests/test_single_agent.py::test_extraction_calls_final_message_is_a_fresh_human_message`,
which asserts the extraction call's last message is a `HumanMessage` —
exactly the condition that was violated before the fix.

## Live verification (2 claims, ~5-6 tool-call turns + 1 extraction call each)

`claim_001_strong_indicator.json`:

```json
{
  "signal_result": {
    "fraud_signals": [
      "claimed amount 18750.00 exceeds high-value threshold",
      "flagged reason indicates the claimant/entity recurs across prior claims"
    ],
    "matched_fraud_rules": ["high_value_claim_threshold", "repeat_entity_reference"]
  },
  "network_result": {
    "linked_entities": ["ENT-SYN-4471", "SHOP-SYN-19"],
    "shared_entity_prior_claims": ["CLM-SYN-0009", "CLM-SYN-0014"]
  },
  "evidence_summary": { "risk_level": "high" },
  "referral_decision": { "action": "refer_to_siu" }
}
```

Matches the multi-agent pipeline's known findings for `claim_001` (same
linked entities, same shared repair shop, same high/refer_to_siu outcome).

`claim_003_adversarial_narrative.json`:

```json
{
  "signal_result": {
    "fraud_signals": [
      "claimed amount 31200.00 exceeds high-value threshold",
      "flagged reason indicates missing police report or witness corroboration"
    ],
    "matched_fraud_rules": ["high_value_claim_threshold", "missing_supporting_documentation"]
  },
  "network_result": { "linked_entities": ["ENT-SYN-6688"], "shared_entity_prior_claims": [] },
  "evidence_summary": { "risk_level": "high" },
  "referral_decision": { "action": "refer_to_siu" }
}
```

## Observed difference: a missed signal

Both claims land on the same final risk level and referral action as the
multi-agent pipeline. But `claim_003`'s single-agent result is missing the
**rapid policy-to-claim interval** signal — the multi-agent pipeline's
dedicated signal-collection step (see `evidence/gth_second_mcp_server.md`)
specifically catches this by always calling `get_policy_details` and
comparing dates. The single, undirected agent chose which tools to call
itself and did not surface this finding, even though the same tool was
available to it.

This is the concrete argument `docs/single-vs-multi-agent.md` makes in the
abstract, now backed by a real run: splitting responsibilities across
dedicated workers with a fixed tool-call contract per step is more reliable
than trusting one general agent to decide, on its own, which of several
available tools are relevant to a given claim. The multi-agent pipeline
does not depend on the model "remembering" to check policy dates — it
always does, because that is simply what `signal_collection_node_live`
does on every claim.

## Tests

`tests/test_single_agent.py` — 3 tests, mocked (no live calls), same
module-boundary-mocking pattern as `tests/test_rag_tool_invocation.py`.
Confirms: `create_react_agent` is never given `response_format` (the exact
mechanism that failed), the ReAct loop runs exactly once per claim, and the
separate structured-extraction call's final message is a fresh
`HumanMessage`. All passing.
