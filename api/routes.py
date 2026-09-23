"""
FastAPI route definitions for ConfidenceReach.

Endpoints:
    POST /generate — kick off pipeline, returns full result
    GET /message/{id} — fetch a saved message by session_id
    GET /status/{id} — poll pipeline status
    POST /approve — user approves + optionally edits a variant
    POST /feedback — thumbs up/down + issue note
    GET /messages/{user_id} — dashboard: list user's past messages
    GET /health — health check: Ollama + DB connectivity
"""

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
)
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from api.schemas import (
    ApproveRequest,
    ApproveResponse,
    FeedbackRequest,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    MessageDetailResponse,
    PipelineStatusResponse,
    RunSummary,
)
from core.config import settings
from db import queries
from db.database import get_db
from graph.pipeline import app, run_pipeline
from graph.state import AgentState

logger = logging.getLogger(__name__)

router = APIRouter()

# ============================================================================
# STREAMING PIPELINE
# ============================================================================

@router.post("/run")
async def handle_pipeline(payload: dict):
    """
    Stream LangGraph events for a pipeline run.
    """
    config = {
        "configurable": {
            "thread_id": payload["session_id"]
        }
    }

    async def event_generator():
        async for event in app.astream_events(
            payload["input_state"],
            config,
            version="v2",
        ):
            if event["event"] == "on_chat_model_stream":
                chunk = event["data"].get("chunk")
                if chunk is not None:
                    content = getattr(chunk, "content", "")
                    if content:
                        yield content

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )

# ============================================================================
# HELPERS
# ============================================================================
def _message_to_response(record) -> MessageDetailResponse:
    """
    Convert a database Message record into MessageDetailResponse.
    """
    raw_summary = getattr(record, "run_summary", None)

    # Parse JSON string if necessary
    if isinstance(raw_summary, str):
        try:
            raw_summary = json.loads(raw_summary)
        except (json.JSONDecodeError, TypeError):
            raw_summary = {}

    if not isinstance(raw_summary, dict):
        raw_summary = {}

    # Top strengths
    raw_strengths = raw_summary.get("top_strengths", [])
    if not isinstance(raw_strengths, list):
        raw_strengths = []

    top_strengths = []
    for strength in raw_strengths:
        if isinstance(strength, dict):
            value = strength.get("strength")
            if value:
                top_strengths.append(str(value))
        elif isinstance(strength, str):
            top_strengths.append(strength)

    # Variant scores
    raw_variant_scores = raw_summary.get("variant_scores", {})
    if not isinstance(raw_variant_scores, dict):
        raw_variant_scores = {}

    variant_scores = {}
    for label, score in raw_variant_scores.items():
        try:
            variant_scores[str(label)] = float(score)
        except (TypeError, ValueError):
            variant_scores[str(label)] = 0.0

    # Best variant
    best_variant_label = (
        raw_summary.get("best_variant_label")
        or getattr(record, "final_variant_label", None)
        or getattr(record, "approved_label", None)
        or "Variant A"
    )

    # Build RunSummary
    validated_summary = RunSummary(
        job_title=str(
            raw_summary.get("job_title", "Software Engineer")
            or "Software Engineer"
        ),
        company_name=str(
            raw_summary.get("company_name", "Target Company")
            or "Target Company"
        ),
        recruiter_name=str(
            raw_summary.get("recruiter_name", "Hiring Professional")
            or "Hiring Professional"
        ),
        match_score=int(raw_summary.get("match_score", 0) or 0),
        top_strengths=top_strengths,
        persona_summary=str(
            raw_summary.get("persona_summary", "Professional interaction profile.")
            or "Professional interaction profile."
        ),
        formality_level=str(
            raw_summary.get("formality_level", "professional")
            or "professional"
        ),
        hook_angle=str(
            raw_summary.get("hook_angle", "Value Proposition Alignment")
            or "Value Proposition Alignment"
        ),
        tone_score=float(raw_summary.get("tone_score", 0.0) or 0.0),
        best_variant_label=str(best_variant_label),
        retry_count=int(raw_summary.get("retry_count", 0) or 0),
        variant_scores=variant_scores,
        craft_notes=str(
            raw_summary.get("craft_notes", "Message constructed cleanly.")
            or "Message constructed cleanly."
        ),
    )

    # Record ID
    record_id = str(getattr(record, "session_id", "unknown_id"))

    # Final message
    final_message = (
        getattr(record, "final_message", None)
        or getattr(record, "generated_message", None)
        or ""
    )

    # Final variant
    final_variant_label = (
        getattr(record, "final_variant_label", None)
        or getattr(record, "approved_label", None)
        or best_variant_label
        or "Variant A"
    )

    # Created timestamp
    created_at = getattr(record, "created_at", None)
    if created_at is None:
        created_at = datetime.now(timezone.utc)

    # All variants
    all_variants = getattr(record, "all_variants", None)
    if not isinstance(all_variants, list):
        all_variants = []

    # Approval status
    approved = bool(getattr(record, "approved", False))

    # Final response
    return MessageDetailResponse(
        id=record_id,
        session_id=str(record.session_id),
        final_message=str(final_message),
        final_variant_label=str(final_variant_label),
        approved_label=str(
            getattr(record, "approved_label", None)
            or final_variant_label
            or "Variant A"
        ),
        approved=approved,
        all_variants=all_variants,
        created_at=created_at,
        tone_score=float(getattr(record, "tone_score", 0.0) or 0.0),
        run_summary=validated_summary,
        status=str(getattr(record, "status", "complete") or "complete"),
    )

