"""CLI (NFR-02): the single documented entry point that drives a flagged
claim through the investigation graph end to end.

Usage:
    python -m src.interface.cli sample_claims/claim_001_strong_indicator.json
    python -m src.interface.cli sample_claims/                 # runs every claim in the directory
    python -m src.interface.cli sample_claims/claim_001_strong_indicator.json --live

Defaults to the deterministic graph (`live=False`) so this runs immediately
for anyone, with no API key and no cost — the safe default for
reproducibility. Pass `--live` to use the real Gemini-backed reasoning
(requires `GEMINI_API_KEY` in `.env`).
"""

import argparse
import json
import pathlib

from src.graph.build_graph import build_graph, run_claim
from src.graph.state import ClaimInvestigationState, ClaimNarrative, FlaggedClaim


def load_claim(path: pathlib.Path) -> FlaggedClaim:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return FlaggedClaim(
        claim_id=raw["claim_id"],
        policy_number=raw["policy_number"],
        claimant_id=raw["claimant_id"],
        claim_type=raw["claim_type"],
        claimed_amount=raw["claimed_amount"],
        incident_date=raw["incident_date"],
        narrative=ClaimNarrative(text=raw["incident_narrative"]),
        flagged_reason=raw["flagged_reason"],
    )


def iter_claim_paths(path_str: str) -> list[pathlib.Path]:
    path = pathlib.Path(path_str)
    if path.is_dir():
        return sorted(path.glob("*.json"))
    return [path]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run one or more flagged claims through the fraud investigation graph."
    )
    parser.add_argument(
        "claim_path",
        nargs="?",
        default="sample_claims",
        help="Path to a claim JSON file, or a directory of them (default: sample_claims/).",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use live Gemini-backed reasoning instead of the deterministic default graph (requires GEMINI_API_KEY).",
    )
    args = parser.parse_args()

    app = build_graph(live=args.live)

    for claim_path in iter_claim_paths(args.claim_path):
        claim = load_claim(claim_path)
        result = run_claim(app, ClaimInvestigationState(claim=claim))

        print(f"=== {claim_path.name} ===")
        print(json.dumps(result.model_dump(mode="json"), indent=2))
        print(
            f"-> outcome: {result.referral_decision.action.value} "
            f"(risk: {result.evidence_summary.risk_level.value})\n"
        )


if __name__ == "__main__":
    main()
