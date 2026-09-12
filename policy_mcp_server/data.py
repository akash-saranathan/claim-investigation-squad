"""Synthetic policy data, backed by a local SQLite file (Good-to-Have: a
second MCP server, database-backed — `docs/ref_doc.md` Section 8.2).

This is a genuinely new capability, not a decorative duplicate of the first
MCP server (`mcp_server/`): none of the existing tools know a policy's start
date, so nothing could previously detect the "Rapid Policy-to-Claim
Interval" typology already present in `data/fraud_typology_corpus/` but
never actually checked for. `claim_003`'s policy is deliberately seeded to
trigger it (started 12 days before the incident).
"""

import sqlite3
from pathlib import Path

DB_PATH = Path("policy_mcp_server_data.sqlite")

_SYNTHETIC_POLICIES = [
    # policy_number, claimant_id, coverage_limit, policy_start_date
    ("POL-SYN-88213", "ENT-SYN-4471", 25000.0, "2024-01-15"),  # long-standing policy
    ("POL-SYN-40125", "ENT-SYN-5502", 50000.0, "2023-05-01"),  # long-standing policy
    ("POL-SYN-77890", "ENT-SYN-6688", 35000.0, "2026-07-20"),  # started 12 days before claim_003's incident
]


def _init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS policies (
            policy_number TEXT PRIMARY KEY,
            claimant_id TEXT NOT NULL,
            coverage_limit REAL NOT NULL,
            policy_start_date TEXT NOT NULL
        )
        """
    )
    conn.executemany(
        "INSERT OR IGNORE INTO policies VALUES (?, ?, ?, ?)", _SYNTHETIC_POLICIES
    )
    conn.commit()


def get_policy_details(policy_number: str, db_path: Path = DB_PATH) -> dict | None:
    conn = sqlite3.connect(db_path)
    try:
        _init_db(conn)
        row = conn.execute(
            "SELECT policy_number, claimant_id, coverage_limit, policy_start_date "
            "FROM policies WHERE policy_number = ?",
            (policy_number,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None
    return {
        "policy_number": row[0],
        "claimant_id": row[1],
        "coverage_limit": row[2],
        "policy_start_date": row[3],
    }
