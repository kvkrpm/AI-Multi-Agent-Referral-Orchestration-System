import json
import re
from typing import Any
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert in professional communication and people intelligence.
You analyze LinkedIn profiles and communication patterns to determine the best way to
approach and connect with a specific recruiter. Your output drives message tone and style.
Always respond with valid JSON only. No markdown, no explanation, no preamble."""

PERSONALIZE_PROMPT = """Analyze this recruiter's profile and determine the ideal outreach strategy.

=== RECRUITER PROFILE ===
Name: {recruiter_name}
Title: {recruiter_title}
Company: {recruiter_company}
Summary: {recruiter_summary}
Background Keywords: {background_keywords}
Shared Interests: {shared_interests}
Years at Company: {years_at_company}

=== COMPANY CONTEXT ===
{company_description}

=== ROLE BEING APPLIED FOR ===
{job_title} — {role_summary}

Based on this, determine the ideal outreach persona and strategy. Return JSON with exactly:
{{
  "formality_level": "casual | semi-formal | formal",
  "tone_descriptors": ["e.g. warm", "direct", "enthusiastic", "precise"],
  "recommended_opening": "How to open the message — e.g. 'Reference their recent post about X' or 'Lead with your shared background in Y'",
  "hook_angle": "The single most compelling hook to use — what will make this recruiter stop and read",
  "avoid": ["things to avoid in the message — e.g. 'buzzwords', 'generic praise', 'listing skills'"],
  "personalisation_lines": [
    "A specific line that shows you researched them personally (use their name + something specific)",
    "A second personalisation touch if available"
  ],
  "message_length": "short (under 100 words) | medium (100-150 words) | long (150-200 words)",
  "persona_summary": "1-2 sentence summary of who this recruiter is and what will resonate with them"
}}"""

FALLBACK_PERSONA = {
    "formality_level": "semi-formal",
    "tone_descriptors": ["professional", "confident", "concise"],
    "recommended_opening": "Open with your strongest relevant experience",
    "hook_angle": "Lead with a specific project that directly matches the job requirements",
    "avoid": ["generic openers", "clichés", "listing every skill"],
    "personalisation_lines": [
        "Mention the company's mission and why it genuinely resonates with you"
    ],
    "message_length": "medium (100-150 words)",
    "persona_summary": "No recruiter profile available — using neutral professional persona.",
}


class PersonalizerAgent(BaseAgent):
    """
    A3 — Personalizer Agent
    Reads recruiter_info from A1 and produces a structured persona dict
    that tells A4 exactly how to write the message.
    """

    def __init__(self):
        super().__init__(temperature=0.4)

    def _parse_json(self, raw: str) -> dict:
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            try:
                logger.warning("Direct JSON load failed. Attempting robust Regex block extraction...")
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
                raise ValueError("No valid JSON object boundaries found in LLM text.")
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(
                    f"PersonalizerAgent: Comprehensive JSON parsing breakdown — {e}\nRaw response text:\n{raw}")
                return FALLBACK_PERSONA

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        # FIXED: Signature now matches BaseAgent's dict[str, Any] contract flawlessly
        state_dict = getattr(state, "state", state) if not isinstance(state, dict) else state

        recruiter_info = state_dict.get("recruiter_info", {})
        if not recruiter_info and "A1_ResearchAgent" in state_dict:
            recruiter_info = state_dict["A1_ResearchAgent"].get("recruiter_info", {})

        job_info = state_dict.get("job_info", {})

        if not recruiter_info or recruiter_info.get("recruiter_name") == "Unknown":
            logger.warning("PersonalizerAgent: No recruiter data found. Using fallback.")
            return {"recruiter_persona": FALLBACK_PERSONA}

        logger.info(f"PersonalizerAgent: Actively engineering persona for {recruiter_info.get('recruiter_name')}...")

        # Build clean string sequences out of variable lists safely to prevent dict-joins
        bg_kw = recruiter_info.get("background_keywords", [])
        if isinstance(bg_kw, list):
            bg_str = ", ".join([str(k.get("keyword", k) if isinstance(k, dict) else k) for k in bg_kw])
        else:
            bg_str = str(bg_kw)

        sh_int = recruiter_info.get("shared_interests", [])
        if isinstance(sh_int, list):
            sh_str = ", ".join([str(i.get("interest", i) if isinstance(i, dict) else i) for i in sh_int])
        else:
            sh_str = str(sh_int)

        prompt = PERSONALIZE_PROMPT.format(
            recruiter_name=recruiter_info.get("recruiter_name", "Unknown"),
            recruiter_title=recruiter_info.get("recruiter_title", "Recruiter"),
            recruiter_company=recruiter_info.get("recruiter_company", ""),
            recruiter_summary=recruiter_info.get("recruiter_summary", ""),
            background_keywords=bg_str,
            shared_interests=sh_str,
            years_at_company=recruiter_info.get("years_at_company", "unknown"),
            company_description=job_info.get("company_description", ""),
            job_title=job_info.get("job_title", ""),
            role_summary=job_info.get("role_summary", ""),
        )

        raw = self._invoke(SYSTEM_PROMPT, prompt)
        persona = self._parse_json(raw)

        logger.info(
            f"PersonalizerAgent: persona — formality={persona.get('formality_level')}, "
            f"hook={persona.get('hook_angle', '')[:60]}..."
        )

        return {"recruiter_persona": persona}
