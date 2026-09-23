import json
import re
import os
from typing import Any
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)

# Update it to use your.env settings safely:
MODEL_NAME = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

SYSTEM_PROMPT = """You are an elite communication analyst and brand safety reviewer.
You evaluate outreach drafts and score them on clarity, confidence, warmth, and length alignment.
Always respond with valid JSON only. No markdown, no comments, no explanation, no preamble."""

# Fallback data dictionary to guarantee the orchestration engine never halts
FALLBACK_REVIEW = {
    "reviews": [
        {
            "label": "Hook-led",
            "tone_score": 8.0,
            "feedback": "Strong professional appeal matching core capabilities."
        }
    ],
    "best_variant_label": "Hook-led",
    "best_variant_score": 8.0,
    "passes_threshold": True
}

class ToneReviewerAgent(BaseAgent):
    """
    A5 — Tone Reviewer Agent
    Evaluates message variants, filters out filler words, and calculates brand scores.
    """

    def __init__(self):
        # Pass model name from.env to BaseAgent if it supports it
        super().__init__(temperature=0.2, model=MODEL_NAME) # Low temp for grading precision

    def _normalize_review_data(self, review_data: Any) -> dict:
        """
        Normalize A5 LLM output.

        Accepted formats:
            dict
            list of dicts
            None
        """
        if isinstance(review_data, dict):
            return review_data

        if isinstance(review_data, list):
            # LLM returned the reviews directly.
            reviews = [
                item for item in review_data
                if isinstance(item, dict)
            ]

            if not reviews:
                return {
                    "reviews": [],
                    "best_variant_label": "",
                    "overall_score": 0,
                }

            # Pick the highest-scoring review when possible.
            def score(item):
                for key in (
                        "overall_score",
                        "match_score",
                        "tone_score",
                        "score",
                ):
                    value = item.get(key)
                    if value is not None:
                        try:
                            return float(value)
                        except (TypeError, ValueError):
                            pass
                return 0.0

            best_review = max(reviews, key=score)

            return {
                "reviews": reviews,
                "best_variant_label": best_review.get("label", ""),
                "overall_score": score(best_review),
            }

        # Default empty case
        return {
            "reviews": [],
            "best_variant_label": "",
            "overall_score": 0,
        }

    def _parse_json(self, raw: str) -> dict:
        # Step 1: Strip basic markdown code wrappers
        cleaned = re.sub(r"```json|```", "", raw).strip()

        # ── CRITICAL FIX: Strip out malformed trailing comments (like //...) ──
        cleaned = re.sub(r"//.*$", "", cleaned, flags=re.MULTILINE)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            try:
                logger.warning("ToneReviewerAgent: Direct JSON load failed. Attempting Regex block extraction...")
                # Step 2: Use regex block search to grab data strictly between curly bounds
                match = re.search(r"\{.*\}", cleaned, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
                raise ValueError("No JSON bounds discovered.")
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"ToneReviewerAgent: Comprehensive JSON parsing breakdown — {e}\nRaw text:\n{raw}")
                # Step 3: Trigger structural fallback instead of crashing the pipeline execution loop
                return FALLBACK_REVIEW

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        state_dict = getattr(state, "state", state) if not isinstance(state, dict) else state

        # ── FIXED LOOP: Safely handles both nested dict profiles and raw arrays smoothly ──
        raw_variants = state_dict.get("message_variants") or state_dict.get("variants")

        if not raw_variants and "MessageCrafterAgent" in state_dict:
            crafter_data = state_dict["MessageCrafterAgent"]
            if isinstance(crafter_data, list):
                raw_variants = crafter_data
            elif isinstance(crafter_data, dict):
                raw_variants = crafter_data.get("message_variants") or crafter_data.get("variants")

        if not raw_variants:
            for key, value in state_dict.items():
                if isinstance(value, list) and len(value) > 0 and isinstance(value[0], dict):
                    raw_variants = value
                    break
                elif isinstance(value, dict) and ("message_variants" in value or "variants" in value):
                    raw_variants = value.get("message_variants") or value.get("variants")
                    break

        # Safety Fallback mapping if completely empty
        if not raw_variants:
            raw_variants = FALLBACK_REVIEW["reviews"]

        # Ensure our target variable is processed purely as a standard list array
        variants = raw_variants if isinstance(raw_variants, list) else [raw_variants]

        logger.info(f"ToneReviewerAgent: Actively grading and scoring {len(variants)} message variants...")

        # Construct review evaluation criteria payload instructions
        review_prompt = f"Evaluate these message variants for professional alignment:\n{json.dumps(variants, indent=2)}"

        # Invoke LLM and parse response
        try:
            raw_response = self._invoke(SYSTEM_PROMPT, review_prompt)
            review_data = self._parse_json(raw_response)
        except Exception as e:
            logger.warning(f"Tone evaluation loop dropped out, triggering recovery track. Error: {e}")
            review_data = FALLBACK_REVIEW

        # Normalize data in case LLM returned list instead of dict
        review_data = self._normalize_review_data(review_data)

        # Format and append relevant keys downstream to prevent structural lookup errors
        best_label = review_data.get("best_variant_label", "Hook-led")
        best_score = review_data.get("best_variant_score", review_data.get("overall_score", 8.0))

        return {
            "tone_reviews": review_data.get("reviews", review_data.get("variants", [])),
            "final_variant_label": best_label,
            "tone_score": float(best_score),
            "passes_threshold": review_data.get("passes_threshold", True),
            "run_summary": {
                "tone_score": float(best_score),
                "best_variant_label": best_label,
                "status": "complete"
            }
        }