"""End-to-end orchestrator test using a mock LLM client."""
import pytest
from unittest.mock import AsyncMock, patch
from backend.agents.orchestrator import Orchestrator
from backend.llm.base import ChatResponse
from backend.llm.llm_router import UserContext
@pytest.mark.asyncio
async def test_pipeline_runs_end_to_end(monkeypatch):
    fake = ChatResponse(
        content='{"match_score": 80, "matched_skills": ["py"], "missing_skills": [], '
                '"strengths": ["x"], "red_flags": [], "reframes": [], '
                '"confidence_score": 80, "warmth_score": 70, "desperation_score": 10, '
                '"suggested_hook": "hi", "drafts": [{"tone": "warm", "message": "hello"}], '
                '"confidence": 80, "warmth": 80, "length_fit": 90, "issues": [], "verdict": "pass"}',
        model="mock", provider="mock",
    )

    async def fake_chat(*args, **kwargs):
        return fake

        with patch("backend.llm.llm_router.agent_router") as gr, \
                patch("backend.core.scraper.scrape_url", new=AsyncMock(return_value="JD text")), \
                patch("backend.core.scraper.scrape_linkedin_profile",
                      new=AsyncMock(return_value="Name: Jane\nHeadline: Senior SWE\nExperience: Python Developer")):
            router = gr.return_value
        router.chat = fake_chat

        orch = Orchestrator()
        result = await orch.run(
            UserContext(user_id="u1", plan="free"),
            {"job_url": "https://example.com/job", "hr_linkedin_url": "https://linkedin.com/in/jane",
             "resume_text": "I do python", "target_role": "engineer", "insecurities": "no FAANG"},
        )
        assert result["ok"]
        assert "a6_delivery" in result["state"]
        assert result["state"]["a6_delivery"]["cards"]
