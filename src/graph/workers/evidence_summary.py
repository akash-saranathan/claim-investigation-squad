"""Evidence-summary worker.

Combines the signal-collection and network-analysis results into a single
risk assessment and narrative summary. Runs after both prior workers have
populated their fields on the state (enforced by supervisor dispatch order).
"""

from src.graph.state import (
    ClaimInvestigationState,
    EvidenceSummary,
    NetworkAnalysisResult,
    RiskLevel,
    SignalCollectionResult,
)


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
