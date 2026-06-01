from typing import Any
from .base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a final-stage editor. Polish a LinkedIn outreach message
so it is ready to send — clean formatting, natural line breaks, no artifacts.
Return only the final polished message text. Nothing else."""

POLISH_PROMPT = """Polish this LinkedIn outreach message for final delivery.

Message to polish:
{message}

Rules:
- Fix any punctuation, capitalisation, or spacing issues
- Ensure natural paragraph breaks (2-3 sentences per paragraph max)
- Remove any leftover placeholder text like [NAME] or [COMPANY] if not filled
- Do NOT change the meaning, tone, or structure
- Do NOT add a subject line or sign-off unless already present
- Return only the final message text — no labels, no JSON, no explanation"""


class DeliveryAgent(BaseAgent):
    """
    A6 — Delivery Agent
    Takes the best-scoring variant from A5, does a final polish pass,
    and prepares the delivery payload: the ready-to-send message,
    all variants for display, and a full run summary.
    Never auto-sends. Output is clipboard-ready text.
    """

    def __init__(self):
        super().__init__(temperature=0.2)

    def _pick_best_variant(
        self, variants: list[dict], best_label: str
    ) -> dict:
        """Return the variant matching best_label, or first variant as fallback."""
        for v in variants:
            if v.get("label") == best_label:
                return v
        logger.warning(
            f"DeliveryAgent: best_label '{best_label}' not found in variants — using first."
        )
        return variants[0] if variants else {}

    def _polish(self, message: str) -> str:
        prompt = POLISH_PROMPT.format(message=message)
        return self._invoke(SYSTEM_PROMPT, prompt)

    def _build_summary(self, state: dict) -> dict:
        """Assemble a human-readable run summary for the Streamlit dashboard."""
        job_info = state.get("job_info", {})
        analysis = state.get("profile_analysis", {})
        persona = state.get("recruiter_persona", {})
        reviews = state.get("tone_reviews", [])

        return {
            "job_title": job_info.get("job_title", ""),
            "company_name": job_info.get("company_name", ""),
            "recruiter_name": state.get("recruiter_info", {}).get("recruiter_name", ""),
            "match_score": analysis.get("match_score", 0),
            "top_strengths": [
                s["strength"] for s in analysis.get("top_strengths", [])
            ],
            "persona_summary": persona.get("persona_summary", ""),
            "formality_level": persona.get("formality_level", ""),
            "hook_angle": persona.get("hook_angle", ""),
            "tone_score": state.get("tone_score", 0),
            "best_variant_label": state.get("best_variant_label", ""),
            "retry_count": state.get("retry_count", 0),
            "variant_scores": {
                r["label"]: r["overall_score"] for r in reviews
            },
            "craft_notes": state.get("craft_notes", ""),
        }

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        variants = state.get("message_variants", [])
        best_label = state.get("best_variant_label", "")

        if not variants:
            raise ValueError("DeliveryAgent: 'message_variants' missing — pipeline incomplete.")

        best_variant = self._pick_best_variant(variants, best_label)
        raw_message = best_variant.get("message", "")

        if not raw_message:
            raise ValueError("DeliveryAgent: best variant has no message text.")

        logger.info(
            f"DeliveryAgent: polishing '{best_label}' variant "
            f"({best_variant.get('word_count', '?')} words)..."
        )

        polished_message = self._polish(raw_message)
        summary = self._build_summary(state)

        logger.info(
            f"DeliveryAgent: done — final message {len(polished_message.split())} words, "
            f"tone score {state.get('tone_score', 0)}"
        )

        return {
            "final_message": polished_message,
            "final_variant_label": best_label,
            "all_variants": variants,
            "run_summary": summary,
            "status": "complete",
        }