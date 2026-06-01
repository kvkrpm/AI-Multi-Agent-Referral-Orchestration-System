"""Tests for plan quotas."""
#from backend.core.quota import check_quota, PLAN_LIMITS
from core.quota import check_quota, PLAN_LIMITS

def test_free_plan_default_limit():
    s = check_quota("free", 0)
    assert s.limit == PLAN_LIMITS["free"]
    assert not s.exceeded


def test_quota_exceeded():
    s = check_quota("free", PLAN_LIMITS["free"])
    assert s.exceeded
    assert s.remaining == 0


def test_pro_plan_higher_limit():
    s = check_quota("pro", 100)
    assert s.limit == PLAN_LIMITS["pro"]
    assert s.remaining == PLAN_LIMITS["pro"] - 100


def test_unknown_plan_falls_back_to_free():
    s = check_quota("nonexistent", 0)
    assert s.limit == PLAN_LIMITS["free"]
