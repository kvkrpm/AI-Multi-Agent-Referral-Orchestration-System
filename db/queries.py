"""All DB queries in one place — no raw SQL scattered across routes."""

from sqlalchemy.orm import Session
from db.models import Message, Feedback, Usage, User
from datetime import datetime
import uuid


# ── Message queries ───────────────────────────────────────────────────────────

def create_message_record(db: Session, session_id: str, user_id: str,
                          job_url: str, linkedin_url: str | None) -> Message:
    record = Message(
        session_id=session_id,
        user_id=user_id,
        job_url=job_url,
        linkedin_url=linkedin_url,
        status="queued",
        completed_nodes=[],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_message_status(db: Session, session_id: str,
                          status: str, current_node: str | None = None,
                          completed_nodes: list | None = None) -> None:
    record = db.query(Message).filter(Message.session_id == session_id).first()
    if not record:
        return
    record.status = status
    if current_node is not None:
        record.current_node = current_node
    if completed_nodes is not None:
        record.completed_nodes = completed_nodes
    db.commit()


def save_pipeline_result(db: Session, session_id: str, final_state: dict) -> None:
    record = db.query(Message).filter(Message.session_id == session_id).first()
    if not record:
        return
    record.final_message       = final_state.get("final_message")
    record.final_variant_label = final_state.get("final_variant_label")
    record.all_variants        = final_state.get("all_variants")
    record.tone_reviews        = final_state.get("tone_reviews")
    record.run_summary         = final_state.get("run_summary")
    record.status              = final_state.get("status", "complete")
    record.current_node        = None
    db.commit()


def get_message(db: Session, session_id: str) -> Message | None:
    return db.query(Message).filter(Message.session_id == session_id).first()


def get_user_messages(db: Session, user_id: str,
                      limit: int = 20, offset: int = 0) -> list[Message]:
    return (
        db.query(Message)
        .filter(Message.user_id == user_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


def approve_message(db: Session, session_id: str,
                    approved_label: str, saved_message: str) -> Message | None:
    record = db.query(Message).filter(Message.session_id == session_id).first()
    if not record:
        return None
    record.approved         = True
    record.approved_label   = approved_label
    record.approved_message = saved_message
    db.commit()
    db.refresh(record)
    return record


# ── Feedback queries ──────────────────────────────────────────────────────────

def save_feedback(db: Session, session_id: str, user_id: str,
                  rating: int, thumbs_up: bool,
                  issue_note: str | None) -> Feedback:
    fb = Feedback(
        session_id=session_id,
        user_id=user_id,
        rating=rating,
        thumbs_up=thumbs_up,
        issue_note=issue_note,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb


# ── Usage queries ─────────────────────────────────────────────────────────────

def log_usage(db: Session, user_id: str, session_id: str,
              model_used: str, retry_count: int,
              tone_score: float | None, match_score: int | None,
              pipeline_ms: int | None) -> None:
    usage = Usage(
        user_id=user_id,
        session_id=session_id,
        model_used=model_used,
        retry_count=retry_count,
        tone_score=tone_score,
        match_score=match_score,
        pipeline_ms=pipeline_ms,
    )
    db.add(usage)
    db.commit()


# ── User queries ──────────────────────────────────────────────────────────────

def get_or_create_user(db: Session, user_id: str) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def update_user_resume(db: Session, user_id: str, resume_text: str) -> None:
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        user.resume_text = resume_text
        db.commit()