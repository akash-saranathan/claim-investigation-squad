"""Good-to-Have (docs/ref_doc.md Section 8.2): A2A demonstration.

Purely additive bonus work — the "second MCP server or A2A" bullet is
already satisfied by policy_mcp_server/ (see evidence/gth_second_mcp_server.md).
This file only tests a2a_demo/, which nothing else in the repo imports.

All tests here are protocol-level but zero-cost: the real A2A server app is
exercised through Starlette's TestClient (a real ASGI request/response
cycle, not a hand-rolled fake), with only the Gemini call inside the
executor mocked out — the same boundary-mocking approach used in
tests/test_rag_tool_invocation.py and tests/test_single_agent.py. The real
live round trip (one genuine Gemini call) is proven separately in
evidence/gth_a2a_demonstration.md via a2a_demo/run_demo.py.
"""

import uuid

from starlette.testclient import TestClient

import a2a_demo.executor as executor_mod
from a2a_demo.agent_card import AGENT_CARD, AGENT_URL
from a2a_demo.server import build_app


class _FakeResponse:
    def __init__(self, content):
        self.content = content


class _FakeLLM:
    def __init__(self, content):
        self._content = content

    def invoke(self, messages):
        return _FakeResponse(self._content)


def _send_message_request(text: str) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "parts": [{"kind": "text", "text": text}],
                "messageId": str(uuid.uuid4()),
                "kind": "message",
            }
        },
    }


def test_agent_card_describes_a_standalone_referral_recommendation_agent():
    assert AGENT_CARD.name == "Referral Recommendation Agent"
    assert AGENT_CARD.url == AGENT_URL
    assert len(AGENT_CARD.skills) == 1
    assert AGENT_CARD.skills[0].id == "referral_recommendation"


def test_agent_card_is_served_at_the_well_known_path(monkeypatch):
    monkeypatch.setattr(executor_mod, "get_llm", lambda: _FakeLLM("unused"))
    client = TestClient(build_app())

    response = client.get("/.well-known/agent-card.json")

    assert response.status_code == 200
    assert response.json()["name"] == "Referral Recommendation Agent"


def test_sending_a_message_returns_the_executors_recommendation(monkeypatch):
    canned = "Escalate: the repeated repair shop across claims warrants specialized review."
    monkeypatch.setattr(executor_mod, "get_llm", lambda: _FakeLLM(canned))
    client = TestClient(build_app())

    response = client.post("/", json=_send_message_request("risk_level=high; summary=test claim"))

    assert response.status_code == 200
    body = response.json()
    returned_text = body["result"]["parts"][0]["text"]
    assert returned_text == canned


def test_sending_a_message_handles_list_shaped_llm_content(monkeypatch):
    # Real bug found during live verification: langchain-google-genai's
    # AIMessage.content is sometimes a list of content blocks rather than a
    # plain string. new_agent_text_message() requires a plain string, so
    # this shape must be flattened, not passed through as-is.
    monkeypatch.setattr(
        executor_mod,
        "get_llm",
        lambda: _FakeLLM([{"type": "text", "text": "Escalate: "}, {"type": "text", "text": "warranted."}]),
    )
    client = TestClient(build_app())

    response = client.post("/", json=_send_message_request("risk_level=high; summary=test claim"))

    assert response.status_code == 200
    assert response.json()["result"]["parts"][0]["text"] == "Escalate: warranted."


def test_executor_passes_the_actual_user_input_to_the_llm(monkeypatch):
    captured_messages = []

    class _CapturingLLM:
        def invoke(self, messages):
            captured_messages.append(messages)
            return _FakeResponse("recommendation text")

    monkeypatch.setattr(executor_mod, "get_llm", lambda: _CapturingLLM())
    client = TestClient(build_app())

    client.post("/", json=_send_message_request("risk_level=high; summary=distinctive marker xyz"))

    assert len(captured_messages) == 1
    human_message = captured_messages[0][-1]
    assert "distinctive marker xyz" in human_message.content
