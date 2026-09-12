"""Streamlit secondary UI (Section 8.2 Good-to-Have): shows the graph's
routing decisions and memory state. The CLI (`src/interface/cli.py`)
remains the primary, mandatory reproducibility path (NFR-02) — this is a
secondary, optional interface over the same graph, not a replacement.

Run with: streamlit run src/interface/streamlit_app.py
"""

import json
import pathlib
import sys

# `streamlit run` executes this file directly rather than via `python -m`,
# so the repo root is not automatically on sys.path the way it is for the
# CLI (`python -m src.interface.cli`). Add it explicitly so `from src...`
# imports work regardless of the working directory streamlit was launched
# from.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from src.analysis.link_analysis import find_shared_entities
from src.graph.build_graph import build_graph
from src.graph.state import ClaimInvestigationState, ClaimNarrative, FlaggedClaim
from src.memory.langmem_insights import extract_insights
from src.memory.long_term_store import open_store, recall

st.set_page_config(page_title="Fraud Investigation Copilot", layout="wide")
st.title("Fraud Investigation Copilot")
st.caption("Secondary UI over the same graph the CLI drives — routing decisions and memory state.")

sample_dir = pathlib.Path("sample_claims")
claim_files = sorted(sample_dir.glob("*.json"))
selected = st.sidebar.selectbox("Sample claim", claim_files, format_func=lambda p: p.name)
live = st.sidebar.checkbox("Use live Gemini reasoning (requires GEMINI_API_KEY)", value=False)

if st.sidebar.button("Run investigation"):
    raw = json.loads(selected.read_text(encoding="utf-8"))
    claim = FlaggedClaim(
        claim_id=raw["claim_id"],
        policy_number=raw["policy_number"],
        claimant_id=raw["claimant_id"],
        claim_type=raw["claim_type"],
        claimed_amount=raw["claimed_amount"],
        incident_date=raw["incident_date"],
        narrative=ClaimNarrative(text=raw["incident_narrative"]),
        flagged_reason=raw["flagged_reason"],
    )

    app = build_graph(live=live)

    # Single graph run via stream(): the routing path AND the final state
    # are both derived from this one pass, so `--live` never runs the graph
    # (and spends Gemini calls) twice.
    nodes_visited: list[str] = []
    accumulated: dict = {"claim": claim.model_dump(mode="json")}
    for update in app.stream(ClaimInvestigationState(claim=claim), stream_mode="updates"):
        node_name, payload = next(iter(update.items()))
        nodes_visited.append(node_name)
        if payload:
            for key, value in payload.items():
                accumulated[key] = value.model_dump(mode="json") if hasattr(value, "model_dump") else value

    result = ClaimInvestigationState.model_validate(accumulated)
    st.session_state["last_result"] = result
    st.session_state["last_nodes_visited"] = nodes_visited
    # A new investigation invalidates any insights/recommendation computed
    # for the previous claim — drop them so they don't linger on screen.
    for key in ("last_insights", "last_insights_error", "last_a2a_recommendation", "last_a2a_error"):
        st.session_state.pop(key, None)

