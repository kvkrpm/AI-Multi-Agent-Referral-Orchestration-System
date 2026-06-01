"""Shared frontend utilities."""

import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def api_url(path: str) -> str:
    """Build full API URL from a path like '/generate'."""
    return f"{BACKEND_URL}/api/v1{path}"