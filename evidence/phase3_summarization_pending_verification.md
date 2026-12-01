# NFR-08 Summarization Middleware — Live Verification (VERIFIED)

`src/context/summarization_middleware.py`'s `compress_thread()` was run for
real against the live Gemini API (`gemini-3.5-flash-lite`), 1 call, as part
of the Phase 3 Gemini live-verification pass (see also
`evidence/phase3_gemini_live_verification.md`).

**What was verified today** (in addition to what was already covered by
`tests/test_summarization_middleware.py`'s non-call tests — the threshold
check and the no-API-key guard):
- A synthetic investigation thread (4,347 chars, above the 4,000-char
  `COMPRESSION_THRESHOLD_CHARS`) covering a full claim's worth of turns
  (flagging, fraud-rule match, entity link, risk assessment, referral) was
  passed to `compress_thread()`.
- The result correctly preserved every fact material to the
  referral/clearance decision (claim amount, both matched fraud rules, the
  specific linked entity and shared prior claim ids, the risk level, and the
  referral outcome) without inventing anything — genuine compression, not a
  template.

## Input (excerpt — full thread was ~3x this, repeated turns condensed here for length)

```
Claim CLM-SYN-0001 investigation thread:
Turn 1: Claim flagged for review. Claimant ENT-SYN-4471 filed an auto collision
claim for $18,750.00. Vehicle was rear-ended at a stoplight...
Turn 2: Signal-collection worker ran the fraud_rules MCP tool. Result: claimed
amount exceeds the high-value threshold ($15,000.00)...
Turn 3: Network-analysis worker ran the entity_lookup MCP tool... linked
entities include SHOP-SYN-19..., shared entity prior claims include
CLM-SYN-0009 and CLM-SYN-0014...
Turn 4: Evidence-summary worker combined both results. Risk assessed as HIGH...
Turn 5: Referral worker drafted an SIU referral...
```
(thread repeated 3x to exceed the compression threshold — 4,347 characters total)

## Output

```
**Fraud Investigation Summary: Claim CLM-SYN-0001**

* **Claim Details:** Auto collision claim filed by claimant ENT-SYN-4471 for $18,750.00 (rear-ended at a stoplight; full bumper and trunk replacement; no witnesses).
* **Fraud Signals & Rules Triggered:**
  * High-value threshold ($15,000.00) exceeded.
  * `repeat_entity_reference` rule matched: claimant appears on two other closed claims in the last 9 months using repair shop reference SHOP-SYN-19.
* **Entity Links:** Claimant ENT-SYN-4471 is linked to repair shop SHOP-SYN-19 and shares prior paid auto collision claims CLM-SYN-0009 and CLM-SYN-0014.
* **Risk Assessment:** HIGH (simultaneous presence of a high-value fraud signal and a documented repeat-claim network pattern through the same repair shop).
* **Prior Decisions / Outcome:** SIU referral drafted. Payout held pending Special Investigation Unit review of the high claim amount and repeat repair shop routing pattern.
```

**Conclusion:** NFR-08 is no longer pending — genuine, faithful compression
confirmed against the live API. 1 call spent for this verification.
