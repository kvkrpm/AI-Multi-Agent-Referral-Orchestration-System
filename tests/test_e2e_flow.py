"""End-to-end graph test using deterministic agent outputs."""
from uuid import uuid4

from backend.agents.a1_research import ResearchAgent
from backend.agents.a2_profile_analyzer import ProfileAnalyzerAgent
from backend.agents.a3_personalizer import PersonalizerAgent
from backend.agents.a4_message_crafter import MessageCrafterAgent
from backend.agents.a5_tone_reviewer import ToneReviewerAgent
from backend.agents.a6_delivery import DeliveryAgent
from graph.pipeline import run_pipeline


def test_pipeline_runs_end_to_end_without_external_services(monkeypatch):
    """The graph should reach delivery when every agent returns valid state."""
    monkeypatch.setattr(
        ResearchAgent,
        "run",
        lambda self, state: {
            "job_info": {"job_title": "Software Engineer"},
            "recruiter_info": {"recruiter_name": "Jane Doe"},
        },
    )
    monkeypatch.setattr(
        ProfileAnalyzerAgent,
        "run",
        lambda self, state: {
            "profile_analysis": {"match_score": 80, "strengths": ["Python"]}
        },
    )
    monkeypatch.setattr(
        PersonalizerAgent,
        "run",
        lambda self, state: {"recruiter_persona": {"formality_level": "warm"}},
    )
    monkeypatch.setattr(
        MessageCrafterAgent,
        "run",
        lambda self, state: {
            "message_variants": [{"label": "Variant A", "message": "Hello Jane"}],
            "craft_notes": "Relevant and concise.",
        },
    )
    monkeypatch.setattr(
        ToneReviewerAgent,
        "run",
        lambda self, state: {
            "tone_reviews": [{"label": "Variant A", "score": 8}],
            "best_variant_label": "Variant A",
            "tone_score": 8.0,
            "passes_threshold": True,
            "retry_count": 0,
        },
    )
    monkeypatch.setattr(
        DeliveryAgent,
        "run",
        lambda self, state: {
            "final_message": "Hello Jane",
            "final_variant_label": "Variant A",
            "all_variants": [{"label": "Variant A", "message": "Hello Jane"}],
            "run_summary": {"match_score": 80},
        },
    )

    result = run_pipeline(
        {
            "session_id": uuid4().hex,
            "job_url": "https://example.com/job",
            "resume_text": "Python engineer",
            "user_id": "test-user",
        },
        uuid4().hex,
    )

    assert result["status"] == "complete"
    assert result["final_message"] == "Hello Jane"
    assert result["final_variant_label"] == "Variant A"
    assert result["run_summary"]["match_score"] == 80
