# Good-to-Have: A2A Demonstration (`docs/ref_doc.md` Section 8.2)

Optional, purely additive bonus work. The "second MCP server (filesystem /
database) **or** an A2A demonstration" bullet is an either/or, and is
already satisfied on its own by `policy_mcp_server/` (see
`evidence/gth_second_mcp_server.md`). This demonstrates the alternative
path too, isolated in `a2a_demo/` — no existing file, mandatory or
Good-to-Have, was modified to build this.

## What this is

`a2a_demo/` runs a standalone "Referral Recommendation Agent" as its own
local HTTP process, addressed over the real A2A protocol (agent-card
discovery at `/.well-known/agent-card.json`, JSON-RPC `message/send`) using
the official `a2a-sdk` (pinned `0.3.26` — the pydantic-based API line; the
newer `1.x` line moved its core types to protobuf, which was rejected as
needlessly complex for a demonstration this size). It is independent from
`src/graph/` entirely: a second, separately addressable agent, not a
Python function call or an MCP tool.

- `a2a_demo/agent_card.py` — the `AgentCard` + one `AgentSkill`
  ("referral_recommendation").
- `a2a_demo/executor.py` — the agent's actual logic: reads the incoming A2A
  message, makes one real Gemini call recommending whether a claim warrants
  escalation beyond a standard SIU referral, and publishes the response as
  an A2A text message.
- `a2a_demo/server.py` — builds and serves the A2A app
  (`A2AStarletteApplication` + `DefaultRequestHandler` + `InMemoryTaskStore`)
  on `127.0.0.1:9997`. Local-only, no Docker, no external database service.
- `a2a_demo/client.py` — a second, independent client role: resolves the
  agent card, then sends one real A2A task.
- `a2a_demo/run_demo.py` — starts the server, sends one claim's evidence
  through the client, prints the full transcript. `python -m a2a_demo.run_demo`.

## Protocol-level tests (`tests/test_a2a_demo.py`, 5 tests, all passing, zero cost)

Exercises the real A2A server app through Starlette's `TestClient` (a real
ASGI request/response cycle, not a hand-rolled fake) with only the Gemini
call mocked — same boundary-mocking pattern as
`tests/test_rag_tool_invocation.py` and `tests/test_single_agent.py`.
Covers: the agent card is served correctly at the well-known path, a
`message/send` request returns the executor's recommendation, the executor
receives the actual claim text (not something else), and — see the bug
below — a list-shaped LLM response is handled correctly.

## A real bug found during live verification (1 call spent on the failed attempt)

The first live run of `run_demo.py` made a real Gemini call that
*succeeded*, then crashed downstream: `response.content` came back as a
list of content blocks (`[{"type": "text", "text": "..."}]`) rather than a
plain string — a real shape `AIMessage.content` can take with
`langchain-google-genai`, not something the code accounted for.
`a2a.utils.new_agent_text_message()` requires a plain string, so the demo
failed with a pydantic validation error while trying to publish the
response, after the real call had already been spent.

Fixed by adding `_extract_text()` in `a2a_demo/executor.py`, which handles
both a plain string and a list of blocks (flattening any block with a
`"text"` key). Covered by
`test_sending_a_message_handles_list_shaped_llm_content`, which reproduces
the exact list shape from the failure, at zero cost. This fix is entirely
contained in this new file — no other module in the repo constructs
`AIMessage`s the same way `create_react_agent`'s internal ReAct loop does
(the only comparable structured-output path, `src/single_agent/`, calls
`.with_structured_output()` instead, which returns a parsed Pydantic object
rather than a raw `AIMessage`, so it never hits this shape).

## Live verification (re-run after the fix — 1 more real call, 2 total)

`python -m a2a_demo.run_demo` — real server, real client, real Gemini call,
using `claim_001`'s known evidence summary (see
`evidence/phase2_orchestration_transcript.md`):

```
[client] sending evidence:
risk_level=high; summary=Claim CLM-SYN-0001 involves a high-value auto
collision claim of $18,750.00. Claimant ENT-SYN-4471 appears on two prior
claims (CLM-SYN-0009, CLM-SYN-0014) in the last 9 months using the same
repair shop reference (SHOP-SYN-19), and the claim was already referred to
the SIU by the main investigation graph.

[agent response]
This claim warrants escalation to a specialized fraud unit beyond a
standard SIU referral due to the high-value $18,750.00 collision amount and
a suspicious pattern of repeat claims. Specifically, the claimant has
appeared on two prior claims within the last nine months while repeatedly
utilizing the exact same repair shop reference.
```

**Call budget: 2 real Gemini calls total** — 1 on the first attempt (which
failed downstream after the call itself succeeded, per the bug above), 1 on
the corrective re-run. Estimated as 1 call before starting; the actual bug
found mid-verification raised it to 2, reported here rather than silently
absorbed.

## What was not changed

Nothing outside `a2a_demo/`, `tests/test_a2a_demo.py`, this file, and one
new pinned line in `requirements.txt` (`a2a-sdk==0.3.26`). No file under
`src/graph/`, `mcp_server/`, `src/memory/`, `src/context/`, `src/rag/`,
`src/reflection/`, `policy_mcp_server/`, `src/single_agent/`,
`src/analysis/`, or any pre-existing test file was touched. The full test
suite (89 tests after this addition, up from 84) is unaffected by this
work — none of the 84 pre-existing tests changed behavior.
