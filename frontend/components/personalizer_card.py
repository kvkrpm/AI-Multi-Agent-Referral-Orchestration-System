"""
personalizer_card.py
Renders the A3 recruiter persona summary before showing message drafts.
Shows the user what the pipeline learned about the recruiter
and what tone/approach it chose — builds trust in the output.
"""

import streamlit as st


def render_personalizer_card(run_summary: dict) -> None:
    """
    Renders a recruiter persona card from run_summary fields.

    Args:
        run_summary: The run_summary dict from the pipeline final state.
    """
    recruiter_name  = run_summary.get("recruiter_name", "Recruiter")
    persona_summary = run_summary.get("persona_summary", "")
    formality       = run_summary.get("formality_level", "semi-formal")
    hook_angle      = run_summary.get("hook_angle", "")
    match_score     = run_summary.get("match_score", 0)
    top_strengths   = run_summary.get("top_strengths", [])
    job_title       = run_summary.get("job_title", "")
    company_name    = run_summary.get("company_name", "")

    with st.expander("🎨 Recruiter Persona & Match Analysis", expanded=True):
        col1, col2 = st.columns([2, 1])

        with col1:
            st.markdown(f"**Targeting:** {job_title} at {company_name}")
            if recruiter_name:
                st.markdown(f"**Recruiter:** {recruiter_name}")
            if persona_summary:
                st.info(f"💡 {persona_summary}")

            if hook_angle:
                st.markdown(f"**Hook angle used:** {hook_angle}")

        with col2:
            # Match score gauge
            score_color = (
                "green"  if match_score >= 70
                else "orange" if match_score >= 50
                else "red"
            )
            st.metric("Profile Match", f"{match_score}%")
            st.progress(match_score / 100)

            formality_badges = {
                "casual":      "🟢 Casual",
                "semi-formal": "🟡 Semi-formal",
                "formal":      "🔴 Formal",
            }
            st.markdown(
                f"**Tone:** {formality_badges.get(formality, formality)}"
            )

        if top_strengths:
            st.markdown("**Top strengths leading the message:**")
            for strength in top_strengths[:3]:
                st.markdown(f"- ✅ {strength}")