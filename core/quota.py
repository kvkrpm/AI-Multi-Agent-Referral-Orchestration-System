from typing import Dict

PLAN_LIMITS: Dict[str, int] = {
    "free": 20,
    "pro": 500,
    "premium": 500
}


class QuotaStatus:
    def __init__(self, limit: int, current_usage: int):
        self.limit = limit
        self.current_usage = current_usage

    @property
    def exceeded(self) -> bool:
        """Returns True if current usage meets or exceeds the limit."""
        return self.current_usage >= self.limit

    @property
    def remaining(self) -> int:
        """Returns the difference between limit and current usage."""
        return max(0, self.limit - self.current_usage)


def check_quota(plan_type: str, current_usage: int = 0) -> QuotaStatus:
    """
    Checks the user's plan quota.
    Matches the test signature: check_quota(plan_type, current_usage)
    """
    if plan_type not in PLAN_LIMITS:
        plan_type = "free"

    limit = PLAN_LIMITS[plan_type]
    return QuotaStatus(limit=limit, current_usage=current_usage)
