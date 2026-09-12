"""End-to-end A2A demonstration: starts the Referral Recommendation Agent
as a real local server, has a second, independent client role discover its
agent card and send it one real claim, and prints the full transcript.

This is the script behind evidence/gth_a2a_demonstration.md's live-verified
transcript. Makes exactly one real Gemini call.

Usage: python -m a2a_demo.run_demo
"""

import asyncio
import threading
import time

import uvicorn

from a2a_demo.agent_card import AGENT_HOST, AGENT_PORT
from a2a_demo.client import get_referral_recommendation
from a2a_demo.server import build_app

# claim_001_strong_indicator.json's known evidence-summary content (see
# evidence/phase2_orchestration_transcript.md) — reused as plain text here,
# not read from src/graph/ state, since this demo is deliberately isolated
# from the main pipeline.
_SAMPLE_EVIDENCE = (
    "risk_level=high; summary=Claim CLM-SYN-0001 involves a high-value auto "
    "collision claim of $18,750.00. Claimant ENT-SYN-4471 appears on two "
    "prior claims (CLM-SYN-0009, CLM-SYN-0014) in the last 9 months using "
    "the same repair shop reference (SHOP-SYN-19), and the claim was "
    "already referred to the SIU by the main investigation graph."
)


def main() -> None:
    app = build_app()
    config = uvicorn.Config(app, host=AGENT_HOST, port=AGENT_PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    time.sleep(2)  # let the server bind before the client connects

    print(f"[server] Referral Recommendation Agent listening on {AGENT_HOST}:{AGENT_PORT}")
    print(f"[client] sending evidence:\n{_SAMPLE_EVIDENCE}\n")

    try:
        recommendation = asyncio.run(get_referral_recommendation(_SAMPLE_EVIDENCE))
        print(f"[agent response]\n{recommendation}")
    finally:
        server.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    main()
