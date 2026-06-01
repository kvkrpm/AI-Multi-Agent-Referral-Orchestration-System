"""Async job queue using RQ (BullMQ-equivalent for Python)."""
from __future__ import annotations
from redis import Redis
from rq import Queue
from ..config import get_settings


def get_queue(name: str = "default") -> Queue:
    s = get_settings()
    return Queue(name, connection=Redis.from_url(s.redis_url))


def enqueue_pipeline(payload: dict) -> str:
    """Enqueue a full pipeline run as a background job."""
    q = get_queue("pipeline")
    job = q.enqueue("backend.workers.tasks.run_pipeline_job", payload)
    return job.id


def enqueue_scrape(url: str) -> str:
    q = get_queue("scrape")
    job = q.enqueue("backend.workers.linkedin_scraper.scrape_profile", url)
    return job.id
