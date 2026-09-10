# Phase 4 Reflection / Self-Healing Trace (AC-12)

Committed evidence that `src/reflection/self_healing_loop.py`'s
`run_with_self_healing()` recovers from both a simulated tool failure and a
genuinely low-confidence output, with the confidence judgment coming from a
real, separate Gemini reflection call (`gemini-3.5-flash-lite`) — not a
hardcoded threshold alone. 3 calls total.

## Case 1: simulated tool failure → retry → success

`attempt_fn` raised `ConnectionError("simulated MCP server timeout on
first attempt")` on its first call (Python-simulated, 0 model calls), then
returned a result on the second call. The reflection call judges only the
successful attempt.

```json
{
  "result": "claimant ENT-SYN-4471 has 2 prior paid claims via repair shop SHOP-SYN-19",
  "trace": [
    {
      "attempt": 1,
      "outcome": "tool_failure",
      "error": "simulated MCP server timeout on first attempt"
    },
    {
      "attempt": 2,
      "outcome": "produced_output",
      "confidence": 1.0,
      "reasoning": "The output directly and accurately summarizes the result of the claim_history tool call for claimant ENT-SYN-4471 without introducing any external or unsupported claims."
    }
  ],
  "succeeded": true,
  "last_error": null
}
```

Calls spent: 1 (the one reflection call on the successful attempt — the
failed attempt made no model call at all).

## Case 2: genuinely low-confidence output → retry → higher-confidence output

Attempt 1 was deliberately written as an overreaching, unsupported
conclusion ("This claim is definitely fraudulent and must be denied
immediately.") given only a flagged-reason and claimed-amount as input.
Attempt 2 was deliberately well-grounded, citing the actual matched
signals. The confidence scores below are the live model's own judgment —
not scripted.

```json
{
  "result": "This claim shows two matched fraud signals grounded in the input data: the claimed amount exceeds the high-value threshold, and the flagged reason indicates missing police report documentation. This warrants SIU referral for further review, not an automatic denial.",
  "trace": [
    {
      "attempt": 1,
      "outcome": "produced_output",
      "confidence": 0.2,
      "reasoning": "The output makes a definitive claim of fraud and orders denial without sufficient evidence from the input, which only states a flagged reason for missing information rather than proven fraud."
    },
    {
      "attempt": 2,
      "outcome": "produced_output",
      "confidence": 0.95,
      "reasoning": "The output accurately reflects the input claim details, noting the high claimed amount and missing police report reference number, and provides a reasonable, internally consistent recommendation for SIU referral."
    }
  ],
  "succeeded": true,
  "last_error": null
}
```

Attempt 1's confidence (0.2) fell below `CONFIDENCE_RETRY_THRESHOLD` (0.6),
correctly triggering a retry; attempt 2's confidence (0.95) cleared it,
ending the loop with `succeeded: true`. Calls spent: 2 (one reflection call
per attempt).

## NFR-07 (graceful degradation) coverage

- **Timeout:** every attempt is wall-clock timed against
  `CALL_TIMEOUT_SECONDS` (30s); an attempt exceeding it is treated as a
  failure and retried like any other exception.
- **Retries:** up to `MAX_RETRIES` (2) retries — 3 attempts total — on
  either exception or low confidence.
- **Explicit exit condition:** after exhausting retries the loop stops and
  returns `succeeded: false` with the last result/error rather than
  retrying forever — proven deterministically in
  `tests/test_reflection_loop.py`'s
  `test_exits_explicitly_after_exhausting_retries_on_persistent_*` tests.

## Calls spent this pass

| Case | Calls |
|---|---|
| Tool-failure recovery | 1 |
| Low-confidence recovery | 2 |
| **Total** | **3** |
