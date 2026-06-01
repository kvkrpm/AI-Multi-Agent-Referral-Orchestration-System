"""
message_draft.py
Renders all 3 message variants with tone scores, edit capability,
copy button, and approve action.
"""

import streamlit as st
import requests
from frontend.components.utils import api_url


def _score_color(score: float) -> str:
    if score >= 8.0:
        return "🟢"
    elif score >= 6.5:
        return "🟡"
    return "🔴"


def _render_score_breakdown(review: dict) -> None:
    """Renders the 4-axis score breakdown for a variant."""
    scores = review.get("scores", {})
    axes = [
        ("authenticity", "Authentic"),
        ("specificity",  "Specific"),
        ("confidence",   "Confident"),
        ("cta_clarity",  "CTA Clarity"),
    ]
    cols = st.columns(4)
    for col, (key, label) in zip(cols, axes):
        val = scores.get(key, 0)
        col.metric(label, f"{val}/10")


def render_message_drafts(
    session_id: str,
    variants: list[dict],
    tone_reviews: list[dict],
    best_variant_label: str,
    tone_score: float,
) -> None:
    """
    Renders all message variants with scores and approval controls.

    Args:
        session_id:          Current pipeline session ID.
        variants:            List of {label, message, word_count} dicts.
        tone_reviews:        List of tone review dicts from A5.
        best_variant_label:  Label of the AI-recommended best variant.
        tone_score:          Overall best score from A5.
    """
    if not variants:
        st.warning("No message variants found.")
        return

    # Build review lookup
    review_map = {r["label"]: r for r in (tone_reviews or [])}

    st.markdown(
        f"### ✍️ Message Drafts  "
        f"{_score_color(tone_score)} Best score: **{tone_score}/10**"
    )
    st.caption(
        f"AI recommends: **{best_variant_label}** — "
        "edit any variant before approving."
    )

    tabs = st.tabs([
        f"{'⭐ ' if v['label'] == best_variant_label else ''}{v['label']} "
        f"({v.get('word_count', '?')} words)"
        for v in variants
    ])

    for tab, variant in zip(tabs, variants):
        label   = variant["label"]
        message = variant["message"]
        review  = review_map.get(label, {})

        with tab:
            # Score breakdown
            if review:
                overall = review.get("overall_score", 0)
                st.markdown(
                    f"**Overall: {_score_color(overall)} {overall}/10**"
                )
                _render_score_breakdown(review)

                issues    = review.get("issues", [])
                strengths = review.get("strengths", [])
                if strengths:
                    with st.expander("✅ What works"):
                        for s in strengths:
                            st.markdown(f"- {s}")
                if issues:
                    with st.expander("⚠️ Issues"):
                        for i in issues:
                            st.markdown(f"- {i}")

            st.divider()

            # Editable message
            edited_key = f"edited_{session_id}_{label}"
            edited = st.text_area(
                "Message (edit before approving):",
                value=message,
                height=200,
                key=edited_key,
            )

            col1, col2 = st.columns([1, 1])

            with col1:
                # Copy to clipboard via st.code
                if st.button(f"📋 Copy", key=f"copy_{session_id}_{label}"):
                    st.code(edited, language=None)
                    st.caption("Select all text above and copy.")

            with col2:
                if st.button(
                    f"✅ Approve this variant",
                    key=f"approve_{session_id}_{label}",
                    type="primary" if label == best_variant_label else "secondary",
                ):
                    _approve_variant(
                        session_id=session_id,
                        approved_label=label,
                        edited_message=edited if edited != message else None,
                    )


def _approve_variant(
    session_id: str,
    approved_label: str,
    edited_message: str | None,
) -> None:
    """POST /approve and show confirmation."""
    payload = {
        "session_id":    session_id,
        "approved_label": approved_label,
        "edited_message": edited_message,
    }
    try:
        resp = requests.post(api_url("/approve"), json=payload, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            st.success(
                f"✅ **{approved_label}** approved and saved! "
                f"View it in your dashboard."
            )
            st.balloons()
        else:
            st.error(f"Approval failed: {resp.status_code} — {resp.text}")
    except Exception as e:
        st.error(f"Could not reach backend: {e}")