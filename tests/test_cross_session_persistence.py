"""AC-07: memory persists across sessions.

Proven across two genuinely separate OS processes, not just two Python
objects in the same test process: one subprocess writes a fact and exits
completely; a second, independent subprocess then opens the same persisted
Chroma path and recalls it. Anything found here came from disk, not from
anything still resident in memory.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

WRITE_FACT_TEXT = "claimant ENT-SYN-4471 was linked to repair shop SHOP-SYN-19 on a prior claim"
RECALL_QUERY = "what shop was ENT-SYN-4471 connected to?"


def _write_script(tmp_path: Path, db_path: Path) -> Path:
    script = tmp_path / "write_session.py"
    script.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
        "from src.memory.long_term_store import open_store, write_fact\n"
        f"collection = open_store(db_path={str(db_path)!r})\n"
        "write_fact(collection, session_id='session-1', "
        f"fact_text={WRITE_FACT_TEXT!r}, importance=0.9)\n"
        "print('WRITE_OK')\n"
    )
    return script


def _read_script(tmp_path: Path, db_path: Path) -> Path:
    script = tmp_path / "read_session.py"
    script.write_text(
        "import sys, json\n"
        f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
        "from src.memory.long_term_store import open_store, recall\n"
        f"collection = open_store(db_path={str(db_path)!r})\n"
        f"results = recall(collection, {RECALL_QUERY!r})\n"
        "print('READ_RESULT_JSON:' + json.dumps(results))\n"
    )
    return script


def test_a_new_process_recalls_a_fact_written_by_a_prior_session(tmp_path):
    db_path = tmp_path / "chroma_cross_session_test"

    write_proc = subprocess.run(
        [sys.executable, str(_write_script(tmp_path, db_path))],
        capture_output=True,
        text=True,
    )
    print("--- session 1 (write) stdout ---")
    print(write_proc.stdout)
    assert write_proc.returncode == 0, write_proc.stderr
    assert "WRITE_OK" in write_proc.stdout

    read_proc = subprocess.run(
        [sys.executable, str(_read_script(tmp_path, db_path))],
        capture_output=True,
        text=True,
    )
    print("--- session 2 (read, new process) stdout ---")
    print(read_proc.stdout)
    assert read_proc.returncode == 0, read_proc.stderr

    result_line = next(
        line for line in read_proc.stdout.splitlines() if line.startswith("READ_RESULT_JSON:")
    )
    facts = json.loads(result_line[len("READ_RESULT_JSON:") :])

    assert facts, "expected the new-process session to recall the previously written fact"
    assert "SHOP-SYN-19" in facts[0]["text"]
    assert facts[0]["metadata"]["session_id"] == "session-1"