# ============================================================================
# BACKGROUND PIPELINE
# ============================================================================

def _run_pipeline_task(
    session_id: str,
    initial_state: AgentState,
    user_id: str,
    db_url: str,
) -> None:
    """
    Run the full LangGraph pipeline in a background task.
    A separate SQLAlchemy session is used because BackgroundTasks execute
    outside the original request context.
    """
    from db.database import SessionLocal
    db = SessionLocal()
    start_ms = int(time.time() * 1000)

    try:
        # --------------------------------------------------------------------
        # Mark as running
        # --------------------------------------------------------------------
        queries.update_message_status(db, session_id, "running")

        # --------------------------------------------------------------------
        # Execute LangGraph pipeline
        # --------------------------------------------------------------------
        final_state = run_pipeline(initial_state, session_id)

        # --------------------------------------------------------------------
        # Save final pipeline result
        # --------------------------------------------------------------------
        queries.save_pipeline_result(db, session_id, final_state)

        # --------------------------------------------------------------------
        # Usage information
        # --------------------------------------------------------------------
        elapsed_ms = int(time.time() * 1000) - start_ms
        run_summary = final_state.get("run_summary", {}) or {}

        queries.log_usage(
            db,
            user_id=user_id,
            session_id=session_id,
            model_used=settings.OLLAMA_MODEL,
            retry_count=final_state.get("retry_count", 0),
            tone_score=final_state.get("tone_score"),
            match_score=run_summary.get("match_score"),
            pipeline_ms=elapsed_ms,
        )

        logger.info(
            "Pipeline complete — session=%s tone=%s elapsed=%sms",
            session_id,
            final_state.get("tone_score"),
            elapsed_ms,
        )

    except Exception as e:
        logger.exception("Pipeline failed — session=%s error=%s", session_id, e)
        try:
            queries.update_message_status(db, session_id, "error")
            record = queries.get_message(db, session_id)
            if record:
                record.error = str(e)
                db.commit()
        except Exception:
            logger.exception(
                "Failed to save pipeline error for session=%s", session_id
            )
    finally:
        db.close()

# ============================================================================
# GENERATE
# ============================================================================

