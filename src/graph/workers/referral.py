"""Referral worker.

Two node functions, reached via a genuine conditional edge on risk_level
(`src/graph/supervisor.py`): `referral_node` always drafts an SIU referral
and is only ever reached for high-risk claims; `clearance_node` always
drafts a clearance note and is only ever reached for low/medium-risk claims.
This is the graph-level realization of AC-03's own example ("refer
strong-indicator claims to the SIU; clear low-risk claims with a note") —
distinct from, and in addition to, the earlier network-analysis skip edge.

`referral_node_live`/`clearance_node_live` are the Phase 3 Gemini upgrade
(docs/plan.md Section 1a). The `action` field is deliberately NOT left to
the model — it is already determined by which node the graph routed to, so
letting Gemini choose it freely could contradict that routing decision
(e.g. output "clear" from the referral node). Only `rationale` is genuinely
Gemini-generated; `action` stays a fixed Python value. Used only by
`build_graph(live=True)`.
"""

from pydantic import BaseModel

from src.graph.state import (
    ClaimInvestigationState,
    EvidenceSummary,
    ReferralAction,
    ReferralDecision,
)
from src.llm import get_llm


def _decision(evidence_summary: EvidenceSummary, action: ReferralAction) -> ReferralDecision:
    return ReferralDecision(
        action=action,
        rationale=f"{evidence_summary.risk_level.value} risk: {evidence_summary.summary_text}",
    )


def referral_node(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before referral runs"
    return {"referral_decision": _decision(state.evidence_summary, ReferralAction.REFER_TO_SIU)}


def clearance_node(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before clearance runs"
    return {"referral_decision": _decision(state.evidence_summary, ReferralAction.CLEAR)}


class _Rationale(BaseModel):
    rationale: str


_REFERRAL_LIVE_SYSTEM_PROMPT = (
    "You are the referral step of a fraud investigation copilot. This claim "
    "has been assessed as high risk and is being referred to the Special "
    "Investigation Unit (SIU). Write a concise, professional rationale for "
    "the referral, grounded only in the evidence summary provided — do not "
    "invent facts."
)

_CLEARANCE_LIVE_SYSTEM_PROMPT = (
    "You are the clearance step of a fraud investigation copilot. This "
    "claim has been assessed as low or medium risk and is being cleared "
    "without SIU referral. Write a concise, professional rationale for the "
    "clearance, grounded only in the evidence summary provided — do not "
    "invent facts."
)


def referral_node_live(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before referral runs"
    llm = get_llm().with_structured_output(_Rationale)
    result = llm.invoke(
        [
            {"role": "system", "content": _REFERRAL_LIVE_SYSTEM_PROMPT},
            {"role": "user", "content": f"evidence summary: {state.evidence_summary.model_dump_json()}"},
        ]
    )
    decision = ReferralDecision(action=ReferralAction.REFER_TO_SIU, rationale=result.rationale)
    return {"referral_decision": decision}


def clearance_node_live(state: ClaimInvestigationState) -> dict:
    assert state.evidence_summary is not None, "evidence_summary must be set before clearance runs"
    llm = get_llm().with_structured_output(_Rationale)
    result = llm.invoke(
        [
            {"role": "system", "content": _CLEARANCE_LIVE_SYSTEM_PROMPT},
            {"role": "user", "content": f"evidence summary: {state.evidence_summary.model_dump_json()}"},
        ]
    )
    decision = ReferralDecision(action=ReferralAction.CLEAR, rationale=result.rationale)
    return {"referral_decision": decision}
