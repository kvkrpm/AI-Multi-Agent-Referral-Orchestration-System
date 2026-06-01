"""Background task wrappers — run by `rq worker pipeline`."""
from __future__ import annotations
import asyncio
from ..agents.orchestrator import Orchestrator
from ..llm.llm_router import UserContext

_orch = Orchestrator()


def run_pipeline_job(payload: dict) -> dict:
    user = UserContext(
        user_id=payload.get("user_id", "anon"),
        plan=payload.get("plan", "free"),
        byok_provider=payload.get("byok_provider"),
        byok_key=payload.get("byok_key"),
    )
    return asyncio.run(_orch.run(user, payload))
