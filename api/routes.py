"""
FastAPI route definitions for ConfidenceReach.

Endpoints:
    POST /generate          — kick off pipeline, returns full result
    GET  /message/{id}      — fetch a saved message by session_id
    GET  /status/{id}       — poll pipeline status (for streaming progress)
    POST /approve           — user approves + optionally edits a variant
    POST /feedback          — thumbs up/down + issue note
    GET  /messages/{user_id}— dashboard: list user's past messages
    GET  /health            — health check: Ollama + DB connectivity
"""

import uuid
import time
import httpx
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from graph.pipeline import app, run_pipeline, arun_pipeline
from api.schemas import (
    GenerateRequest, GenerateResponse,
    ApproveRequest, ApproveResponse,
    FeedbackRequest,
    MessageDetailResponse, MessageVariant,
    ToneReview, RunSummary,
    PipelineStatusResponse,
    HealthResponse, ErrorResponse,
)
from db.database import get_db
from db import queries
from graph.pipeline import run_pipeline
from graph.state import AgentState
from core.config import settings
import logging

logger = logging.getLogger(__name__)
router = APIRouter()
# Inside api/routes.py
from fastapi.responses import StreamingResponse


@router.post("/api/v1/run")
async def handle_pipeline(payload: dict):
    config = {"configurable": {"thread_id": payload["session_id"]}}

    async def event_generator():
        # Streams events out instantly as the agents think
        async for event in app.astream_events(payload["input_state"], config, version="v2"):
            if event["event"] == "on_chat_model_stream":
                yield event["data"]["chunk"].content

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _message_to_response(record) -> MessageDetailResponse:
    """Convert a DB Message ORM object to a MessageDetailResponse."""
    variants = [MessageVariant(**v) for v in (record.all_variants or [])]
    reviews  = [ToneReview(**r)  for r in (record.tone_reviews or [])]
    summary  = RunSummary(**(record.run_summary or {})) if record.run_summary else None

    return MessageDetailResponse(
        session_id=record.session_id,
        final_message=record.final_message or "",
        final_variant_label=record.final_variant_label or "",
        all_variants=variants,
        run_summary=summary,
        approved=record.approved or False,
        approved_label=record.approved_label,
        created_at=record.created_at,
    )


