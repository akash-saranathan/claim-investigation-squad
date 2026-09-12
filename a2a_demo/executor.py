"""The Referral Recommendation Agent's actual logic.

Deliberately isolated from src/graph/ and src/reflection/ — this is a
separate agent with its own single Gemini call, not a reuse of any existing
worker or the reflection loop. Only `src/llm.get_llm` (the shared model
factory) is imported, read-only, the same way every other module in this
project shares it.
"""

from langchain_core.messages import HumanMessage, SystemMessage

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.utils import new_agent_text_message
from a2a.utils.errors import ServerError, UnsupportedOperationError

from src.llm import get_llm

_SYSTEM_PROMPT = (
    "You are a referral-recommendation agent for an insurance fraud "
    "investigation team, contacted by another agent over the A2A protocol. "
    "Given a claim's risk level and evidence summary, respond in 2-3 "
    "sentences: state whether the claim warrants escalation to a "
    "specialized fraud unit beyond a standard SIU referral, and why. Base "
    "your answer only on what's actually stated in the input."
)


def _extract_text(content) -> str:
    """`AIMessage.content` is typed as `str | list[str | dict]` — Gemini via
    langchain-google-genai sometimes returns a list of content blocks
    (e.g. `[{"type": "text", "text": "..."}]`) instead of a plain string.
    Found live: the first real run of this demo crashed downstream in
    `new_agent_text_message`, which requires a plain string, because this
    wasn't handled."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "".join(parts)
    return str(content)


def _get_recommendation(user_input: str) -> str:
    llm = get_llm()
    response = llm.invoke([SystemMessage(content=_SYSTEM_PROMPT), HumanMessage(content=user_input)])
    return _extract_text(response.content)


class ReferralRecommendationExecutor(AgentExecutor):
    """Handles incoming A2A messages: reads the claim text out of the
    request, gets a real recommendation from Gemini, and publishes it back
    as a plain text message — the simplest valid A2A response shape,
    matching the protocol's own "helloworld" reference pattern rather than
    building out full multi-turn task-state tracking this demo doesn't need.
    """

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        user_input = context.get_user_input()
        recommendation = _get_recommendation(user_input)
        await event_queue.enqueue_event(new_agent_text_message(recommendation))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise ServerError(error=UnsupportedOperationError())
