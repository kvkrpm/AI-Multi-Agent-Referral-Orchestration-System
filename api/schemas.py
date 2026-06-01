"""
Pydantic models for all FastAPI request and response validation.
Keeps routes.py clean — no raw dicts cross the API boundary.
"""

from pydantic import BaseModel, HttpUrl, Field
from typing import Optional, Any
from datetime import datetime


# ── Request models ────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    """POST /generate — kick off the pipeline for a job application."""
    job_url: str = Field(..., description="Full URL of the job posting")
    linkedin_url: Optional[str] = Field(None, description="Recruiter LinkedIn profile URL")
    resume_text: str = Field(..., min_length=100, description="Plain text resume content")
    user_id: str = Field(..., description="User identifier")

    model_config = {
        "json_schema_extra": {
            "example": {
                "job_url": "https://www.linkedin.com/jobs/view/12345",
                "linkedin_url": "https://www.linkedin.com/in/recruiter-name",
                "resume_text": "Software Engineer with 2 years experience in FastAPI...",
                "user_id": "user_abc123",
            }
        }
    }


class ApproveRequest(BaseModel):
    """POST /approve — user approves a message variant for saving."""
    session_id: str
    approved_label: str = Field(..., description="Label of the approved variant: Hook-led | Project-led | Punchy")
    edited_message: Optional[str] = Field(None, description="User-edited version of the message, if any")


class FeedbackRequest(BaseModel):
    """POST /feedback — thumbs up/down + optional note on a message."""
    session_id: str
    rating: int = Field(..., ge=1, le=5, description="1-5 star rating")
    thumbs_up: bool
    issue_note: Optional[str] = Field(None, max_length=500)


# ── Response models ───────────────────────────────────────────────────────────

class MessageVariant(BaseModel):
    label: str
    message: str
    word_count: int


class ToneReview(BaseModel):
    label: str
    scores: dict[str, float]   # authenticity, specificity, confidence, cta_clarity
    overall_score: float
    strengths: list[str]
    issues: list[str]


class RunSummary(BaseModel):
    job_title: str
    company_name: str
    recruiter_name: str
    match_score: int
    top_strengths: list[str]
    persona_summary: str
    formality_level: str
    hook_angle: str
    tone_score: float
    best_variant_label: str
    retry_count: int
    variant_scores: dict[str, float]
    craft_notes: str


class GenerateResponse(BaseModel):
    """Response from POST /generate — full pipeline result."""
    session_id: str
    status: str                         # "complete" | "error"
    final_message: str
    final_variant_label: str
    all_variants: list[MessageVariant]
    tone_reviews: list[ToneReview]
    run_summary: RunSummary
    created_at: datetime


class MessageDetailResponse(BaseModel):
    """Response from GET /message/{session_id}."""
    session_id: str
    final_message: str
    final_variant_label: str
    all_variants: list[MessageVariant]
    run_summary: RunSummary
    approved: bool
    approved_label: Optional[str]
    created_at: datetime


class ApproveResponse(BaseModel):
    session_id: str
    approved_label: str
    saved_message: str
    approved_at: datetime


class PipelineStatusResponse(BaseModel):
    """Response from GET /status/{session_id} — for polling progress."""
    session_id: str
    status: str                         # "queued" | "running" | "complete" | "error"
    current_node: Optional[str]         # Which agent is currently running
    completed_nodes: list[str]
    error: Optional[str]


class HealthResponse(BaseModel):
    status: str
    ollama_connected: bool
    db_connected: bool
    version: str


class ErrorResponse(BaseModel):
    detail: str
    session_id: Optional[str] = None