"""Reflection / self-healing loop (AC-12, NFR-07).

Wraps a step with:
1. Retry on exception (simulated tool failure), up to `max_retries`, each
   attempt wrapped with an explicit `CALL_TIMEOUT_SECONDS` check.
2. Retry on low confidence, where the confidence judgment comes from a
   *separate* Gemini call (`reflect_on_output`) critiquing the attempt's
   output — not a hardcoded threshold alone. `CONFIDENCE_RETRY_THRESHOLD`
   only gates that model-produced value.
3. An explicit exit condition: after `max_retries` retries the loop stops
   and returns whatever it has, flagged `succeeded=False` — it does not
   retry forever.
"""

import time
from typing import Callable, TypeVar

from pydantic import BaseModel

from src.llm import get_llm

T = TypeVar("T")

MAX_RETRIES = 2
CALL_TIMEOUT_SECONDS = 30
CONFIDENCE_RETRY_THRESHOLD = 0.6


class ReflectionJudgment(BaseModel):
    confidence: float
    reasoning: str


_REFLECTION_SYSTEM_PROMPT = (
    "You are the reflection step of a fraud investigation copilot. Given a "
    "prior step's input and output, critique the output: is it "
    "well-grounded in the input, internally consistent, and free of "
    "unsupported claims? Return a confidence score from 0.0 (not "
    "trustworthy) to 1.0 (fully trustworthy) and a short reasoning for the "
    "score."
)


def reflect_on_output(attempted_output: str, original_input: str) -> ReflectionJudgment:
    llm = get_llm().with_structured_output(ReflectionJudgment)
    return llm.invoke(
        [
            {"role": "system", "content": _REFLECTION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"input given: {original_input}\n\noutput produced: {attempted_output}",
            },
        ]
    )


def run_with_self_healing(
    attempt_fn: Callable[[], T],
    describe_output: Callable[[T], str],
    original_input: str,
    max_retries: int = MAX_RETRIES,
) -> dict:
    """Runs `attempt_fn` (no arguments — bind any inputs via closure),
    retrying on exception or low reflected confidence.

    Returns: {"result", "trace", "succeeded", "last_error"}. `trace` is a
    list of per-attempt dicts (outcome + either error, or confidence and
    reasoning), suitable for committing as evidence.
    """
    trace: list[dict] = []
    last_result: T | None = None
    last_error: Exception | None = None

    for attempt_num in range(1, max_retries + 2):
        try:
            start = time.monotonic()
            result = attempt_fn()
            elapsed = time.monotonic() - start
            if elapsed > CALL_TIMEOUT_SECONDS:
                raise TimeoutError(f"attempt {attempt_num} exceeded {CALL_TIMEOUT_SECONDS}s")
        except Exception as exc:
            trace.append({"attempt": attempt_num, "outcome": "tool_failure", "error": str(exc)})
            last_error = exc
            continue

        last_result = result
        judgment = reflect_on_output(describe_output(result), original_input)
        trace.append(
            {
                "attempt": attempt_num,
                "outcome": "produced_output",
                "confidence": judgment.confidence,
                "reasoning": judgment.reasoning,
            }
        )
        if judgment.confidence >= CONFIDENCE_RETRY_THRESHOLD:
            return {"result": result, "trace": trace, "succeeded": True, "last_error": None}

    return {
        "result": last_result,
        "trace": trace,
        "succeeded": False,
        "last_error": str(last_error) if last_error else None,
    }
