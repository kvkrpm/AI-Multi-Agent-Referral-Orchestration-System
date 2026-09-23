"""
1_home.py — Generate Message page.

Flow:
  1. User fills in job URL, LinkedIn URL (optional), resume text, user ID
  2. POST /generate → gets session_id back immediately (202)
  3. agent_progress polls /status every 2s and renders live node updates
  4. On complete: fetch /message/{session_id}, render personalizer_card + message_draft
  5. User edits, approves, and submits feedback
"""

import time
import streamlit as st
import requests
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../"))

from frontend.components.agent_progress    import render_agent_progress
from frontend.components.personalizer_card import render_personalizer_card
from frontend.components.message_draft     import render_message_drafts
from frontend.components.feedback          import render_feedback
from frontend.components.utils             import api_url

st.set_page_config(page_title="Generate Message — ConfidenceReach", page_icon="✍️", layout="wide")

# ── Page header ───────────────────────────────────────────────────────────────
st.title("✍️ Generate Outreach Message")
st.caption("Paste the job URL and recruiter profile. The pipeline does the rest.")

# ── Session state init ────────────────────────────────────────────────────────
for key in ("session_id", "result", "pipeline_done"):
    if key not in st.session_state:
        st.session_state[key] = None

# ── Input form ────────────────────────────────────────────────────────────────
with st.form("generate_form", clear_on_submit=False):
    col1, col2 = st.columns(2)

    with col1:
        job_url = st.text_input(
            "🔗 Job Posting URL *",
            placeholder="https://www.linkedin.com/jobs/view/...",
        )
        linkedin_url = st.text_input(
            "👤 Recruiter LinkedIn URL (optional)",
            placeholder="https://www.linkedin.com/in/recruiter-name",
        )

    with col2:
        user_id = st.text_input(
            "🪪 Your User ID *",
            value=st.session_state.get("user_id", ""),
            placeholder="e.g. your email or a unique handle",
        )

    resume_text = st.text_area(
        "📄 Your Resume (plain text) *",
        height=220,
        placeholder="Paste your resume here — skills, experience, projects...",
    )

    submitted = st.form_submit_button("🚀 Generate Message", type="primary", use_container_width=True)

# ── Handle form submission ────────────────────────────────────────────────────
if submitted:
    errors = []
    if not job_url.strip():
        errors.append("Job URL is required.")
    if not user_id.strip():
        errors.append("User ID is required.")
    if len(resume_text.strip()) < 100:
        errors.append("Resume must be at least 100 characters.")

    if errors:
        for e in errors:
            st.error(e)
        st.stop()

    st.session_state["user_id"]       = user_id
    st.session_state["pipeline_done"] = False
    st.session_state["result"]        = None

    # Construct the correct type-safe data payload matching FastAPI schemas
    # ── CRITICAL FIX: Flatten the layout to match the backend API expectancies exactly ──
    # ── FIXED VISUAL PAYLOAD MAP ──
    # ── FIXED INTERACTION PAYLOAD MAP ──
    # Passes both variations to guarantee the backend schema never drops it
    request_payload = {
        "user_id": str(user_id).strip(),
        "job_url": str(job_url).strip(),
        "recruiter_url": str(linkedin_url).strip() if linkedin_url else "",
        "linkedin_url": str(linkedin_url).strip() if linkedin_url else "",
        "resume_text": str(resume_text).strip()
    }


    # POST /generate
    with st.spinner("Queuing pipeline..."):
        try:
            resp = requests.post(
                api_url("/generate"),
                json=request_payload,
                timeout=30,
            )

        except requests.exceptions.ConnectionError:
            st.error("❌ Cannot reach backend. Is it running on port 8000?")
            st.stop()

    if resp.status_code not in (200, 202):
        st.error(f"Backend error: {resp.status_code} — {resp.text}")
        st.stop()

    data = resp.json()
    st.session_state["session_id"] = data["session_id"]

# ── Pipeline progress + result ────────────────────────────────────────────────
if st.session_state["session_id"] and not st.session_state["pipeline_done"]:
    session_id = st.session_state["session_id"]

    st.divider()
    final_status = render_agent_progress(session_id)

    if final_status == "complete":
        # Fetch the full result
        #result_resp = requests.get(api_url(f"/message/{session_id}"), timeout=10)
        #result_resp = requests.get(f"http://localhost:8000/message/{session_id}", timeout=10)
        result_resp = requests.get(api_url(f"/message/{session_id}"), timeout=10)
        if result_resp.status_code == 200:
            st.session_state["result"]        = result_resp.json()
            st.session_state["pipeline_done"] = True
            st.rerun()
        else:
            st.error(f"Could not fetch result: {result_resp.status_code}")

# ── Render results ────────────────────────────────────────────────────────────
if st.session_state.get("pipeline_done") and st.session_state.get("result"):
    result     = st.session_state["result"]
    session_id = st.session_state["session_id"]
    run_summary = result.get("run_summary", {})

    st.divider()

    # A3 Personalizer card — shows what the pipeline learned about the recruiter
    render_personalizer_card(run_summary)

    st.divider()

    # Message drafts — tabs per variant, editable, approve button per variant
    render_message_drafts(
        session_id=session_id,
        variants=result.get("all_variants", []),
        tone_reviews=result.get("tone_reviews", []),
        best_variant_label=result.get("final_variant_label", ""),
        tone_score=run_summary.get("tone_score", 0),
    )

    st.divider()

    # Feedback
    render_feedback(session_id=session_id, user_id=st.session_state.get("user_id", ""))

    # Start over
    st.divider()
    if st.button("🔄 Generate another message"):
        for key in ("session_id", "result", "pipeline_done"):
            st.session_state[key] = None
        st.rerun()
