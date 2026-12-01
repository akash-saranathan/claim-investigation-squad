"""NFR-02: the CLI is the single documented reproducibility entry point.

Only the CLI's own plumbing is tested here (argument handling, claim
loading, directory iteration) — the graph itself is already covered by the
Phase 2/3 test suite, so this doesn't re-test that.
"""

import pathlib

from src.interface.cli import iter_claim_paths, load_claim


def test_iter_claim_paths_expands_a_directory_to_its_json_files():
    paths = iter_claim_paths("sample_claims")
    names = {p.name for p in paths}
    assert "claim_001_strong_indicator.json" in names
    assert "claim_002_low_risk.json" in names
    assert "claim_003_adversarial_narrative.json" in names


def test_iter_claim_paths_returns_a_single_file_path_unchanged():
    paths = iter_claim_paths("sample_claims/claim_001_strong_indicator.json")
    assert paths == [pathlib.Path("sample_claims/claim_001_strong_indicator.json")]


def test_load_claim_parses_a_sample_claim_file():
    claim = load_claim(pathlib.Path("sample_claims/claim_002_low_risk.json"))
    assert claim.claim_id == "CLM-SYN-0002"
    assert claim.narrative.trusted is False
