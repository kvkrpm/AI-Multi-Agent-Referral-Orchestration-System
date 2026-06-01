"""
SQLite checkpointer for LangGraph.
Persists graph state to a local SQLite file so interrupted pipeline runs
can be inspected or resumed. Uses LangGraph's built-in SqliteSaver.
"""

import sqlite3
from contextlib import contextmanager
import redis
from langgraph.checkpoint.redis import RedisSaver
#from langgraph.checkpoint.redis import RedisSaver
from core.config import settings
import logging

logger = logging.getLogger(__name__)


@contextmanager
def get_checkpointer():
    """
    Establishes an in-memory Redis checkpointer instead of local SQLite.
    Drastically minimizes state-saving latency down to sub-milliseconds.
    """
    # Connects to your running Redis instance
    return RedisSaver.from_conn_string("redis://localhost:6379")


def get_thread_config(thread_id: str = "default"):
    return {"configurable": {"thread_id": thread_id}}
