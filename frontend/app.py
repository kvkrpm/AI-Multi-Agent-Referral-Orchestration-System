"""
ConfidenceReach — Streamlit entry point.

Run from project root:
    streamlit run frontend/app.py
"""

import streamlit as st

st.set_page_config(
    page_title="ConfidenceReach",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar nav ───────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎯 ConfidenceReach")
    st.caption("AI-powered job outreach for shy job seekers")
    st.divider()
    st.page_link("pages/1_home.py",      label="Generate Message", icon="✍️")
    st.page_link("pages/2_dashboard.py", label="My Messages",      icon="📊")
    st.divider()
    st.caption("Powered by LangGraph + Ollama")

# ── Landing content ───────────────────────────────────────────────────────────
st.title("🎯 ConfidenceReach")
st.subheader("Turn job applications into confident conversations.")

st.markdown("""
ConfidenceReach analyses a job posting and recruiter profile,
then crafts a personalised outreach message tailored to *that* recruiter —
their tone, their background, their communication style.

**How it works:**
""")

cols = st.columns(3)
with cols[0]:
    st.info("**1. Paste URLs**\nJob posting + recruiter LinkedIn profile")
with cols[1]:
    st.info("**2. Upload Resume**\nPlain text — the pipeline finds your best angle")
with cols[2]:
    st.info("**3. Get Messages**\n3 variants, scored + polished, ready to copy")

st.divider()
if st.button("Get Started →", type="primary", use_container_width=False):
    st.switch_page("pages/1_home.py")