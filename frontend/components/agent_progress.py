"""
agent_progress.py
Renders a live pipeline progress UI using st.status.
Polls GET /api/v1/status/{session_id} every 2 seconds until complete or error.
"""

import time
import streamlit as st
import requests
from frontend.components.utils import api_url

NODE_LABELS = {
    "research":         ("🔍", "Researching job + recruiter..."),
    "profile_analyzer": ("📊", "Analysing your profile match..."),
    "personalizer":     ("🎨", "Building recruiter persona..."),
    "message_crafter":  ("✍️", "Crafting message variants..."),
    "tone_reviewer":    ("🎯", "Reviewing tone + scoring..."),
    "delivery":         ("📤", "Polishing final message..."),
}

ALL_NODES = list(NODE_LABELS.keys())
POLL_INTERVAL = 2  # seconds


def render_agent_progress(session_id: str) -> dict | None:
    """
    Polls the pipeline status and renders a live progress UI.
    Blocks until the pipeline is complete or errors out.

    Returns the final state dict on success, None on error.
    """
    st.markdown("#### ⚙️ Pipeline running...")

    node_placeholders = {}
    with st.container():
        for node in ALL_NODES:
            icon, label = NODE_LABELS[node]
            node_placeholders[node] = st.empty()
            node_placeholders[node].markdown(f"⬜ {icon} {label}")

    progress_bar = st.progress(0)
    status_text  = st.empty()

    completed = []
    final_status = None

    while True:
        try:
            resp = requests.get(
                api_url(f"/status/{session_id}"),
                timeout=5,
            )
            if resp.status_code != 200:
                st.error(f"Status check failed: {resp.status_code}")
                return None

            data = resp.json()
            status       = data.get("status", "running")
            current_node = data.get("current_node")
            completed    = data.get("completed_nodes", [])
            error        = data.get("error")

            # Update node icons
            for node in ALL_NODES:
                icon, label = NODE_LABELS[node]
                if node in completed:
                    node_placeholders[node].markdown(f"✅ {icon} {label}")
                elif node == current_node:
                    node_placeholders[node].markdown(f"🔄 {icon} **{label}**")
                else:
                    node_placeholders[node].markdown(f"⬜ {icon} {label}")

            # Update progress bar
            pct = len(completed) / len(ALL_NODES)
            progress_bar.progress(pct)
            status_text.caption(f"Status: {status}")

            if status == "complete":
                progress_bar.progress(1.0)
                for node in ALL_NODES:
                    icon, label = NODE_LABELS[node]
                    node_placeholders[node].markdown(f"✅ {icon} {label}")
                status_text.caption("✅ Pipeline complete!")
                final_status = "complete"
                break

            if status == "error":
                status_text.caption(f"❌ Pipeline error: {error}")
                st.error(f"Pipeline failed: {error}")
                final_status = "error"
                break

        except requests.exceptions.ConnectionError:
            st.warning("Backend unreachable — retrying...")

        time.sleep(POLL_INTERVAL)

    return final_status