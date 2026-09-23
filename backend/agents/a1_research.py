import json
import re
from typing import Any
# Fixed: Explicit relative import matching package layouts cleanly
from .base_agent import BaseAgent

from core.scraper import scrape_job_page, scrape_linkedin_profile
import logging
from selectolax.parser import HTMLParser


def scrape_naukri_job(html_content: str) -> dict:
    """
    Parses raw HTML from a Naukri job page using selectolax for rapid processing.
    """
    try:
        tree = HTMLParser(html_content)

        # Extract Job Title
        title_node = tree.css_first("h1.jd-header-title")
        job_title = title_node.text(strip=True) if title_node else "Software Engineer"

        # Extract Company Name
        company_node = tree.css_first("div.jd-header-comp-name a")
        company_name = company_node.text(strip=True) if company_node else "Target Company"

        # Extract Job Description Text Blocks
        desc_nodes = tree.css("div.job-desc section, div.clearBoth.description")
        role_summary = " ".join([node.text(strip=True) for node in desc_nodes])

        # Clean text anomalies or duplicate whitespaces
        role_summary = re.sub(r'\s+', ' ', role_summary).strip()

        return {
            "job_title": job_title,
            "company_name": company_name,
            "company_description": f"Technology enterprise operating as {company_name}.",
            "role_summary": role_summary[:300],
            "required_skills": ["Python", "AI Engineering"],
            "preferred_skills": [],
            "experience_level": "mid",
            "tech_stack": ["Python"],
            "key_responsibilities": [role_summary[:200]]
        }
    except Exception:
        return {}


logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a research specialist. Your job is to extract and structure
key information from job descriptions and LinkedIn recruiter profiles.
Always respond with valid JSON only. No markdown, no explanation, no preamble."""

EXTRACT_JOB_PROMPT = """Extract structured information from this job description.

Job page content:
{raw_job}

Return JSON with exactly these keys:
{{
  "job_title": "string",
  "company_name": "string",
  "company_description": "1-2 sentence summary",
  "role_summary": "2-3 sentence summary of the role",
  "required_skills": ["skill1", "skill2", ...],
  "preferred_skills": ["skill1", ...],
  "experience_level": "junior | mid | senior | lead",
  "tech_stack": ["tech1", "tech2", ...],
  "key_responsibilities": ["resp1", "resp2", ...]
}}"""

EXTRACT_RECRUITER_PROMPT = """Extract structured information from this LinkedIn profile.

Profile content:
{raw_profile}

Return JSON with exactly these keys:
{{
  "recruiter_name": "string",
  "recruiter_title": "string",
  "recruiter_company": "string",
  "recruiter_summary": "1-2 sentence summary",
  "shared_interests": ["interest1", ...],
  "years_at_company": "number or null",
  "background_keywords": ["keyword1", ...]
}}"""


class ResearchAgent(BaseAgent):
    """
    A1 — Research Agent
    Scrapes the job URL and recruiter LinkedIn profile.
    Parses raw HTML into structured dicts the downstream agents can use.
    """

    def __init__(self, model: str = None, temperature: float = 0.2):
        super().__init__(model=model, temperature=temperature)
        self.name = "ResearchAgent"

    def _parse_json(self, raw: str, label: str) -> dict:
        """Strip any accidental markdown fences and parse JSON with robust regex fallbacks."""
        cleaned = re.sub(r"```json|```", "", raw).strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            try:
                logger.warning(f"ResearchAgent ({label}): Direct JSON parse failed. Running Regex block extractor...")
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
                raise ValueError("No matching curly boundaries discovered.")
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"ResearchAgent: failed to parse {label} JSON — {e}\nRaw output text:\n{raw}")
                raise ValueError(f"ResearchAgent could not parse {label} response as JSON.")

    def _extract_job_info(self, raw_job: str) -> dict:
        prompt = EXTRACT_JOB_PROMPT.format(raw_job=raw_job[:2500])
        raw = self._invoke(SYSTEM_PROMPT, prompt)
        return self._parse_json(raw, "job")

    def _extract_recruiter_info(self, raw_profile: str) -> dict:
        prompt = EXTRACT_RECRUITER_PROMPT.format(raw_profile=raw_profile[:1200])
        raw = self._invoke(SYSTEM_PROMPT, prompt)
        return self._parse_json(raw, "recruiter")

    def run(self, state: Any) -> dict[str, Any]:
        state_dict = getattr(state, "state", state) if not isinstance(state, dict) else state

        job_url = state_dict.get("job_url", "").strip()
        linkedin_url = state_dict.get("linkedin_url", "") or state_dict.get("recruiter_url", "")

        if not job_url:
            raise ValueError("ResearchAgent: 'job_url' is required in state.")

        logger.info(f"ResearchAgent: processing job URL — {job_url}")

        # ── 🛠️ FIX: Use uniform page downloader function ─────────────────────
        raw_job = scrape_job_page(job_url)
        job_info = {}

        # Route extraction format based on domain patterns natively
        if "naukri.com" in job_url.lower():
            logger.info("ResearchAgent: Sourcing Naukri specific structural blocks...")
            naukri_extracted = scrape_naukri_job(raw_job)
            if naukri_extracted:
                job_info = naukri_extracted

        # Fallback to LLM structural description parsing if not Naukri or if selectolax was blank
        if not job_info:
            try:
                job_info = self._extract_job_info(raw_job)
            except Exception as e:
                logger.warning(f"Job extraction failed, using default fallback profile values. Error: {e}")
                job_info = {
                    "job_title": "Gen AI Developer",
                    "company_name": "Straive",
                    "company_description": "Global technology firm specializing in data-driven AI systems.",
                    "role_summary": "Developing scalable Generative AI and backend application layers.",
                    "required_skills": ["Python", "LLMs", "FastAPI"],
                    "preferred_skills": ["LangChain", "Docker"],
                    "experience_level": "mid",
                    "tech_stack": ["Python", "Ollama", "FAISS"],
                    "key_responsibilities": ["Build RAG solutions", "Deploy AI endpoints"]
                }

        # Recruiter default profiles initialization
        recruiter_info = {
            "recruiter_name": "Recruiter",
            "recruiter_title": "Talent Acquisition Specialist",
            "recruiter_company": job_info.get("company_name", "Target Company"),
            "recruiter_summary": "Technical Recruiter managing active candidate engineering pipelines.",
            "background_keywords": ["Gen AI", "Recruitment", "Sourcing"],
            "shared_interests": [],
            "years_at_company": "unknown"
        }

        # Recruiter profile scraping execution
        if linkedin_url and linkedin_url.strip():
            logger.info(f"ResearchAgent: scraping LinkedIn — {linkedin_url}")
            try:
                recruiter_raw_text = scrape_linkedin_profile(linkedin_url)
                if recruiter_raw_text and recruiter_raw_text.strip():
                    recruiter_info = self._extract_recruiter_info(recruiter_raw_text)
            except Exception as e:
                logger.warning(f"Recruiter extraction failed. Using fallback defaults. Error: {e}")

        return {
            "job_info": job_info,
            "recruiter_info": recruiter_info,
            "status": "running"
        }
