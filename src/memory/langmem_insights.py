"""LangMem memory-insights panel — read-only, additive, illustrative.

Uses `langmem.create_memory_manager()`, a standalone extraction pipeline
with no `BaseStore` dependency (confirmed by inspecting the installed
package: its signature takes no `store` argument at all), to show what an
LLM would consider worth remembering from a completed claim investigation —
distinct from our own hand-written, fixed-template `_record_outcome()` fact.

This is entirely separate from `src/memory/long_term_store.py`'s
`write_fact()` path: nothing here is written to the real memory store, and
nothing in AC-06/07/08's tested write/persistence/eviction path is touched.
Purely a read-only display capability, wired into a new Streamlit section.
"""

from langchain_core.messages import AIMessage, HumanMessage
from langmem import create_memory_manager

from src.graph.state import ClaimInvestigationState
from src.llm import get_llm


def _build_conversation(state: ClaimInvestigationState) -> list:
    claim = state.claim
    messages: list = [
        HumanMessage(
            content=(
                f"Investigate claim {claim.claim_id} (entity {claim.claimant_id}, "
                f"type {claim.claim_type}, amount {claim.claimed_amount}). "
                f"Flagged reason: {claim.flagged_reason}"
            )
        )
    ]
    if state.signal_result:
        messages.append(
            AIMessage(content=f"Signal collection found: {state.signal_result.model_dump_json()}")
        )
    if state.network_result:
        messages.append(
            AIMessage(content=f"Network analysis found: {state.network_result.model_dump_json()}")
        )
    if state.evidence_summary:
        messages.append(
            AIMessage(
                content=(
                    f"Evidence summary: {state.evidence_summary.summary_text} "
                    f"(risk={state.evidence_summary.risk_level.value})"
                )
            )
        )
    if state.referral_decision:
        messages.append(
            AIMessage(
                content=(
                    f"Final decision: {state.referral_decision.action.value}. "
                    f"Rationale: {state.referral_decision.rationale}"
                )
            )
        )
    return messages


def extract_insights(state: ClaimInvestigationState) -> list[dict]:
    """Runs the completed investigation through LangMem's memory manager and
    returns what it extracted as worth remembering. Read-only / illustrative
    — does not write to any store."""
    manager = create_memory_manager(get_llm())
    messages = _build_conversation(state)
    extracted = manager.invoke({"messages": messages})
    return [{"id": item.id, "content": item.content.content} for item in extracted]
