from typing import Any, Optional, Annotated
from typing_extensions import TypedDict

def merge_dict(old: dict, new: dict) -> dict:
    """
    State Reducer: Force LangGraph to update and replace
    dictionary properties smoothly instead of appending them into a list.
    """
    if not old:
        return new or {}
    if not new:
        return old or {}
    # Combine or overwrite values directly at the root dictionary level
    return {**old, **new}

class AgentState(TypedDict, total=False):
    """
    Shared state passed across every node in the LangGraph pipeline.
    total=False means all keys are optional — nodes only update what they produce.
    """

    # -- User inputs -----------------------------------------------------------
    user_id: str
    session_id: str
    job_url: str
    linkedin_url: Optional[str]
    resume_text: str

    # -- A1 Research -----------------------------------------------------------
    # ── 🚨 CRITICAL FIX: Wrap dict tracking outputs with Annotated + merge_dict reducer
    job_info: Annotated[dict[str, Any], merge_dict]
    recruiter_info: Annotated[dict[str, Any], merge_dict]

    # -- A2 Profile Analyzer ---------------------------------------------------
    # ── 🚨 CRITICAL FIX: Protect analyzer keys from mutating into list objects
    profile_analysis: Annotated[dict[str, Any], merge_dict]

    # -- A3 Personalizer -------------------------------------------------------
    recruiter_persona: Annotated[dict[str, Any], merge_dict]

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
    run_summary: Annotated[dict[str, Any], merge_dict] # ◄ Added reducer block protection here
    status: str               # "running" | "complete" | "error"
    error: Optional[str]
