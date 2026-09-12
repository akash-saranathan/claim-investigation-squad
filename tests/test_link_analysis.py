"""Good-to-Have (docs/ref_doc.md Section 8.2): cross-claim link-analysis.

Deterministic and local — no LLM call, no live MCP server needed, since it
reuses the same synthetic data `mcp_server/data.py` already serves.
"""

from src.analysis.link_analysis import build_entity_claim_index, find_shared_entities


def test_build_entity_claim_index_connects_a_claimant_to_their_sample_claim():
    index = build_entity_claim_index()
    assert "CLM-SYN-0002" in index["ENT-SYN-5502"]


def test_build_entity_claim_index_connects_an_entity_to_its_prior_claims():
    index = build_entity_claim_index()
    assert {"CLM-SYN-0009", "CLM-SYN-0014"}.issubset(index["ENT-SYN-4471"])
    assert {"CLM-SYN-0009", "CLM-SYN-0014"}.issubset(index["SHOP-SYN-19"])


def test_find_shared_entities_excludes_single_claim_entities():
    shared = find_shared_entities()
    # ENT-SYN-5502 and ENT-SYN-6688 each only ever appear on their own one
    # sample claim — not "shared" across anything.
    assert "ENT-SYN-5502" not in shared
    assert "ENT-SYN-6688" not in shared


def test_find_shared_entities_includes_the_repeat_claimant_and_shared_repair_shop():
    shared = find_shared_entities()
    assert shared["ENT-SYN-4471"] == ["CLM-SYN-0001", "CLM-SYN-0009", "CLM-SYN-0014"]
    assert shared["SHOP-SYN-19"] == ["CLM-SYN-0009", "CLM-SYN-0014"]
