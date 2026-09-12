"""Runs the Referral Recommendation Agent as a standalone A2A server —
its own local HTTP process, entirely separate from mcp_server/ (stdio) and
policy_mcp_server/ (stdio). Local-only (127.0.0.1), no Docker, no external
database service — consistent with docs/ref_doc.md's Open-Source &
No-Docker Rule.

Usage: python -m a2a_demo.server
"""

import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore

from a2a_demo.agent_card import AGENT_CARD, AGENT_HOST, AGENT_PORT
from a2a_demo.executor import ReferralRecommendationExecutor


def build_app():
    handler = DefaultRequestHandler(
        agent_executor=ReferralRecommendationExecutor(),
        task_store=InMemoryTaskStore(),
    )
    return A2AStarletteApplication(agent_card=AGENT_CARD, http_handler=handler).build()


app = build_app()

if __name__ == "__main__":
    uvicorn.run(app, host=AGENT_HOST, port=AGENT_PORT, log_level="warning")
