"""
LangGraph StateGraph pipeline for ConfidenceReach.

Graph topology:
    research -> profile_analyzer -> personalizer -> message_crafter

                                                          |
                                                    tone_reviewer
                                                    /           \
                                    (score < 7 & retries < 3)  (score >= 7 or retries >= 3)

                                           |                          |
                                    message_crafter              delivery -> END
"""
import logging
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, END

#  CRITICAL: Force the pipeline to import your annotated state definition!
from graph.state import AgentState
from graph.nodes import (
    research_node,
    profile_analyzer_node,
    personalizer_node,
    message_crafter_node,
    tone_reviewer_node,
    delivery_node,
)
from graph.edges import should_retry_or_deliver


logger = logging.getLogger(__name__)

# ============================================================
# Core State Schema Configuration
# ============================================================
# Force strict primitive and dict models to replace list appender defaults


# ============================================================
# In-Memory Persistent Memory Setup
# ============================================================
# Pure memory checkpointer prevents Windows port clashes or object instantiation hangs
memory_checkpointer = MemorySaver()

# ============================================================
# Node Constants
# ============================================================
RESEARCH = "research"
PROFILE_ANALYZER = "profile_analyzer"
PERSONALIZER = "personalizer"
MESSAGE_CRAFTER = "message_crafter"
TONE_REVIEWER = "tone_reviewer"
DELIVERY = "delivery"

# ============================================================
# Config Helper
# ============================================================
def get_thread_config(session_id: str):
    return {
        "configurable": {
            "thread_id": session_id
        }
    }

# ============================================================
# Build Graph
# ============================================================
def build_graph():
    """
    Builds and compiles the LangGraph workflow
    with memory persistence enabled.
    """
    graph = StateGraph(AgentState)

    # Nodes mapped cleanly to your functional boundary proxies
    graph.add_node(RESEARCH, research_node)
    graph.add_node(PROFILE_ANALYZER, profile_analyzer_node)
    graph.add_node(PERSONALIZER, personalizer_node)
    graph.add_node(MESSAGE_CRAFTER, message_crafter_node)
    graph.add_node(TONE_REVIEWER, tone_reviewer_node)
    graph.add_node(DELIVERY, delivery_node)

    # Entry point configuration
    graph.set_entry_point(RESEARCH)

    # Linear routing topology flow
    graph.add_edge(RESEARCH, PROFILE_ANALYZER)
    graph.add_edge(PROFILE_ANALYZER, PERSONALIZER)
    graph.add_edge(PERSONALIZER, MESSAGE_CRAFTER)
    graph.add_edge(MESSAGE_CRAFTER, TONE_REVIEWER)

    # Conditional routing evaluation check
    graph.add_conditional_edges(
        TONE_REVIEWER,
        should_retry_or_deliver,
        {
            "crafter": MESSAGE_CRAFTER,
            "delivery": DELIVERY,
        },
    )

    # Exit execution pipeline path
    graph.add_edge(DELIVERY, END)

    workflow = graph.compile(
        checkpointer=memory_checkpointer
    )

    logger.info("ConfidenceReach multi-agent graph pipeline compiled successfully.")
    return workflow

# ============================================================
# Create Singleton Workflow App Instance
# ============================================================
app = build_graph()

# ============================================================
# Sync Runner
# ============================================================
def run_pipeline(initial_state: AgentState, session_id: str) -> AgentState:
    config = get_thread_config(session_id)
    logger.info(f"Pipeline starting - session_id={session_id}")

    # Stream node results so the API can expose live progress to the frontend.
    from db.database import SessionLocal
    from db import queries

    final_state: AgentState = dict(initial_state)
    completed_nodes: list[str] = []
    db = SessionLocal()
    try:
        queries.update_message_status(
            db, session_id, "running", current_node=RESEARCH, completed_nodes=[]
        )
        for event in app.stream(initial_state, config=config):
            for node_name, state_slice in event.items():
                if node_name not in completed_nodes:
                    completed_nodes.append(node_name)
                final_state = {**final_state, **state_slice}
                next_node = None
                if node_name == RESEARCH:
                    next_node = PROFILE_ANALYZER
                elif node_name == PROFILE_ANALYZER:
                    next_node = PERSONALIZER
                elif node_name == PERSONALIZER:
                    next_node = MESSAGE_CRAFTER
                elif node_name == MESSAGE_CRAFTER:
                    next_node = TONE_REVIEWER
                elif node_name == TONE_REVIEWER:
                    next_node = DELIVERY if state_slice.get("passes_threshold", False) else MESSAGE_CRAFTER
                queries.update_message_status(
                    db,
                    session_id,
                    "running",
                    current_node=next_node,
                    completed_nodes=completed_nodes,
                )
    finally:
        db.close()

    logger.info(
        f"Pipeline complete - session_id={session_id}, "
        f"status={final_state.get('status')}, "
        f"tone_score={final_state.get('tone_score')}"
    )
    return final_state

# ============================================================
# Async Runner
# ============================================================
async def arun_pipeline(initial_state: AgentState, session_id: str):
    """
    Async streaming runner for live event state telemetry updates.
    """
    config = get_thread_config(session_id)
    logger.info(f"Async pipeline starting - session_id={session_id}")

    async def event_generator():
        async for event in app.astream(initial_state, config=config):
            for node_name, state_slice in event.items():
                logger.debug(f"Node completed: {node_name}")
                yield node_name, state_slice

    return event_generator()
