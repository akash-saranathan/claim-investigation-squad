"""Assembles the claim investigation graph: supervisor hub + five workers.

`live=False` (default) wires the Phase 2 deterministic worker functions —
fast, free, no API key needed, what every existing test uses.
`live=True` wires the Phase 3 Gemini-backed variants (docs/plan.md Section
1a) — real MCP tool calls and real Gemini reasoning, used only by the
one-off live-verification run, never by the regular pytest suite.
"""

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.graph.state import ClaimInvestigationState
from src.graph.supervisor import (
    WORKER_CLEARANCE,
    WORKER_EVIDENCE_SUMMARY,
    WORKER_NETWORK_ANALYSIS,
    WORKER_REFERRAL,
    WORKER_SIGNAL_COLLECTION,
    route_from_supervisor,
    supervisor_node,
)
from src.graph.workers.evidence_summary import evidence_summary_node, evidence_summary_node_live
from src.graph.workers.network_analysis import network_analysis_node, network_analysis_node_live
from src.graph.workers.referral import (
    clearance_node,
    clearance_node_live,
    referral_node,
    referral_node_live,
)
from src.graph.workers.signal_collection import signal_collection_node, signal_collection_node_live

SUPERVISOR = "supervisor"


def build_graph(
    checkpointer=None, interrupt_before: list[str] | None = None, live: bool = False
) -> CompiledStateGraph:
    graph = StateGraph(ClaimInvestigationState)

    if live:
        signal_collection, network_analysis, evidence_summary, referral, clearance = (
            signal_collection_node_live,
            network_analysis_node_live,
            evidence_summary_node_live,
            referral_node_live,
            clearance_node_live,
        )
    else:
        signal_collection, network_analysis, evidence_summary, referral, clearance = (
            signal_collection_node,
            network_analysis_node,
            evidence_summary_node,
            referral_node,
            clearance_node,
        )

    graph.add_node(SUPERVISOR, supervisor_node)
    graph.add_node(WORKER_SIGNAL_COLLECTION, signal_collection)
    graph.add_node(WORKER_NETWORK_ANALYSIS, network_analysis)
    graph.add_node(WORKER_EVIDENCE_SUMMARY, evidence_summary)
    graph.add_node(WORKER_REFERRAL, referral)
    graph.add_node(WORKER_CLEARANCE, clearance)

    graph.add_edge(START, SUPERVISOR)
    graph.add_conditional_edges(
        SUPERVISOR,
        route_from_supervisor,
        {
            WORKER_SIGNAL_COLLECTION: WORKER_SIGNAL_COLLECTION,
            WORKER_NETWORK_ANALYSIS: WORKER_NETWORK_ANALYSIS,
            WORKER_EVIDENCE_SUMMARY: WORKER_EVIDENCE_SUMMARY,
            WORKER_REFERRAL: WORKER_REFERRAL,
            WORKER_CLEARANCE: WORKER_CLEARANCE,
            END: END,
        },
    )
    graph.add_edge(WORKER_SIGNAL_COLLECTION, SUPERVISOR)
    graph.add_edge(WORKER_NETWORK_ANALYSIS, SUPERVISOR)
    graph.add_edge(WORKER_EVIDENCE_SUMMARY, SUPERVISOR)
    graph.add_edge(WORKER_REFERRAL, SUPERVISOR)
    graph.add_edge(WORKER_CLEARANCE, SUPERVISOR)

    return graph.compile(checkpointer=checkpointer, interrupt_before=interrupt_before)


def run_claim(app: CompiledStateGraph, state: ClaimInvestigationState, config: dict | None = None) -> ClaimInvestigationState:
    result = app.invoke(state, config=config)
    return ClaimInvestigationState.model_validate(result)
