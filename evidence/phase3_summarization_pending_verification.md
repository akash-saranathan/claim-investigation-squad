# NFR-08 Summarization Middleware — Pending Live Verification

`src/context/summarization_middleware.py` is implemented against a real
`ChatGoogleGenerativeAI` client call — not a fixed template — but has not
yet been run against the live Gemini API, because `GEMINI_API_KEY` is not
configured in this environment yet.

**What is verified today** (`tests/test_summarization_middleware.py`):
- `needs_compression()` — the pure length-threshold check.
- `compress_thread()` refuses to run without a real API key (raises
  `RuntimeError`), rather than silently falling back to a template or a
  mocked result.

**What is explicitly not verified yet:** that `compress_thread()` produces a
correct, faithful summary when actually called against Gemini. This has
deliberately not been tested with a mocked model response — a mock would
prove nothing about real summarization quality and risks this being
mistaken for "done."

**Action required once `GEMINI_API_KEY` is supplied:** run `compress_thread`
against a real long investigation thread, inspect the output for fidelity
(no invented facts, correct handling of a quarantined narrative block per
`src/context/quarantine.py`), and commit that run's transcript here (or as a
new `evidence/phase3_summarization_live_run.md`) before NFR-08 / the
Context Engineering rubric category is considered fully closed.
