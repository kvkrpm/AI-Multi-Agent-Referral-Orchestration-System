"""Orchestrator — ReAct-style sequential router for the 6-agent pipeline.

Linear by default (each agent reads previous state), but the orchestrator
supports skipping / retrying / branching by reading agent verdicts.
"""
from __future__ import annotations
import logging
from typing import AsyncIterator, Any
from . import base_agent
from .a1_research import ResearchAgent
from .a2_profile_analyzer import ProfileAnalyzerAgent
from .a3_personalizer import PersonalizerAgent
from .a4_message_crafter import MessageCrafterAgent
from .a5_tone_reviewer import ToneReviewerAgent
from .a6_delivery import DeliveryAgent
from ..llm.llm_router import UserContext

log = logging.getLogger(__name__)


class Orchestrator:
    def __init__(self):
        self.pipeline: list[base_agent.BaseAgent] = [
            ResearchAgent(),
            ProfileAnalyzerAgent(),
            PersonalizerAgent(),
            MessageCrafterAgent(),
            ToneReviewerAgent(),
            DeliveryAgent(),
        ]

    async def run(self, user: UserContext, payload: dict) -> dict:
        state: dict[str, dict] = {}
        outputs: list[base_agent.AgentOutput] = []

        for agent in self.pipeline:
            # Safely fetch name attribute if it exists, otherwise fall back to class name
            agent_name = getattr(agent, "name", agent.__class__.__name__)
            inp = base_agent.AgentInput(user=user, payload=payload, state=state)
            log.info("Running agent: %s", agent_name)
            out = await agent.run(inp)
            outputs.append(out)
            state[agent_name] = out.data
            if not out.ok:
                log.error("Agent %s failed: %s — halting pipeline", agent_name, out.error)
                break

        return {
            "ok": all(o.ok for o in outputs),
            "state": state,
            "trace": [o.model_dump() for o in outputs],
        }

    async def stream(self, user: UserContext, payload: dict) -> AsyncIterator[base_agent.AgentOutput]:
        """Yield each agent output as it completes — for SSE / live progress UI."""
        state: dict[str, dict] = {}
        for agent in self.pipeline:
            agent_name = getattr(agent, "name", agent.__class__.__name__)
            inp = base_agent.AgentInput(user=user, payload=payload, state=state)
            out = await agent.run(inp)
            state[agent_name] = out.data
            yield out
            if not out.ok:
                break
