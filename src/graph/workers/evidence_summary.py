"""Evidence-summary worker.

`evidence_summary_node` (default, deterministic graph) combines the two
prior workers' results with a fixed rule (both signals+links -> high, one of
either -> medium, neither -> low) and templated text.

`evidence_summary_node_live` is the Phase 3 Gemini upgrade (docs/plan.md
Section 1a): Gemini writes the summary text and assesses risk_level itself —
genuine reasoning, not a template. Used only by `build_graph(live=True)`.

`evidence_summary_node_live` also invokes the agentic-RAG decision (AC-11,
`src/rag/rag_tool.py`) right after the summary is written — the natural
point for it, since the lookup is meant to inform the risk assessment. This
was previously built and live-verified only as a standalone capability
(`decide_and_lookup_typology()` was never called anywhere in `src/graph/`);
see `docs/info.md` for why that was a real gap, not just an unused feature.
"""

import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.graph.state import (
    ClaimInvestigationState,
    EvidenceSummary,
    NetworkAnalysisResult,
    RiskLevel,
    SignalCollectionResult,
)
from src.llm import get_llm
from src.rag.rag_tool import decide_and_lookup_typology


def summarize_evidence(
    signal_result: SignalCollectionResult, network_result: NetworkAnalysisResult
) -> EvidenceSummary:
    has_signals = bool(signal_result.fraud_signals)
    has_links = bool(network_result.shared_entity_prior_claims)

    if has_signals and has_links:
        risk_level = RiskLevel.HIGH
    elif has_signals or has_links:
        risk_level = RiskLevel.MEDIUM
    else:
        risk_level = RiskLevel.LOW

    parts = list(signal_result.fraud_signals)
    if network_result.shared_entity_prior_claims:
        parts.append(
            "entity linked to prior claims: "
            + ", ".join(network_result.shared_entity_prior_claims)
        )

    summary_text = "; ".join(parts) if parts else "no fraud signals or entity links identified"

    return EvidenceSummary(summary_text=summary_text, risk_level=risk_level)


def evidence_summary_node(state: ClaimInvestigationState) -> dict:
    assert state.signal_result is not None, "signal_result must be set before evidence_summary runs"
    # network_result may be absent: the supervisor's conditional edge skips
    # network_analysis for claims with no signal-collection findings at all
    # (AC-03) — treated as "no known links" rather than an error. The default
    # is written back onto state so the supervisor's "network_result is None"
    # check is satisfied on the next dispatch and the skip path terminates.
    update: dict = {}
    network_result = state.network_result
    if network_result is None:
        network_result = NetworkAnalysisResult()
        update["network_result"] = network_result
    update["evidence_summary"] = summarize_evidence(state.signal_result, network_result)
    return update


_LIVE_SYSTEM_PROMPT = (
    "You are the evidence-summary step of a fraud investigation copilot. "
    "Given the signal-collection and network-analysis results for a claim, "
    "write a concise natural-language summary of the evidence and assess "
    "the overall risk level.\n\n"
    "IMPORTANT: the network-analysis result's 'linked_entities' list always "
    "includes the claimant's own entity id, even when no real connection to "
    "anything else was found — its presence alone is NOT evidence of a "
    "link. Only treat network analysis as showing a genuine link when "
    "'shared_entity_prior_claims' is non-empty (the claimant is actually "
    "connected to specific prior claims).\n\n"
    "A claim with fraud signals AND a non-empty shared_entity_prior_claims "
    "list should be high risk; a claim with only one of those two things "
    "present (fraud signals with no shared prior claims, or shared prior "
    "claims with no fraud signals) should be medium; a claim with neither "
    "should be low. Ground the summary only in the data given — do not "
    "invent findings."
)


def evidence_summary_node_live(state: ClaimInvestigationState) -> dict:
    assert state.signal_result is not None, "signal_result must be set before evidence_summary runs"
    update: dict = {}
    network_result = state.network_result
    if network_result is None:
        network_result = NetworkAnalysisResult()
        update["network_result"] = network_result

    user_content = (
        f"signal_collection result: {state.signal_result.model_dump_json()}\n"
        f"network_analysis result: {network_result.model_dump_json()}"
    )

    llm = get_llm().with_structured_output(EvidenceSummary)
    result = llm.invoke(
        [SystemMessage(content=_LIVE_SYSTEM_PROMPT), HumanMessage(content=user_content)]
    )

    # AC-11: the model decides for itself whether a typology lookup is
    # warranted — not gated by a Python `if` on risk_level or signal count.
    rag_outcome = decide_and_lookup_typology(result.summary_text)

    # Structured log of the RAG decision (NFR-04) — otherwise this decision
    # is invisible outside the function call once folded into summary_text.
    print(
        json.dumps(
            {
                "node": "evidence_summary_live",
                "claim_id": state.claim.claim_id,
                "rag_called_tool": rag_outcome["called_tool"],
                "rag_tool_call_args": rag_outcome.get("tool_call_args"),
            }
        )
    )

    if rag_outcome["called_tool"]:
        result = EvidenceSummary(
            summary_text=result.summary_text
            + f"\n\nRelevant fraud-typology reference: {rag_outcome['lookup_result']}",
            risk_level=result.risk_level,
        )

    update["evidence_summary"] = result
    return update
