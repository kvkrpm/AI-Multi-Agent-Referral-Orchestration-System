"""
2_dashboard.py — User dashboard.

Shows all past messages for the logged-in user:
  - Match score, tone score, retry count per run
  - Approved message highlighted
  - Click to expand any run and see all variants + run summary
"""

import streamlit as st
import requests
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../"))

from frontend.components.message_draft     import render_message_drafts
from frontend.components.personalizer_card import render_personalizer_card
from frontend.components.utils             import api_url

st.set_page_config(page_title="My Messages — ConfidenceReach", page_icon="📊", layout="wide")

st.title("📊 My Messages")
st.caption("All your past outreach messages — approved variants highlighted.")

# ── User ID input ─────────────────────────────────────────────────────────────
user_id = st.text_input(
    "Your User ID",
    value=st.session_state.get("user_id", ""),
    placeholder="Enter the same user ID you used on the Generate page",
)

if not user_id:
    st.info("Enter your user ID above to load your past messages.")
    st.stop()

st.session_state["user_id"] = user_id

# ── Fetch messages ────────────────────────────────────────────────────────────
with st.spinner("Loading messages..."):
    try:
        resp = requests.get(
            api_url(f"/messages/{user_id}"),
            params={"limit": 20, "offset": 0},
            timeout=8,
        )
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot reach backend. Is it running on port 8000?")
        st.stop()

if resp.status_code != 200:
    st.error(f"Failed to load messages: {resp.status_code}")
    st.stop()

messages = resp.json()

if not messages:
    st.info("No messages yet. Generate your first one on the Generate page!")
    if st.button("Go to Generate →"):
        st.switch_page("pages/1_home.py")
    st.stop()

# ── Summary metrics ───────────────────────────────────────────────────────────
st.divider()
total     = len(messages)
approved  = sum(1 for m in messages if m.get("approved"))
avg_score = (
    sum(m["run_summary"]["tone_score"] for m in messages if m.get("run_summary"))
    / total if total else 0
)
avg_match = (
    sum(m["run_summary"]["match_score"] for m in messages if m.get("run_summary"))
    / total if total else 0
)

mcol1, mcol2, mcol3, mcol4 = st.columns(4)
mcol1.metric("Total Messages",  total)
mcol2.metric("Approved",        approved)
mcol3.metric("Avg Tone Score",  f"{avg_score:.1f}/10")
mcol4.metric("Avg Match Score", f"{avg_match:.0f}%")

st.divider()

# ── Message list ──────────────────────────────────────────────────────────────
for msg in messages:
    run_summary  = msg.get("run_summary") or {}
    session_id   = msg["session_id"]
    job_title    = run_summary.get("job_title", "Unknown Role")
    company      = run_summary.get("company_name", "Unknown Company")
    tone_score   = run_summary.get("tone_score", 0)
    match_score  = run_summary.get("match_score", 0)
    retry_count  = run_summary.get("retry_count", 0)
    is_approved  = msg.get("approved", False)
    approved_lbl = msg.get("approved_label", "")
    created_at   = msg.get("created_at", "")[:10]

    header = (
        f"{'✅ ' if is_approved else '📝 '}"
        f"**{job_title}** at **{company}**  "
        f"— 🎯 {tone_score}/10  📊 {match_score}%  "
        f"🔄 {retry_count} retries  📅 {created_at}"
    )

    with st.expander(header, expanded=False):
        # Show approved message prominently if exists
        if is_approved and msg.get("approved_message"):
            st.success(f"✅ Approved variant: **{approved_lbl}**")
            st.markdown("**Approved message:**")
            st.code(msg["approved_message"], language=None)
            st.divider()

        # Persona card
        if run_summary:
            render_personalizer_card(run_summary)
            st.divider()

        # All variants (read-only view — no approve buttons on dashboard)
        variants     = msg.get("all_variants", [])
        tone_reviews = msg.get("tone_reviews", [])

        if variants:
            render_message_drafts(
                session_id=session_id,
                variants=variants,
                tone_reviews=tone_reviews,
                best_variant_label=msg.get("final_variant_label", ""),
                tone_score=tone_score,
            )

        st.caption(f"Session ID: `{session_id}`")