import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def _sanitize_state(state: Any) -> Dict[str, Any]:
    """Helper to defensively convert LangGraph list history back into a single clean dict."""
    if isinstance(state, list):
        valid_dicts = [item for item in state if isinstance(item, dict)]
        return valid_dicts[-1] if valid_dicts else {}

    state_dict = getattr(state, "state", state) if not isinstance(state, dict) else state
    return state_dict if isinstance(state_dict, dict) else {}


# ==============================================================================
# 1. RESEARCH NODE
# ==============================================================================
def research_node(state: Any) -> Dict[str, Any]:
    logger.info(">>> Node: research")
    state_dict = _sanitize_state(state)

    from backend.agents.a1_research import ResearchAgent
    agent = ResearchAgent()
    result = agent.run(state_dict)

    if not isinstance(result, dict):
        result = {}

    return {
        "job_info": result.get("job_info", {}),
        "recruiter_info": result.get("recruiter_info", {}),
        "status": "running"
    }


# ==============================================================================
# 2. PROFILE ANALYZER NODE
# ==============================================================================
def profile_analyzer_node(state: Any) -> Dict[str, Any]:
    logger.info(">>> Node: profile_analyzer")
    state_dict = _sanitize_state(state)

    from backend.agents.a2_profile_analyzer import ProfileAnalyzerAgent
    agent = ProfileAnalyzerAgent()
    result = agent.run(state_dict)

    if not isinstance(result, dict):
        result = {}

    analysis_payload = result.get("profile_analysis", result.get("analysis", result))
    if not isinstance(analysis_payload, dict):
        analysis_payload = {}

    score = analysis_payload.get("match_score", analysis_payload.get("overall_score", 75))

    return {
        "profile_analysis": analysis_payload,
        "match_score": int(score),
        "overall_score": int(score),
        "status": "running"
    }


# ==============================================================================
# 3. PERSONALIZER NODE
# ==============================================================================
def personalizer_node(state: Any) -> Dict[str, Any]:
    logger.info(">>> Node: personalizer")
    state_dict = _sanitize_state(state)

    from backend.agents.a3_personalizer import PersonalizerAgent
    agent = PersonalizerAgent()
    result = agent.run(state_dict)

    if not isinstance(result, dict):
        result = {}

    return {
        "recruiter_persona": result.get("recruiter_persona", {}),
        "status": "running"
    }


# ==============================================================================
# 4. MESSAGE CRAFTER NODE
# ==============================================================================
def message_crafter_node(state: Any) -> Dict[str, Any]:
    logger.info(">>> Node: message_crafter")
    state_dict = _sanitize_state(state)

    from backend.agents.a4_message_crafter import MessageCrafterAgent
    agent = MessageCrafterAgent()
    result = agent.run(state_dict)

    if not isinstance(result, dict):
        result = {}

    return {
        "message_variants": result.get("message_variants", []),
        "craft_notes": result.get("craft_notes", ""),
        "status": "running"
    }


# ==============================================================================
# 5. TONE REVIEWER NODE
# ==============================================================================
def tone_reviewer_node(state: Any) -> Dict[str, Any]:
    logger.info(">>> Node: tone_reviewer")
    state_dict = _sanitize_state(state)

    from backend.agents.a5_tone_reviewer import ToneReviewerAgent
    agent = ToneReviewerAgent()
    result = agent.run(state_dict)

    if not isinstance(result, dict):
        result = {}

    return {
        "tone_reviews": result.get("tone_reviews", []),
        "best_variant_label": result.get("best_variant_label", "Variant A"),
        "tone_score": float(result.get("tone_score", 8.0)),
        "passes_threshold": bool(result.get("passes_threshold", True)),
        "tone_feedback": result.get("tone_feedback", ""),
        "retry_count": int(result.get("retry_count", state_dict.get("retry_count", 0)))
    }


# ==============================================================================
# 6. DELIVERY NODE
# ==============================================================================
def delivery_node(state: Any) -> Dict[str, Any]:
    logger.info(">>> Node: delivery")
    state_dict = _sanitize_state(state)

    from backend.agents.a6_delivery import DeliveryAgent
    agent = DeliveryAgent()
    result = agent.run(state_dict)

    if not isinstance(result, dict):
        result = {}

    return {
        "final_message": result.get("final_message", ""),
        "final_variant_label": result.get("final_variant_label", "Variant A"),
        "all_variants": result.get("all_variants", []),
        "run_summary": result.get("run_summary", {}),
        "status": "complete"
    }
