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
- Return only the final message text — no labels, no JSON, no explanation
"""


class DeliveryAgent(BaseAgent):
    """
    A6 — Delivery Agent

    Takes the best-scoring variant from A5, performs a final polish pass,
    and prepares the delivery payload.

    Output:
        - final_message
        - final_variant_label
        - all_variants
        - run_summary
        - status

    Never auto-sends. Output is clipboard-ready text.
    """

    def __init__(self):
        super().__init__(temperature=0.2)

    # ------------------------------------------------------------------
    # Score helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_score(review: dict) -> float:
        """
        Safely extract a score from an A5 review.

        Preferred order:
            overall_score
            match_score
            tone_score
            score

        Returns 0 if no valid score exists.
        """

        for key in (
            "overall_score",
            "match_score",
            "tone_score",
            "score",
        ):
            value = review.get(key)

            if value is None:
                continue

            try:
                return float(value)
            except (TypeError, ValueError):
                logger.warning(
                    "DeliveryAgent: invalid %s value %r for review %s",
                    key,
                    value,
                    review.get("label", "<unknown>"),
                )

        return 0.0

    # ------------------------------------------------------------------
    # Variant selection
    # ------------------------------------------------------------------

    def _pick_best_variant(
        self,
        variants: list[dict],
        best_label: str,
        reviews: list[dict] | None = None,
    ) -> dict:
        """
        Select the best variant.

        Priority:
            1. Explicit best_variant_label if valid
            2. Highest-scoring reviewed variant
            3. First variant as final fallback
        """

        if not variants:
            return {}

        # --------------------------------------------------------------
        # 1. Explicit best label
        # --------------------------------------------------------------

        if best_label:
            for variant in variants:
                if variant.get("label") == best_label:
                    logger.info(
                        "DeliveryAgent: selected explicit best variant '%s'.",
                        best_label,
                    )
                    return variant

            logger.warning(
                "DeliveryAgent: best_label '%s' not found in variants.",
                best_label,
            )

        # --------------------------------------------------------------
        # 2. Select highest-scoring variant from reviews
        # --------------------------------------------------------------

        if reviews:
            scored_reviews = []

            for review in reviews:
                label = review.get("label")

                if not label:
                    continue

                score = self._get_score(review)

                scored_reviews.append((score, label))

            if scored_reviews:
                scored_reviews.sort(reverse=True)

                highest_score, highest_label = scored_reviews[0]

                logger.info(
                    "DeliveryAgent: selecting highest-scoring variant "
                    "'%s' with score %.2f.",
                    highest_label,
                    highest_score,
                )

                for variant in variants:
                    if variant.get("label") == highest_label:
                        return variant

        # --------------------------------------------------------------
        # 3. Final fallback
        # --------------------------------------------------------------

        logger.warning(
            "DeliveryAgent: unable to determine best variant — using first variant."
        )

        return variants[0]

    # ------------------------------------------------------------------
    # LLM polishing
    # ------------------------------------------------------------------

    def _polish(self, message: str) -> str:
        prompt = POLISH_PROMPT.format(message=message)

        polished = self._invoke(
            SYSTEM_PROMPT,
            prompt,
        )

        return (polished or message).strip()

    # ------------------------------------------------------------------
    # Run summary
    # ------------------------------------------------------------------

    def _build_summary(self, state: dict) -> dict:
        """Build a safe dashboard summary regardless of pipeline data shape."""

        job_info = state.get("job_info") or {}
        analysis = state.get("profile_analysis") or {}
        persona = state.get("recruiter_persona") or {}
        recruiter_info = state.get("recruiter_info") or {}
        reviews = state.get("tone_reviews") or []

        # --------------------------------------------------------------
        # Normalize dictionaries
        # --------------------------------------------------------------

        if not isinstance(job_info, dict):
            logger.warning(
                "DeliveryAgent: job_info expected dict, got %s",
                type(job_info).__name__,
            )
            job_info = {}

        if not isinstance(analysis, dict):
            logger.warning(
                "DeliveryAgent: profile_analysis expected dict, got %s",
                type(analysis).__name__,
            )
            analysis = {}

        if not isinstance(persona, dict):
            logger.warning(
                "DeliveryAgent: recruiter_persona expected dict, got %s",
                type(persona).__name__,
            )
            persona = {}

        if not isinstance(recruiter_info, dict):
            logger.warning(
                "DeliveryAgent: recruiter_info expected dict, got %s",
                type(recruiter_info).__name__,
            )
            recruiter_info = {}

        # --------------------------------------------------------------
        # Variant scores
        # --------------------------------------------------------------

        variant_scores = {}

        if isinstance(reviews, list):
            for review in reviews:

                if not isinstance(review, dict):
                    logger.warning(
                        "DeliveryAgent: skipping invalid review type: %s",
                        type(review).__name__,
                    )
                    continue

                label = review.get("label")

                if not label:
                    continue

                variant_scores[label] = self._get_score(review)

        # --------------------------------------------------------------
        # Strengths
        # --------------------------------------------------------------

        top_strengths = []

        strengths = analysis.get("top_strengths", [])

        if isinstance(strengths, list):

            for strength in strengths:

                if isinstance(strength, dict):
                    value = strength.get("strength")

                    if value:
                        top_strengths.append(value)

                elif isinstance(strength, str):
                    top_strengths.append(strength)

        # --------------------------------------------------------------
        # Summary
        # --------------------------------------------------------------

        return {
            "job_title": job_info.get("job_title", ""),
            "company_name": job_info.get("company_name", ""),
            "recruiter_name": recruiter_info.get("recruiter_name", ""),

            "match_score": analysis.get("match_score", 0),

            "top_strengths": top_strengths,

            "persona_summary": persona.get("persona_summary", ""),
            "formality_level": persona.get("formality_level", ""),
            "hook_angle": persona.get("hook_angle", ""),

            "tone_score": state.get("tone_score", 0),

            "best_variant_label": state.get(
                "best_variant_label",
                "",
            ),

            "retry_count": state.get("retry_count", 0),

            "variant_scores": variant_scores,

            "craft_notes": state.get("craft_notes", ""),
        }

    # ------------------------------------------------------------------
    # Main execution
    # ------------------------------------------------------------------

    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        """
        Execute final delivery stage.
        """

        variants = state.get("message_variants") or []
        reviews = state.get("tone_reviews") or []
        best_label = state.get("best_variant_label") or ""

        def run(self, state: dict[str, Any]) -> dict[str, Any]:
            """
            Execute final delivery stage.
            """

            variants = state.get("message_variants") or []
            reviews = state.get("tone_reviews") or []
            best_label = state.get("best_variant_label") or ""

            # DEBUG: Check the actual data types coming into A6
            logger.info(
                "DeliveryAgent STATE TYPES: "
                "job_info=%s, profile_analysis=%s, recruiter_persona=%s, "
                "recruiter_info=%s, tone_reviews=%s, message_variants=%s",
                type(state.get("job_info")).__name__,
                type(state.get("profile_analysis")).__name__,
                type(state.get("recruiter_persona")).__name__,
                type(state.get("recruiter_info")).__name__,
                type(state.get("tone_reviews")).__name__,
                type(state.get("message_variants")).__name__,
            )

            if not variants:
                raise ValueError(
                    "DeliveryAgent: 'message_variants' missing — pipeline incomplete."
                )

            logger.info(
                "DeliveryAgent: received %d message variants and %d reviews.",
                len(variants),
                len(reviews),
            )

            # ... rest of your existing code

        # --------------------------------------------------------------
        # Validate variants
        # --------------------------------------------------------------

        if not variants:
            raise ValueError(
                "DeliveryAgent: 'message_variants' missing — pipeline incomplete."
            )

        logger.info(
            "DeliveryAgent: received %d message variants and %d reviews.",
            len(variants),
            len(reviews),
        )

        # --------------------------------------------------------------
        # Select best variant
        # --------------------------------------------------------------

        best_variant = self._pick_best_variant(
            variants=variants,
            best_label=best_label,
            reviews=reviews,
        )

        if not best_variant:
            raise ValueError(
                "DeliveryAgent: unable to select a message variant."
            )

        selected_label = best_variant.get("label", "")

        raw_message = (
            best_variant.get("message")
            or best_variant.get("text")
            or ""
        )

        if not raw_message:
            raise ValueError(
                "DeliveryAgent: selected variant has no message text."
            )

        # --------------------------------------------------------------
        # Polish final message
        # --------------------------------------------------------------

        logger.info(
            "DeliveryAgent: polishing '%s' variant (%s words)...",
            selected_label,
            best_variant.get("word_count", "?"),
        )

        polished_message = self._polish(raw_message)

        # --------------------------------------------------------------
        # Build summary
        # --------------------------------------------------------------

        # Use the actual selected label rather than the possibly-empty
        # incoming best_variant_label.
        summary_state = dict(state)
        summary_state["best_variant_label"] = selected_label

        summary = self._build_summary(summary_state)

        # --------------------------------------------------------------
        # Final logging
        # --------------------------------------------------------------

        logger.info(
            "DeliveryAgent: done — final message %d words, tone score %s",
            len(polished_message.split()),
            state.get("tone_score", 0),
        )

        # --------------------------------------------------------------
        # Return pipeline state
        # --------------------------------------------------------------

        return {
            "final_message": polished_message,
            "final_variant_label": selected_label,
            "all_variants": variants,
            "run_summary": summary,
            "status": "complete",
        }