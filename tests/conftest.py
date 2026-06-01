"""Pytest fixtures."""
import os
import pytest

os.environ.setdefault("LLM_MODE", "auto")


@pytest.fixture
def fake_user():
    from backend.llm.llm_router import UserContext
    return UserContext(user_id="test-user", plan="free")