def _run_pipeline_task(session_id: str, initial_state: AgentState,
                       user_id: str, db_url: str) -> None:
    """
    Background task: runs the full LangGraph pipeline and saves result to DB.
    Uses its own DB session since BackgroundTasks run outside the request context.
    """
    from db.database import SessionLocal
    db = SessionLocal()
    start_ms = int(time.time() * 1000)

    try:
        queries.update_message_status(db, session_id, "running")
        final_state = run_pipeline(initial_state, session_id)
        queries.save_pipeline_result(db, session_id, final_state)

        elapsed_ms = int(time.time() * 1000) - start_ms
        run_summary = final_state.get("run_summary", {})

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
            f"Pipeline complete — session={session_id} "
            f"tone={final_state.get('tone_score')} elapsed={elapsed_ms}ms"
        )

    except Exception as e:
        logger.error(f"Pipeline failed — session={session_id} error={e}")
        queries.update_message_status(db, session_id, "error")
        record = queries.get_message(db, session_id)
        if record:
            record.error = str(e)
            db.commit()
    finally:
        db.close()


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/generate", response_model=GenerateResponse, status_code=202)
async def generate_message(
    request: GenerateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Kick off the 6-agent pipeline.
    Returns 202 Accepted immediately with a session_id.
    Poll GET /status/{session_id} for progress, or wait for the
    BackgroundTask to complete and then fetch GET /message/{session_id}.

    For the Streamlit frontend we run synchronously (blocking) since
    Streamlit manages its own async loop via st.status.
    """
    session_id = str(uuid.uuid4())

    queries.get_or_create_user(db, request.user_id)
    queries.create_message_record(
        db,
        session_id=session_id,
        user_id=request.user_id,
        job_url=request.job_url,
        linkedin_url=request.linkedin_url,
    )
    queries.update_user_resume(db, request.user_id, request.resume_text)

  #  initial_state: AgentState = {
     #   "user_id":      request.user_id,
     #   "session_id":   session_id,
      #  "job_url":      request.job_url,
     #   "linkedin_url": request.linkedin_url,
      #  "resume_text":  request.resume_text,
       # "retry_count":  0,
      #  "status":       "running",
    #}
    initial_state = {
        "job_url": str(request.job_url).strip(),
        "recruiter_url": str(getattr(request, "recruiter_url", getattr(request, "linkedin_url", ""))).strip(),
        "linkedin_url": str(getattr(request, "linkedin_url", getattr(request, "recruiter_url", ""))).strip(),
        "resume_text": str(request.resume_text).strip(),
        "user_id": str(request.user_id).strip()
    }

    background_tasks.add_task(
        _run_pipeline_task,
        session_id=session_id,
        initial_state=initial_state,
        user_id=request.user_id,
        db_url=settings.DB_PATH,
    )

    logger.info(f"Pipeline queued — session={session_id} user={request.user_id}")

    # Return a minimal accepted response — Streamlit polls /status
    return GenerateResponse(
        session_id=session_id,
        status="queued",
        final_message="",
        final_variant_label="",
        all_variants=[],
        tone_reviews=[],
        run_summary=RunSummary(
            job_title="", company_name="", recruiter_name="",
            match_score=0, top_strengths=[], persona_summary="",
            formality_level="", hook_angle="", tone_score=0.0,
            best_variant_label="", retry_count=0,
            variant_scores={}, craft_notes="",
        ),
        created_at=datetime.now(timezone.utc),
    )


@router.get("/status/{session_id}", response_model=PipelineStatusResponse)
async def get_pipeline_status(session_id: str, db: Session = Depends(get_db)):
    """Poll this endpoint to get live pipeline progress."""
    record = queries.get_message(db, session_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")

    return PipelineStatusResponse(
        session_id=session_id,
        status=record.status,
        current_node=record.current_node,
        completed_nodes=record.completed_nodes or [],
        error=record.error,
    )


@router.get("/message/{session_id}", response_model=MessageDetailResponse)
async def get_message(session_id: str, db: Session = Depends(get_db)):
    """Fetch a completed message and all its metadata by session_id."""
    record = queries.get_message(db, session_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    if record.status not in ("complete", "error"):
        raise HTTPException(
            status_code=202,
            detail=f"Pipeline still running — status: {record.status}"
        )
    return _message_to_response(record)


@router.post("/approve", response_model=ApproveResponse)
async def approve_message(request: ApproveRequest, db: Session = Depends(get_db)):
    """User approves a message variant (with optional edits) for saving."""
    record = queries.get_message(db, request.session_id)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")

    # Determine the message to save: edited version or the original variant
    saved_message = request.edited_message
    if not saved_message:
        variants = record.all_variants or []
        match = next((v for v in variants if v["label"] == request.approved_label), None)
        if not match:
            raise HTTPException(
                status_code=400,
                detail=f"Variant '{request.approved_label}' not found in this session."
            )
        saved_message = match["message"]

    updated = queries.approve_message(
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
async def submit_feedback(request: FeedbackRequest, db: Session = Depends(get_db)):
    """Submit thumbs up/down + optional issue note for a generated message."""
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


@router.get("/messages/{user_id}", response_model=list[MessageDetailResponse])
async def list_user_messages(
    user_id: str,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Dashboard endpoint — list all past messages for a user."""
    records = queries.get_user_messages(db, user_id, limit=limit, offset=offset)
    return [_message_to_response(r) for r in records if r.status == "complete"]


@router.get("/health", response_model=HealthResponse)
async def health_check(db: Session = Depends(get_db)):
    """Check Ollama connectivity and DB status."""
    # Check Ollama
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            ollama_ok = resp.status_code == 200
    except Exception:
        pass

    # Check DB
    db_ok = False
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    return HealthResponse(
        status="ok" if (ollama_ok and db_ok) else "degraded",
        ollama_connected=ollama_ok,
        db_connected=db_ok,
        version=settings.VERSION,
    )