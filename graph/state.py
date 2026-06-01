from typing import Any, Optional
from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    """
    Shared state passed across every node in the LangGraph pipeline.
    total=False means all keys are optional — nodes only update what they produce.

    Flow of data:
      INPUT           -> job_url, linkedin_url, resume_text, user_id, session_id
      A1 Research     -> job_info, recruiter_info
      A2 Analyzer     -> profile_analysis
      A3 Personalizer -> recruiter_persona
      A4 Crafter      -> message_variants, craft_notes
      A5 Reviewer     -> tone_reviews, best_variant_label, tone_score,
                         passes_threshold, tone_feedback, retry_count
      A6 Delivery     -> final_message, final_variant_label, all_variants,
                         run_summary, status
    """

    # -- User inputs -----------------------------------------------------------
    user_id: str
    session_id: str
    job_url: str
    linkedin_url: Optional[str]
    resume_text: str

    # -- A1 Research -----------------------------------------------------------
    job_info: dict[str, Any]
    recruiter_info: dict[str, Any]

    # -- A2 Profile Analyzer ---------------------------------------------------
    profile_analysis: dict[str, Any]

    # -- A3 Personalizer -------------------------------------------------------
    recruiter_persona: dict[str, Any]

    # -- A4 Message Crafter ----------------------------------------------------
    message_variants: list[dict[str, Any]]
    craft_notes: str

    # -- A5 Tone Reviewer ------------------------------------------------------
    tone_reviews: list[dict[str, Any]]
    best_variant_label: str
    tone_score: float
    passes_threshold: bool
    tone_feedback: str        # Specific instructions for A4 on retry
    retry_count: int          # Starts at 0; A5 increments on each failed review

    # -- A6 Delivery -----------------------------------------------------------
    final_message: str        # Polished, clipboard-ready message
    final_variant_label: str
    all_variants: list[dict[str, Any]]
    run_summary: dict[str, Any]
    status: str               # "running" | "complete" | "error"
    error: Optional[str]