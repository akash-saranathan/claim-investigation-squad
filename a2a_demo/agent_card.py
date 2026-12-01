"""Good-to-Have (docs/ref_doc.md Section 8.2): "second MCP server ... or an
A2A demonstration". The second MCP server (policy_mcp_server/) already
satisfies that bullet on its own — this is additional, optional bonus work
demonstrating the A2A path too.

The agent card below describes a standalone "Referral Recommendation Agent"
that is independent from src/graph/ entirely: a separate process, addressed
over HTTP via the A2A protocol (agent-card discovery + JSON-RPC message
send), not a Python function call or an MCP tool.
"""

from a2a.types import AgentCapabilities, AgentCard, AgentSkill

AGENT_HOST = "127.0.0.1"
AGENT_PORT = 9997
AGENT_URL = f"http://{AGENT_HOST}:{AGENT_PORT}/"

REFERRAL_SKILL = AgentSkill(
    id="referral_recommendation",
    name="Referral Recommendation",
    description=(
        "Given a claim's evidence summary and risk level, recommends "
        "whether the claim warrants escalation to a specialized fraud unit "
        "beyond a standard SIU referral, and why."
    ),
    tags=["fraud", "insurance", "referral"],
    examples=[
        "risk_level=high; summary=claimant reused the same repair shop "
        "across three claims in the last 9 months"
    ],
)

AGENT_CARD = AgentCard(
    name="Referral Recommendation Agent",
    description=(
        "A standalone agent, independent from the main fraud-investigation "
        "graph, that recommends whether a claim's evidence warrants "
        "escalation beyond a standard SIU referral. Exists to demonstrate "
        "the A2A protocol as the alternative path in docs/ref_doc.md "
        "Section 8.2's 'second MCP server or A2A' Good-to-Have."
    ),
    url=AGENT_URL,
    version="1.0.0",
    default_input_modes=["text"],
    default_output_modes=["text"],
    capabilities=AgentCapabilities(streaming=False),
    skills=[REFERRAL_SKILL],
)
