"""Environment configuration.

Deferred from Phase 2 to Phase 3 (docs/plan.md D-5) — nothing needed it
until now. `GEMINI_API_KEY` is read from the environment; NFR-01 forbids
committing it, so it must come from a local, untracked `.env` (`.env.example`
documents the required variables — added in Phase 5).
"""

import os

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
