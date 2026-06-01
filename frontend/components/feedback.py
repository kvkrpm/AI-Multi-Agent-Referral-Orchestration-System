"""
feedback.py
Thumbs up/down + star rating + optional issue note.
Submits to POST /api/v1/feedback.
"""

import streamlit as st
import requests
from frontend.components.utils import api_url


def render_feedback(session_id: str, user_id: str) -> None:
    """
    Renders a compact feedback widget below the message drafts.

    Args:
        session_id: Current pipeline session ID.
        user_id:    Current user ID.
    """
    submitted_key = f"feedback_submitted_{session_id}"
    if st.session_state.get(submitted_key):
        st.success("Thanks for your feedback! 🙏")
        return

    with st.expander("💬 Rate this output", expanded=False):
        col1, col2 = st.columns([1, 2])

        with col1:
            thumbs = st.radio(
                "Was this helpful?",
                options=["👍 Yes", "👎 No"],
                horizontal=True,
                key=f"thumbs_{session_id}",
            )
            rating = st.slider(
                "Quality (1-5)",
                min_value=1, max_value=5, value=4,
                key=f"rating_{session_id}",
            )

        with col2:
            issue_note = st.text_area(
                "Any issues? (optional)",
                placeholder="e.g. tone was too formal, wrong company name...",
                height=80,
                key=f"issue_{session_id}",
            )

        if st.button("Submit feedback", key=f"submit_fb_{session_id}"):
            payload = {
                "session_id": session_id,
                "rating":     rating,
                "thumbs_up":  thumbs.startswith("👍"),
                "issue_note": issue_note or None,
            }
            try:
                resp = requests.post(api_url("/feedback"), json=payload, timeout=5)
                if resp.status_code == 204:
                    st.session_state[submitted_key] = True
                    st.rerun()
                else:
                    st.error(f"Feedback failed: {resp.status_code}")
            except Exception as e:
                st.error(f"Could not reach backend: {e}")