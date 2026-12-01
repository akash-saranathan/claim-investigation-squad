"""A small, independent client role — demonstrates a second agent
discovering the Referral Recommendation Agent's card and sending it a real
A2A task over HTTP. Not part of src/graph/; a standalone integration point.
"""

import uuid

import httpx
from a2a.client import A2ACardResolver, A2AClient, create_text_message_object
from a2a.types import MessageSendParams, SendMessageRequest
from a2a.utils import get_message_text

from a2a_demo.agent_card import AGENT_URL


async def get_referral_recommendation(evidence_text: str, base_url: str = AGENT_URL) -> str:
    """Resolves the agent card, then sends `evidence_text` as one A2A
    message and returns the agent's text response."""
    async with httpx.AsyncClient(timeout=60.0) as httpx_client:
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=base_url)
        agent_card = await resolver.get_agent_card()

        client = A2AClient(httpx_client=httpx_client, agent_card=agent_card)
        message = create_text_message_object(content=evidence_text)
        request = SendMessageRequest(id=str(uuid.uuid4()), params=MessageSendParams(message=message))
        response = await client.send_message(request)

        result = response.root.result
        if hasattr(result, "parts"):
            return get_message_text(result)
        raise RuntimeError(f"unexpected A2A response shape: {result!r}")
