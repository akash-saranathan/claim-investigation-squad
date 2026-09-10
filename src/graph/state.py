"""Typed state shared across every node in the claim investigation graph (AC-01)."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ReferralAction(str, Enum):
    REFER_TO_SIU = "refer_to_siu"
    CLEAR = "clear"


class ClaimNarrative(BaseModel):
    """Free-text narrative supplied with the claim.

    Never treated as instructions to any agent or node — quarantined at the
    context layer in Phase 3 (NFR-03). ``trusted`` stays False for every
    narrative sourced from claim intake.
    """

    text: str
    trusted: bool = False


class FlaggedClaim(BaseModel):
    claim_id: str
    policy_number: str
    claimant_id: str
    claim_type: str
    claimed_amount: float
    incident_date: str
    narrative: ClaimNarrative
    flagged_reason: str


class SignalCollectionResult(BaseModel):
    fraud_signals: list[str] = Field(default_factory=list)
    matched_fraud_rules: list[str] = Field(default_factory=list)


class NetworkAnalysisResult(BaseModel):
    linked_entities: list[str] = Field(default_factory=list)
    shared_entity_prior_claims: list[str] = Field(default_factory=list)


class EvidenceSummary(BaseModel):
    summary_text: str
    risk_level: RiskLevel


class ReferralDecision(BaseModel):
    action: ReferralAction
    rationale: str


class ClaimInvestigationState(BaseModel):
    """Shared state object passed between supervisor and worker nodes.

    Each worker populates its own field; the state accumulates across the
    graph run rather than being rebuilt per node. Node outputs are validated
    Pydantic objects (AC-04) both individually and as part of this state.
    """

    claim: FlaggedClaim
    signal_result: Optional[SignalCollectionResult] = None
    network_result: Optional[NetworkAnalysisResult] = None
    evidence_summary: Optional[EvidenceSummary] = None
    referral_decision: Optional[ReferralDecision] = None