@router.post("/generate", response_model=GenerateResponse, status_code=202)
async def generate_message(
    request: GenerateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Start the 6-agent pipeline.
    Returns 202 immediately with a session_id.
    """
    session_id = str(uuid.uuid4())

    # ------------------------------------------------------------------------
    # User
    # ------------------------------------------------------------------------
    queries.get_or_create_user(db, request.user_id)

    # ------------------------------------------------------------------------
    # Create message record
    # ------------------------------------------------------------------------
    queries.create_message_record(
        db,
        session_id=session_id,
        user_id=request.user_id,
        job_url=request.job_url,
        linkedin_url=request.linkedin_url,
    )

    # ------------------------------------------------------------------------
    # Cache resume
    # ------------------------------------------------------------------------
    queries.update_user_resume(db, request.user_id, request.resume_text)

    # ------------------------------------------------------------------------
    # Initial LangGraph state
    # ------------------------------------------------------------------------
    recruiter_url = str(
        getattr(request, "recruiter_url", getattr(request, "linkedin_url", ""))
        or ""
    ).strip()

    linkedin_url = str(
        getattr(request, "linkedin_url", getattr(request, "recruiter_url", ""))
        or ""
    ).strip()

    initial_state = {
        "job_url": str(request.job_url).strip(),
        "recruiter_url": recruiter_url,
        "linkedin_url": linkedin_url,
        "resume_text": str(request.resume_text).strip(),
        "user_id": str(request.user_id).strip(),
    }

    # ------------------------------------------------------------------------
    # Start background pipeline
    # ------------------------------------------------------------------------
    background_tasks.add_task(
        _run_pipeline_task,
        session_id=session_id,
        initial_state=initial_state,
        user_id=request.user_id,
        db_url=settings.DB_PATH,
    )

    logger.info("Pipeline queued — session=%s user=%s", session_id, request.user_id)

    # ------------------------------------------------------------------------
    # Immediate response
    # ------------------------------------------------------------------------
    return GenerateResponse(
        session_id=session_id,
        status="queued",
        final_message="",
        final_variant_label="",
        all_variants=[],
        tone_reviews=[],
        run_summary=RunSummary(
            job_title="",
            company_name="",
            recruiter_name="",
            match_score=0,
            top_strengths=[],
            persona_summary="",
            formality_level="",
            hook_angle="",
            tone_score=0.0,
            best_variant_label="",
            retry_count=0,
            variant_scores={},
            craft_notes="",
        ),
        created_at=datetime.now(timezone.utc),
    )

# ============================================================================
# STATUS
# ============================================================================

@router.get("/status/{session_id}", response_model=PipelineStatusResponse)
async def get_pipeline_status(
    session_id: str, db: Session = Depends(get_db)
):
    """
    Return current pipeline status.
    """
    record = queries.get_message(db, session_id)
    if not record:
        raise HTTPException(
            status_code=404,
            detail=f"Session '{session_id}' not found."
        )

    return PipelineStatusResponse(
        session_id=session_id,
        status=record.status,
        current_node=record.current_node,
        completed_nodes=record.completed_nodes or [],
        error=record.error,
    )

# ============================================================================
# GET MESSAGE
# ============================================================================

@router.get("/message/{session_id}", response_model=MessageDetailResponse)
async def get_message(
    session_id: str, db: Session = Depends(get_db)
):
    """
    Fetch completed message and metadata by session_id.
    """
    record = queries.get_message(db, session_id)
    if not record:
        raise HTTPException(
            status_code=404,
            detail=f"Message for session '{session_id}' not found."
        )

    return _message_to_response(record)

# ============================================================================
# APPROVE
# ============================================================================

@router.post("/approve", response_model=ApproveResponse)
async def approve_message(
    request: ApproveRequest, db: Session = Depends(get_db)
):
    """
    Approve a generated message.
    Save the selected variant, including an optional user edit.
    """
    record = queries.get_message(db, request.session_id)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")
    if record.status != "complete":
        raise HTTPException(status_code=409, detail="Message is not ready for approval.")

    variants = record.all_variants if isinstance(record.all_variants, list) else []
    selected = next(
        (variant for variant in variants if variant.get("label") == request.approved_label),
        None,
    )
    if selected is None:
        raise HTTPException(status_code=400, detail="Unknown message variant.")

    saved_message = (request.edited_message or selected.get("message") or "").strip()
    if not saved_message:
        raise HTTPException(status_code=400, detail="Approved message cannot be empty.")

    queries.approve_message(
        db,
        session_id=request.session_id,
        approved_label=request.approved_label,
        saved_message=saved_message,
    )
    return ApproveResponse(
        session_id=request.session_id,
        approved_label=request.approved_label,
        saved_message=saved_message,
        approved_at=datetime.now(timezone.utc),
    )


@router.post("/feedback", status_code=204)
async def submit_feedback(
    request: FeedbackRequest, db: Session = Depends(get_db)
):
    """Save feedback for a completed pipeline run."""
    record = queries.get_message(db, request.session_id)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")

    queries.save_feedback(
        db,
        session_id=request.session_id,
        user_id=record.user_id,
        rating=request.rating,
        thumbs_up=request.thumbs_up,
        issue_note=request.issue_note,
    )
    return Response(status_code=204)

# ============================================================================
# LIST MESSAGES
# ============================================================================

@router.get("/messages/{user_id}", response_model=List[MessageDetailResponse])
async def list_user_messages(
    user_id: str,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """
    Return the user's previous messages with pagination.
    """
    from urllib.parse import unquote

    sanitized_user_id = unquote(user_id).strip()

    if limit < 1:
        limit = 20
    if limit > 100:
        limit = 100
    if offset < 0:
        offset = 0

    records = queries.get_user_messages(db, sanitized_user_id)

    if not records:
        return []

    if isinstance(records, list):
        records = records[offset: offset + limit]

    return [_message_to_response(record) for record in records]