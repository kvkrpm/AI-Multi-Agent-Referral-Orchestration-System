"""
Thin LangGraph node wrappers.
Each function receives the full AgentState, instantiates the relevant agent,
calls agent.run(state), and returns only the keys that agent updated.
LangGraph merges the returned dict back into the shared state automatically.
"""

import logging
from graph.state import AgentState
from agents.a1_research import ResearchAgent
from agents.a2_profile_analyzer import ProfileAnalyzerAgent
from agents.a3_personalizer import PersonalizerAgent
from agents.a4_message_crafter import MessageCrafterAgent
from agents.a5_tone_reviewer import ToneReviewerAgent
from agents.a6_delivery import DeliveryAgent
# Inside your graph/nodes.py file:
from backend.agents.a1_research import ResearchAgent
from backend.agents.a2_profile_analyzer import ProfileAnalyzerAgent
from backend.agents.a3_personalizer import PersonalizerAgent

def research_node(state):
    # ── CRITICAL FIX: Add () to instantiate the agent object properly! ──
    agent = ResearchAgent()
    return agent.run(state)

def profile_analyzer_node(state):
    # ── CRITICAL FIX: Add () here as well ──
    agent = ProfileAnalyzerAgent()
    return agent.run(state)

def personalizer_node(state):
    # ── CRITICAL FIX: Add () here as well ──
    agent = PersonalizerAgent()
    return agent.run(state)

# Apply this exact same layout to your message_crafter_node, tone_reviewer_node, etc.!


logger = logging.getLogger(__name__)


def research_node(state: AgentState) -> dict:
    logger.info(">>> Node: research")
    agent = ResearchAgent()
    return agent.run(state)


def profile_analyzer_node(state: AgentState) -> dict:
    logger.info(">>> Node: profile_analyzer")
    agent = ProfileAnalyzerAgent()
    return agent.run(state)


def personalizer_node(state: AgentState) -> dict:
    logger.info(">>> Node: personalizer")
    agent = PersonalizerAgent()
    return agent.run(state)


def message_crafter_node(state: AgentState) -> dict:
    logger.info(">>> Node: message_crafter")
    agent = MessageCrafterAgent()
    return agent.run(state)


def tone_reviewer_node(state: AgentState) -> dict:
    logger.info(">>> Node: tone_reviewer")
    agent = ToneReviewerAgent()
    return agent.run(state)


def delivery_node(state: AgentState) -> dict:
    logger.info(">>> Node: delivery")
    agent = DeliveryAgent()
    return agent.run(state)