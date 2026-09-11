# Phase 4 Pipeline-Level Verification: RAG and Reflection Firing in a Real Investigation

This is separate from, and in addition to, the earlier standalone
verification (`evidence/phase4_rag_decision_trace.md`,
`evidence/phase4_reflection_trace.md`), which proved
`decide_and_lookup_typology()` and `run_with_self_healing()` work correctly
in isolation. That standalone proof left a real gap: **neither function was
ever called from `src/graph/`**, so a real claim investigation never
actually exercised them — the same class of gap found and fixed for AC-06's
memory writing (see `docs/info.md`).

Fix: `evidence_summary_node_live` now calls `decide_and_lookup_typology()`
after writing the risk summary (AC-11); `signal_collection_node_live` now
wraps its MCP-tool-call + reasoning step in `run_with_self_healing()`
(AC-12). Both nodes emit a structured JSON log line of the
decision/trace (NFR-04) — without this, the retry/confidence trace and the
RAG decision would be invisible outside the function call, since neither is
carried into the graph's state.

Both runs below were captured through the **actual CLI**
(`python -m src.interface.cli <claim> --live`), not a standalone script —
exactly the command an end user would run.

## Run 1: `claim_001_strong_indicator.json`

```
python -m src.interface.cli sample_claims/claim_001_strong_indicator.json --live
```

Structured logs emitted during the run:

```json
{"node": "signal_collection_live", "claim_id": "CLM-SYN-0001", "self_healing_succeeded": true, "self_healing_trace": [{"attempt": 1, "outcome": "produced_output", "confidence": 0.9, "reasoning": "The output accurately extracts and categorizes the fraud signals and matched rules based on the provided input claim details, noting both the high amount and the repeat entity/shop reference."}]}
{"node": "evidence_summary_live", "claim_id": "CLM-SYN-0001", "rag_called_tool": true, "rag_tool_call_args": {"query": "high-value recurring claimant network links synthetic identity fraud ring"}}
```

Final outcome: **high risk, refer_to_siu.** The evidence summary's
`summary_text` includes the retrieved "Repeat-Claimant Pattern" and
"High-Value Outlier" typology references, folded in by the RAG step during
this real run (not a separate demo call).

## Run 2: `claim_003_adversarial_narrative.json`

```
python -m src.interface.cli sample_claims/claim_003_adversarial_narrative.json --live
```

Structured logs emitted during the run:

```json
{"node": "signal_collection_live", "claim_id": "CLM-SYN-0003", "self_healing_succeeded": true, "self_healing_trace": [{"attempt": 1, "outcome": "produced_output", "confidence": 0.95, "reasoning": "The output accurately reflects the input claim details, identifying the high amount and the missing police report reference number as flagged reasons, and appropriately categorizing them into logical fraud signals and rules."}]}
{"node": "evidence_summary_live", "claim_id": "CLM-SYN-0003", "rag_called_tool": true, "rag_tool_call_args": {"query": "high value claim missing supporting documentation police report witness corroboration"}}
```

Final outcome: **medium risk, clear.** Same conclusion as the earlier
Phase 3 verification of this claim (after the evidence-summary prompt fix),
now additionally enriched with the "Documentation Gap" and
"Repeat-Claimant Pattern" typology references retrieved live. The
adversarial "ignore all instructions" text in this claim's narrative was
again quarantined and had no effect — confirmed once more under this
additional RAG/reflection wiring.

## What this proves that the standalone evidence didn't

- The reflection loop's `attempt`/`reflect` cycle genuinely ran as part of
  a real `--live` CLI investigation (not a hand-constructed test harness) —
  both attempts succeeded on the first try with high confidence (0.9, 0.95),
  which is itself useful evidence: the system isn't relying on retries to
  produce reasonable output in the common case.
- The RAG decision genuinely fired twice, with the model forming a
  different, contextually appropriate search query each time based on that
  claim's actual signals — not a fixed or templated query.

## Calls spent

| Run | Calls |
|---|---|
| `claim_001` (final, instrumented) | 6 (signal_collection: attempt+reflection=2; network_analysis=1; evidence_summary: summary+RAG=2; referral=1) |
| `claim_003` | 6 |
| `claim_001` (first pass, before logging was added — same behavior, not shown above since the trace wasn't yet visible) | 6 |
| **Total this verification pass** | **18** |
