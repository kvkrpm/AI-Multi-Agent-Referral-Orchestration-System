from sqlalchemy import Column, String, Integer, Float, Boolean, Text, DateTime, JSON
from sqlalchemy.sql import func
from db.database import Base


class User(Base):
    __tablename__ = "users"

    id          = Column(String, primary_key=True)          # user_id from request
    email       = Column(String, unique=True, nullable=True)
    resume_text = Column(Text, nullable=True)               # cached last resume
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), onupdate=func.now())


class Message(Base):
    __tablename__ = "messages"

    session_id          = Column(String, primary_key=True)
    user_id             = Column(String, nullable=False, index=True)

    # Inputs
    job_url             = Column(String, nullable=False)
    linkedin_url        = Column(String, nullable=True)

    # Pipeline outputs
    final_message       = Column(Text, nullable=True)
    final_variant_label = Column(String, nullable=True)
    all_variants        = Column(JSON, nullable=True)       # list[{label, message, word_count}]
    tone_reviews        = Column(JSON, nullable=True)
    run_summary         = Column(JSON, nullable=True)

    # Status
    status              = Column(String, default="queued")  # queued | running | complete | error
    current_node        = Column(String, nullable=True)
    completed_nodes     = Column(JSON, default=list)
    error               = Column(Text, nullable=True)

    # Approval
    approved            = Column(Boolean, default=False)
    approved_label      = Column(String, nullable=True)
    generated_message = Column(Text, nullable=True)
    approved_message = Column(Text, nullable=True)
    #approved_message    = Column(Text, nullable=True)       # may differ if user edited

    created_at          = Column(DateTime(timezone=True), server_default=func.now())
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())


class Feedback(Base):
    __tablename__ = "feedback"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    session_id  = Column(String, nullable=False, index=True)
    user_id     = Column(String, nullable=False)
    rating      = Column(Integer, nullable=False)           # 1-5
    thumbs_up   = Column(Boolean, nullable=False)
    issue_note  = Column(Text, nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())


class Usage(Base):
    __tablename__ = "usage"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    user_id         = Column(String, nullable=False, index=True)
    session_id      = Column(String, nullable=False)
    model_used      = Column(String, nullable=False)
    retry_count     = Column(Integer, default=0)
    tone_score      = Column(Float, nullable=True)
    match_score     = Column(Integer, nullable=True)
    pipeline_ms     = Column(Integer, nullable=True)        # total wall-clock ms
    created_at      = Column(DateTime(timezone=True), server_default=func.now())