if "last_result" in st.session_state:
    result = st.session_state["last_result"]
    nodes_visited = st.session_state["last_nodes_visited"]

    st.subheader("Routing path")
    st.write(" -> ".join(nodes_visited))

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Signal collection")
        st.json(result.signal_result.model_dump() if result.signal_result else {})
        st.subheader("Network analysis")
        st.json(result.network_result.model_dump() if result.network_result else {})
    with col2:
        st.subheader("Evidence summary")
        # Rendered as text/markdown, not st.json(): summary_text can contain
        # real newlines (e.g. multi-paragraph RAG typology references), and
        # st.json() shows those as literal "\n" escape characters rather
        # than rendering line breaks.
        if result.evidence_summary:
            st.markdown(f"**Risk level:** {result.evidence_summary.risk_level.value}")
            st.markdown(result.evidence_summary.summary_text)
        else:
            st.write("(not set)")
        st.subheader("Referral decision")
        if result.referral_decision:
            st.markdown(f"**Action:** {result.referral_decision.action.value}")
            st.markdown(result.referral_decision.rationale)
        else:
            st.write("(not set)")

    outcome = result.referral_decision.action.value
    color = "red" if outcome == "refer_to_siu" else "green"
    st.markdown(f"### Outcome: :{color}[{outcome}]  (risk: {result.evidence_summary.risk_level.value})")

    st.divider()
    st.subheader("Memory Insights (LangMem)")
    st.caption(
        "Illustrative only, read-only — uses langmem.create_memory_manager() to "
        "show what an LLM would consider worth remembering from this "
        "investigation. Separate from, and never written to, the real "
        "long-term memory store above (requires GEMINI_API_KEY)."
    )
    if st.button("Extract insights for this investigation"):
        with st.spinner("Extracting insights via LangMem..."):
            try:
                st.session_state["last_insights"] = extract_insights(result)
                st.session_state.pop("last_insights_error", None)
            except RuntimeError as exc:
                st.session_state["last_insights_error"] = str(exc)
                st.session_state.pop("last_insights", None)

    # Rendered unconditionally (not inside the button's if-block) so the
    # result stays visible across later reruns — e.g. clicking the A2A
    # button below triggers a full script rerun too, and st.button() only
    # evaluates True on the run where it was actually clicked.
    if "last_insights" in st.session_state:
        for insight in st.session_state["last_insights"]:
            st.write(f"- {insight['content']}")
    if "last_insights_error" in st.session_state:
        st.error(st.session_state["last_insights_error"])

    st.divider()
    st.subheader("A2A Demonstration")
    st.caption(
        "Sends this investigation's evidence to a separate agent (the "
        "Referral Recommendation Agent), reached over the A2A protocol "
        "rather than a direct function call, and shows its response "
        "(requires GEMINI_API_KEY)."
    )
    if st.button("Get referral recommendation via A2A"):
        if not result.evidence_summary:
            st.warning("No evidence summary available for this investigation.")
        else:
            with st.spinner("Starting A2A agent and sending request..."):
                try:
                    import asyncio
                    import threading
                    import time

                    import uvicorn

                    from a2a_demo.agent_card import AGENT_HOST, AGENT_PORT
                    from a2a_demo.client import get_referral_recommendation
                    from a2a_demo.server import build_app

                    # Started once per Streamlit session, not on every
                    # click/rerun — a second uvicorn.Server on the same
                    # port would fail to bind.
                    if not st.session_state.get("a2a_server_started"):
                        config = uvicorn.Config(
                            build_app(), host=AGENT_HOST, port=AGENT_PORT, log_level="warning"
                        )
                        a2a_server = uvicorn.Server(config)
                        threading.Thread(target=a2a_server.run, daemon=True).start()
                        time.sleep(2)
                        st.session_state["a2a_server_started"] = True

                    evidence_text = (
                        f"risk_level={result.evidence_summary.risk_level.value}; "
                        f"summary={result.evidence_summary.summary_text}"
                    )
                    recommendation = asyncio.run(get_referral_recommendation(evidence_text))
                    st.session_state["last_a2a_recommendation"] = recommendation
                    st.session_state.pop("last_a2a_error", None)
                except Exception as exc:
                    st.session_state["last_a2a_error"] = str(exc)
                    st.session_state.pop("last_a2a_recommendation", None)

    # Same reasoning as the LangMem insights above: render unconditionally
    # so it survives later reruns instead of disappearing on the next click.
    if "last_a2a_recommendation" in st.session_state:
        st.write(st.session_state["last_a2a_recommendation"])
    if "last_a2a_error" in st.session_state:
        st.error(st.session_state["last_a2a_error"])

st.sidebar.divider()
st.sidebar.subheader("Memory state")
try:
    collection = open_store()
    st.sidebar.write(f"{collection.count()} facts in long-term memory")
    query = st.sidebar.text_input("Search memory")
    if query:
        for fact in recall(collection, query, top_k=3):
            st.sidebar.write(f"- {fact['text'][:100]}...")
except Exception as exc:  # pragma: no cover - UI-only degradation path
    st.sidebar.caption(f"Memory store not available yet: {exc}")

st.divider()
st.subheader("Cross-Claim Link Analysis")
st.caption(
    "Distinct from the per-claim Network analysis above: this looks "
    "across every claim on record for entities connected to more than "
    "one claim. Runs locally, no API key needed."
)
shared_entities = find_shared_entities()
if shared_entities:
    for entity, claim_ids in shared_entities.items():
        st.write(f"**{entity}** appears across {len(claim_ids)} claims: {', '.join(claim_ids)}")
else:
    st.write("No entity currently appears across more than one claim.")
