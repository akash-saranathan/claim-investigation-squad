# Phase 4 Agentic-RAG Decision Trace (AC-11)

Committed evidence that the agent decides in-loop whether to call the
fraud-typology lookup tool — "retrieval inside the loop, not a fixed step"
(AC-11's own wording) — rather than a Python `if` gating the call. Both
cases below use `src/rag/rag_tool.py`'s `decide_and_lookup_typology()`
against the live Gemini API (`gemini-3.5-flash-lite`). 2 calls total.

## Case 1: claim with genuine fraud signals — decides to call the tool

Input (evidence summary text):
```
claimed amount 18750.00 exceeds high-value threshold; flagged reason
indicates the claimant/entity recurs across prior claims; entity linked to
prior claims: CLM-SYN-0009, CLM-SYN-0014
```

Result:
```json
{
  "called_tool": true,
  "tool_call_args": {
    "query": "frequent claimant entity recurring across prior claims high value threshold"
  },
  "lookup_result": "# Typology: Repeat-Claimant Pattern\n\n... (retrieved typology text, top match) ...\n\n# Typology: Rapid Policy-to-Claim Interval\n\n... (second match) ..."
}
```

The model formed its own search query and retrieved the exactly-relevant
"Repeat-Claimant Pattern" typology as the top match — a genuine semantic
match to this claim's actual pattern (repeat claimant via the same repair
shop), not a hardcoded lookup.

## Case 2: claim with no fraud signals — decides NOT to call the tool

Input (evidence summary text):
```
no fraud signals or entity links identified
```

Result:
```json
{
  "called_tool": false,
  "lookup_result": null,
  "model_response": "The evidence summary indicates that no fraud signals or entity links have been identified for this claim. As there are no indicators of potential fraud to investigate further, a typology lookup is not necessary."
}
```

The model correctly withheld the tool call and explained why — proving the
decision is genuinely conditional, not "always call the tool when
available."

## Calls spent

| Case | Calls |
|---|---|
| Claim with signals (decides to call) | 1 |
| Claim with no signals (decides not to call) | 1 |
| **Total** | **2** |
