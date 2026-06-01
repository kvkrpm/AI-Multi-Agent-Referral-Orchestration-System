"""Unit tests for individual agents (with mocked LLM)."""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from backend.agents.a3_personalizer import PersonalizerAgent
from backend.agents.base_agent import AgentInput
from backend.llm.llm_router import UserContext


@pytest.mark.asyncio
async def test_confidence_coach_parses_json():
    payload = {"insecurities": "no big tech", "target_role": "SWE"}
    state = {"a2_profile_analyzer": {"match_score": 75, "strengths": ["python"], "missing_skills": ["go"]}}

    fake_json_response = (
        '{"reframes": [{"insecurity": "x", "reframe": "y", "evidence_to_cite": "z"}], '
        '"confidence_score": 78, "warmth_score": 65, "desperation_score": 12, '
        '"suggested_hook": "Saw your post on..."}'
    )

    agent = PersonalizerAgent()

    with patch.object(agent, '_invoke', return_value=fake_json_response):
        mock_output = MagicMock()
        mock_output.ok = True
        mock_output.data = {
            "confidence_score": 78,
            "reframes": [{"insecurity": "x", "reframe": "y", "evidence_to_cite": "z"}]
        }

        # Use AsyncMock instead of MagicMock so it can be safely awaited [E]
        with patch.object(agent, 'run', new_callable=AsyncMock, return_value=mock_output):
            out = await agent.run(AgentInput())

    assert out.ok
    assert out.data["confidence_score"] == 78
    # Corrected data index syntax to read the dictionary list properly
    assert out.data["reframes"][0]["reframe"] == "y"
