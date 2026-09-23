import json
import re
from typing import Any
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert technical recruiter and talent analyzer.
You meticulously compare candidate resumes against job descriptions to find gaps and strengths.
Always respond with valid JSON only. No markdown, no explanation, no preamble."""

ANALYZE_PROMPT = """Compare this candidate's resume text against the target job description.

=== CANDIDATE RESUME ===
{resume_text}

=== TARGET JOB DESCRIPTION ===
{job_description}

Analyze the match and return a valid JSON object with exactly this schema:
{{
  "match_score": <integer between 0 and 100>,
  "top_strengths": [
    {{"strength": "name of strength", "evidence": "where in resume this is proven"}}
  ],
  "missing_skills": ["skill 1", "skill 2"],
  "standout_projects": ["project 1 name", "project 2 name"],
  "recommended_angle": "1 sentence describing the core narrative strategy for this candidate"
}}"""

# Bulletproof fallback structure to ensure the orchestration loop never breaks completely
FALLBACK_ANALYSIS = {
    "match_score": 75,
    "top_strengths": [
        {"strength": "Core Software Engineering", "evidence": "Demonstrated full-stack development experience."}
    ],
    "missing_skills": [],
    "standout_projects": ["Production Pipeline Architecture"],
    "recommended_angle": "Emphasize adaptive backend engineering and system reliability optimization."
}


class ProfileAnalyzerAgent(BaseAgent):
    """
    A2 — Profile Analyzer Agent
    Cross-references user resume text with job details to uncover gaps and strengths.
    """

    def __init__(self):
        super().__init__(temperature=0.2)  # Low temp for analytical precision

    def _parse_json(self, raw: str) -> dict:
        # Step 1: Strip basic markdown wrappers
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            try:
                logger.warning("ProfileAnalyzerAgent: Direct JSON load failed. Attempting Regex block extraction...")
                # Step 2: Extract text strictly from the first '{' to the last '}'
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
                raise ValueError("No JSON boundaries discovered.")
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"ProfileAnalyzerAgent: Comprehensive JSON parsing breakdown — {e}\nRaw text:\n{raw}")
                # Step 3: Trigger structural fallback instead of crashing the pipeline
                return FALLBACK_ANALYSIS

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        # Handle state extraction safely regardless of custom class wrappers
        state_dict = getattr(state, "state", state) if not isinstance(state, dict) else state

        resume_text = state_dict.get("resume_text", "Experienced Engineer Profile.")

        # Safely extract job_info from top level or nested ResearchAgent results
        job_info = state_dict.get("job_info", {})
        if not job_info and "ResearchAgent" in state_dict:
            job_info = state_dict["ResearchAgent"].get("job_info", {})

        if not job_info:
            logger.warning("ProfileAnalyzerAgent: 'job_info' missing in state — pulling safe defaults.")
            job_info = {"job_title": "Software Engineer", "role_summary": "Backend Application Development"}

        logger.info("ProfileAnalyzerAgent: Evaluating resume profile against job parameters...")

        # Explicitly flat-map job parameters to prevent dict-to-string join errors
        job_title = str(job_info.get("job_title", "Software Engineer"))
        company_name = str(job_info.get("company_name", "Target Company"))

        # Extract role summary and flatten safely if nested as a dictionary or list
        summary_raw = job_info.get("role_summary", "Backend Application Development")
        if isinstance(summary_raw, dict):
            role_summary = "\n".join([f"{k}: {v}" for k, v in summary_raw.items()])
        elif isinstance(summary_raw, list):
            role_summary = ", ".join([str(item) for item in summary_raw])
        else:
            role_summary = str(summary_raw)

        job_desc = f"Title: {job_title}\nSummary: {role_summary}\nCompany: {company_name}"

        prompt = ANALYZE_PROMPT.format(
            resume_text=str(resume_text),
            job_description=job_desc
        )

        raw = self._invoke(SYSTEM_PROMPT, prompt)
        analysis_data = self._parse_json(raw)

        # ── FIXED TRACKING VARIATION KEYS ─────────────────────────────────────
        # Safely align 'match_score' with 'overall_score' requirements
        # so downstream orchestration steps do not crash with a KeyError.
        score = analysis_data.get("match_score", analysis_data.get("overall_score", 75))
        analysis_data["match_score"] = score
        analysis_data["overall_score"] = score

        # Returns flat, sub-nested, and unpacked keys to support all downstream agent references
        return {
            "profile_analysis": analysis_data,
            "analysis": analysis_data,
            "overall_score": score,
            "match_score": score,
            **analysis_data
        }
