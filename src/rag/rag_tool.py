"""Agentic-RAG tool (AC-11): fraud-typology lookup, plus the decision step.

`fraud_typology_lookup` is a plain LangChain tool over the local Chroma
index (no Gemini call to search). `decide_and_lookup_typology` is what
makes this "agentic": Gemini is given the tool definition and the claim's
evidence summary, and decides for itself whether the claim warrants a
lookup — "retrieval inside the loop, not a fixed step" (AC-11's own
wording). A Python `if` gating the call would not satisfy this; the
decision has to be the model's own tool-calling choice.
"""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from src.llm import get_llm
from src.rag.fraud_indicator_index import search


@tool
def fraud_typology_lookup(query: str) -> str:
    """Look up fraud-indicator typology reference material relevant to a
    query describing a claim's signals. Only useful for claims that show at
    least one genuine fraud signal worth researching further — calling it
    for a claim with no signals wastes a lookup on nothing to investigate."""
    results = search(query, top_k=2)
    return "\n\n".join(r["text"] for r in results)


_DECISION_SYSTEM_PROMPT = (
    "You are the typology-lookup decision step of a fraud investigation "
    "copilot. Given a claim's evidence summary, decide whether looking up "
    "fraud-typology reference material would help interpret the findings. "
    "Call fraud_typology_lookup only if the claim shows genuine fraud "
    "signals worth researching further. Do not call it for a claim with no "
    "signals and a low risk assessment — there is nothing to look up."
)


def decide_and_lookup_typology(evidence_summary_text: str) -> dict:
    """Gives Gemini the RAG tool and the evidence summary; returns whether
    it decided to call the tool and, if so, what it found."""
    llm = get_llm().bind_tools([fraud_typology_lookup])
    response = llm.invoke(
        [
            SystemMessage(content=_DECISION_SYSTEM_PROMPT),
            HumanMessage(content=f"evidence summary: {evidence_summary_text}"),
        ]
    )

    if not response.tool_calls:
        return {"called_tool": False, "lookup_result": None, "model_response": response.content}

    call = response.tool_calls[0]
    result_text = fraud_typology_lookup.invoke(call["args"])
    return {"called_tool": True, "lookup_result": result_text, "tool_call_args": call["args"]}
