import json
import re
from typing import Any
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert at writing compelling, authentic outreach messages
for job seekers. You write messages that feel human, specific, and confident — never
generic, never desperate. Always respond with valid JSON only. No markdown, no preamble."""

CRAFT_PROMPT = """Write 3 distinct LinkedIn outreach message variants for this job seeker.

=== CANDIDATE PROFILE ===
Resume summary: {resume_summary}
Top strengths: {top_strengths}
Standout projects: {standout_projects}
Recommended angle: {recommended_angle}
Matched skills: {matched_skills}

=== TARGET ROLE ===
Job title: {job_title}
Company: {company_name}
Role summary: {role_summary}

=== RECRUITER PERSONA ===
Recruiter name: {recruiter_name}
Formality: {formality_level}
Tone: {tone_descriptors}
Hook angle: {hook_angle}
Opening strategy: {recommended_opening}
Personalisation lines: {personalisation_lines}
Avoid: {avoid}
Message length: {message_length}

=== RETRY CONTEXT (if this is a retry) ===
Retry number: {retry_count}
Previous tone feedback: {tone_feedback}

Instructions:
- Variant 1: Follow the hook angle exactly as specified
- Variant 2: Lead with the strongest matched project/skill
- Variant 3: Shorter, punchier — get to the ask in 2 sentences, then value prop
- Each variant must use at least one personalisation line
- Never use phrases like "I hope this message finds you well", "I came across your profile",
  "I am passionate about", or any generic opener
- End each message with a soft, specific CTA (not "let me know if you're interested")
- Respect the message_length guideline

Return JSON with exactly:
{{
  "variants": [
    {{
      "label": "Hook-led",
      "message": "full message text",
      "word_count": <integer>
    }},
    {{
      "label": "Project-led",
      "message": "full message text",
      "word_count": <integer>
    }},
    {{
      "label": "Punchy",
      "message": "full message text",
      "word_count": <integer>
    }}
  ],
  "craft_notes": "1 sentence explaining the core strategic choice made across all variants"
}}"""

# Robust fallback data object so your application never breaks if parsing completely fails
FALLBACK_DATA = {
    "variants": [
        {
            "label": "Hook-led",
            "message": "Hi, I noticed your team is expanding. Given my background building scalable Python microservices and RAG pipelines, I wanted to reach out regarding open roles.",
            "word_count": 25
        }
    ],
    "craft_notes": "Using fallback professional profile matching."
}


class MessageCrafterAgent(BaseAgent):
    """
    A4 — Message Crafter Agent
    Uses outputs from A1 (job info), A2 (profile analysis), and A3 (recruiter persona)
    to draft 3 distinct message variants.
    """

    def __init__(self):
        super().__init__(temperature=0.75)

    def _parse_json(self, raw: str) -> dict:
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            try:
                logger.warning("MessageCrafterAgent: Direct JSON load failed. Attempting Regex block extraction...")
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
                raise ValueError("No JSON bounds found.")
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"MessageCrafterAgent: Comprehensive JSON parsing breakdown — {e}\nRaw:\n{raw}")
                return FALLBACK_DATA

    def _build_resume_summary(self, resume_text: str, analysis: dict) -> str:
        """Pull the top strengths safely to avoid KeyError crashes."""
        strengths = analysis.get("top_strengths", [])
        if not isinstance(strengths, list):
            return str(resume_text)[:800]

        lines = []
        for s in strengths:
            if isinstance(s, dict):
                # FIXED CAUSE: Uses .get() with safe fallback defaults instead of direct index tracking keys
                st_name = s.get("strength", "Technical Expertise")
                st_ev = s.get("evidence", s.get("proof", "Proven experience matching core competencies."))
                lines.append(f"- {st_name}: {st_ev}")
            elif isinstance(s, str):
                lines.append(f"- {s}")

        return "\n".join(lines) if lines else str(resume_text)[:800]

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        state_dict = getattr(state, "state", state) if not isinstance(state, dict) else state

        job_info = state_dict.get("job_info", {}) or state_dict.get("ResearchAgent", {}).get("job_info", {})
        recruiter_info = state_dict.get("recruiter_info", {}) or state_dict.get("ResearchAgent", {}).get(
            "recruiter_info", {})

        analysis = state_dict.get("profile_analysis", {}) or state_dict.get("ProfileAnalyzerAgent",
                                                                            {}) or state_dict.get("analysis", {})
        persona = state_dict.get("recruiter_persona", {}) or state_dict.get("PersonalizerAgent", {})

        resume_text = state_dict.get("resume_text", "")
        retry_count = state_dict.get("retry_count", 0)
        tone_feedback = state_dict.get("tone_feedback", "")

        if not job_info:
            raise ValueError("MessageCrafterAgent: 'job_info' missing — run ResearchAgent first.")

        logger.info(f"MessageCrafterAgent: crafting messages (retry #{retry_count})")
        resume_summary = self._build_resume_summary(resume_text, analysis)

        # Helper to convert list properties safely into strings to prevent dict-to-string format exceptions
        def safe_join(data_key: Any) -> str:
            if isinstance(data_key, list):
                return ", ".join(
                    [str(item.get("strength", item) if isinstance(item, dict) else item) for item in data_key])
            return str(data_key or "")

        prompt = CRAFT_PROMPT.format(
            resume_summary=resume_summary,
            top_strengths=safe_join(analysis.get("top_strengths", [])),
            standout_projects=safe_join(analysis.get("standout_projects", [])),
            recommended_angle=str(analysis.get("recommended_angle", "")),
            matched_skills=safe_join(analysis.get("matched_skills", [])[:8]),
            job_title=str(job_info.get("job_title", "")),
            company_name=str(job_info.get("company_name", "")),
            role_summary=str(job_info.get("role_summary", "")),
            recruiter_name=str(recruiter_info.get("recruiter_name", "the recruiter")),
            formality_level=str(persona.get("formality_level", "semi-formal")),
            tone_descriptors=safe_join(persona.get("tone_descriptors", [])),
            hook_angle=str(persona.get("hook_angle", "")),
            recommended_opening=str(persona.get("recommended_opening", "")),
            personalisation_lines=safe_join(persona.get("personalisation_lines", [])),
            avoid=safe_join(persona.get("avoid", [])),
            message_length=str(persona.get("message_length", "medium (100-150 words)")),
            retry_count=retry_count,
            tone_feedback=tone_feedback if retry_count > 0 else "N/A — first attempt",
        )

        raw = self._invoke(SYSTEM_PROMPT, prompt)
        result = self._parse_json(raw)

        variants = result.get("variants", result.get("drafts", []))

        # Returns broad sub-keys mapping to ensure varying check requirements downstream resolve cleanly
        return {
            "message_variants": variants,
            "variants": variants,
            "message_drafts": result,
            "craft_notes": result.get("craft_notes", ""),
        }
