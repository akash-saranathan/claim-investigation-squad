"""Cross-claim link-analysis (Good-to-Have, docs/ref_doc.md Section 8.2).

Deliberately distinct from `network_analysis_node`'s `entity_lookup` call:
that answers "what is *this one* claimant linked to?" during a single
investigation. This module answers a different question — "which entities,
across *every* claim we know about (the sample claims plus the synthetic
claim-history/entity-link records the MCP tools already serve), appear on
more than one claim?" — a genuine cross-claim network view, not a per-claim
lookup.

Local, deterministic, no LLM call and no live server process needed (reuses
the same synthetic data `mcp_server/data.py` already serves over MCP).
"""

import json
import pathlib
from collections import defaultdict

from mcp_server.data import CLAIM_HISTORY, ENTITY_LINKS

SAMPLE_CLAIMS_DIR = pathlib.Path("sample_claims")


def _load_sample_claims(sample_claims_dir: pathlib.Path = SAMPLE_CLAIMS_DIR) -> list[dict]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(sample_claims_dir.glob("*.json"))
    ]


def build_entity_claim_index(sample_claims_dir: pathlib.Path = SAMPLE_CLAIMS_DIR) -> dict[str, set[str]]:
    """Maps every known entity id to the full set of claim ids it's
    connected to, combining three sources: the investigated sample claims,
    the entity-link records (which also capture third parties like a
    repair shop, not just the claimant), and the claim-history records."""
    index: dict[str, set[str]] = defaultdict(set)

    for claim in _load_sample_claims(sample_claims_dir):
        index[claim["claimant_id"]].add(claim["claim_id"])

    for _claimant_id, links in ENTITY_LINKS.items():
        related_claims = set(links["shared_entity_prior_claims"])
        for entity in links["linked_entities"]:
            index[entity] |= related_claims

    for claimant_id, history in CLAIM_HISTORY.items():
        for record in history:
            index[claimant_id].add(record["claim_id"])

    return dict(index)


def find_shared_entities(sample_claims_dir: pathlib.Path = SAMPLE_CLAIMS_DIR) -> dict[str, list[str]]:
    """Returns only entities connected to 2+ claims — the genuinely
    'shared' ones a link-analysis path exists to surface, sorted for
    deterministic output."""
    index = build_entity_claim_index(sample_claims_dir)
    return {
        entity: sorted(claim_ids)
        for entity, claim_ids in sorted(index.items())
        if len(claim_ids) >= 2
    }
