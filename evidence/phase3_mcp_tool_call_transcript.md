# Phase 3 MCP Tool-Call Transcript (AC-10)

Committed evidence that the agent invokes the custom MCP server's tools through `langchain-mcp-adapters` (`src/mcp_client.py`), against the real server process over stdio (`mcp_server/server.py`) — not a mock. Input is `sample_claims/claim_001_strong_indicator.json`.

Note: as of this commit, worker nodes in `src/graph/workers/` still use Phase 2's deterministic stub data (see `docs/plan.md` Section 1a) — this transcript proves the adapter/tool-invocation layer itself works end-to-end. Wiring the worker nodes to call these tools instead of the stubs, with the model deciding tool use, is the Phase 3 Gemini upgrade that lands once a `GEMINI_API_KEY` is available.

## Tools discovered via the adapter

```json
[
  "claim_history",
  "entity_lookup",
  "fraud_rules"
]
```

## Tool invocations

### `claim_history`

Arguments:
```json
{
  "claimant_id": "ENT-SYN-4471"
}
```

Result:
```json
{
  "claimant_id": "ENT-SYN-4471",
  "prior_claims": [
    {
      "claim_id": "CLM-SYN-0009",
      "claim_type": "auto_collision",
      "outcome": "paid"
    },
    {
      "claim_id": "CLM-SYN-0014",
      "claim_type": "auto_collision",
      "outcome": "paid"
    }
  ]
}
```

### `fraud_rules`

Arguments:
```json
{
  "claimed_amount": 18750.0,
  "flagged_reason": "claimant_id ENT-SYN-4471 appears on two other closed claims in the last 9 months with the same repair shop reference SHOP-SYN-19"
}
```

Result:
```json
{
  "matched_fraud_rules": [
    "high_value_claim_threshold",
    "repeat_entity_reference"
  ],
  "fraud_signals": [
    "claimed amount 18750.00 exceeds high-value threshold",
    "flagged reason indicates the claimant/entity recurs across prior claims"
  ]
}
```

### `entity_lookup`

Arguments:
```json
{
  "claimant_id": "ENT-SYN-4471"
}
```

Result:
```json
{
  "linked_entities": [
    "ENT-SYN-4471",
    "SHOP-SYN-19"
  ],
  "shared_entity_prior_claims": [
    "CLM-SYN-0009",
    "CLM-SYN-0014"
  ]
}
```

