from graph.state import AgentState

MAX_RETRIES = 3


def should_retry_or_deliver(state: AgentState) -> str:
    """
    Conditional edge after A5 ToneReviewer.

    Returns:
        "crafter"  -> loop back to A4 MessageCrafter for a retry
        "delivery" -> proceed to A6 DeliveryAgent (message passed or retries exhausted)

    Logic:
        - If tone score >= 7.0 (passes_threshold=True)  -> deliver
        - If retry_count >= MAX_RETRIES                  -> deliver anyway (best effort)
        - Otherwise                                       -> retry with feedback
    """
    passes = state.get("passes_threshold", False)
    retry_count = state.get("retry_count", 0)

    if passes:
        return "delivery"

    if retry_count >= MAX_RETRIES:
        # Force delivery — best variant so far will be used
        return "delivery"

    return "crafter"