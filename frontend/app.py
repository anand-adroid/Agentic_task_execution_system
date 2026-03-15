"""Streamlit frontend for the BMO Agent Tool."""

import os
from pathlib import Path

import streamlit as st
import requests

API_BASE = os.environ.get("API_BASE", "http://localhost:8000/api")

_FRONTEND_DIR = Path(__file__).resolve().parent
BMO_LOGO_PATH = _FRONTEND_DIR / "BMO_Logo_1200x627.jpg"

st.set_page_config(
    page_title="BMO Agent Tool",
    layout="wide",
)

# Custom CSS (dark bg trace steps so they look good in any theme)
st.markdown("""
<style>
    .step-container {
        border-left: 4px solid #4a90d9;
        background-color: #1a1a2e;
        color: #e0e0e0;
        padding: 12px 16px;
        margin: 6px 0;
        border-radius: 0 6px 6px 0;
        font-family: 'Courier New', Courier, monospace;
        font-size: 0.88em;
        line-height: 1.6;
    }
    .step-container.step-error {
        border-left-color: #e74c3c;
        background-color: #2d1f1f;
    }
    .step-container.step-success {
        border-left-color: #2ecc71;
        background-color: #1f2d1f;
    }
    .step-container.step-select {
        border-left-color: #f39c12;
        background-color: #2d2a1f;
    }
    .step-container.step-chain {
        border-left-color: #9b59b6;
        background-color: #251f2d;
    }
    .step-label {
        font-weight: bold;
        color: #82aaff;
    }
    .step-detail {
        color: #c8c8c8;
    }
    .tool-badge {
        display: inline-block;
        background-color: #4a90d9;
        color: white;
        padding: 3px 12px;
        border-radius: 12px;
        font-size: 0.85em;
        margin: 2px 4px 2px 0;
    }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def api_request(method: str, endpoint: str, **kwargs):
    """Call the backend API. Returns parsed JSON or None on error."""
    try:
        resp = getattr(requests, method)(f"{API_BASE}{endpoint}", timeout=10, **kwargs)
        resp.raise_for_status()
        return resp.json()
    except requests.ConnectionError:
        st.error(
            "**Cannot connect to the backend API.** "
            "Make sure the backend is running on port 8000.\n\n"
            "Start it with: `uvicorn backend.app:app --port 8000`"
        )
        return None
    except requests.Timeout:
        st.error("**Request timed out.** The backend may be overloaded.")
        return None
    except requests.HTTPError as e:
        if e.response.status_code == 422:
            detail = e.response.json().get("detail", [])
            if isinstance(detail, list) and detail:
                msg = detail[0].get("msg", str(detail))
            else:
                msg = str(detail)
            st.warning(f"**Validation error:** {msg}")
        elif e.response.status_code == 404:
            st.warning("**Not found.** The requested task does not exist.")
        else:
            st.error(f"**API error ({e.response.status_code}):** {e.response.text}")
        return None
    except Exception as e:
        st.error(f"**Unexpected error:** {e}")
        return None


def render_execution_steps(steps: list[dict]) -> None:
    """Render execution trace steps with colour-coded borders."""
    if not steps:
        st.info("No execution steps recorded.")
        return

    for step in steps:
        action = step.get("action", "")
        detail = step.get("detail", "")
        step_num = step.get("step", "?")

        css_class = "step-container"
        if "error" in action.lower():
            css_class += " step-error"
        elif "Returning result" in action:
            css_class += " step-success"
        elif "Selected tool" in action:
            css_class += " step-select"
        elif "Chaining" in action or "Multi-step" in action:
            css_class += " step-chain"

        st.markdown(
            f'<div class="{css_class}">'
            f'<span class="step-label">Step {step_num}: {action}</span><br>'
            f'<span class="step-detail">{detail}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )


def render_tools_used(tools: list[str]) -> None:
    if not tools:
        st.caption("No tools used")
        return
    badges = "".join(f'<span class="tool-badge">{t}</span>' for t in tools)
    st.markdown(badges, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    if BMO_LOGO_PATH.exists():
        st.image(str(BMO_LOGO_PATH), width=200)
    else:
        st.title("BMO Agent Tool")
    

    st.divider()

    st.subheader("Available Tools")
    tools_data = api_request("get", "/tools")
    if tools_data:
        for tool in tools_data:
            with st.expander(tool["name"]):
                st.write(tool["description"])

    st.divider()

    st.subheader("Task History")
    if st.button("Refresh", use_container_width=True):
        st.rerun()

    history = api_request("get", "/tasks?limit=20")
    if history:
        for item in history:
            status_icon = "[OK]" if item["success"] else "[FAIL]"
            task_preview = item["task"][:40] + ("..." if len(item["task"]) > 40 else "")
            if st.button(
                f"{status_icon} {task_preview}",
                key=f"hist_{item['id']}",
                use_container_width=True,
            ):
                st.session_state["selected_task_id"] = item["id"]
    elif history is not None:
        st.info("No tasks yet. Submit one to get started!")


# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------

st.title("Agentic task execution system")
st.markdown(
    "Enter a task below. The agent will analyze your request, select the "
    "right tool(s), execute them, and show you every reasoning step."
)

with st.form("task_form", clear_on_submit=True):
    task_input = st.text_input(
        "Task",
        placeholder='e.g. "Convert hello world to uppercase" or "Calculate 15 * 3 + 7"',
    )
    submitted = st.form_submit_button("Run Task", use_container_width=True)

st.markdown("**Try these examples:**")
examples = [
    "Convert hello world to uppercase",
    "Calculate 15 * 3 + 7",
    "What's the weather in Toronto?",
    "Calculate 3 + 5 then convert to uppercase",
    "Word count of The quick brown fox jumps over the lazy dog",
]
example_cols = st.columns(len(examples))
for i, example in enumerate(examples):
    with example_cols[i]:
        if st.button(example, key=f"ex_{i}", use_container_width=True):
            task_input = example
            submitted = True

# Process submitted task
if submitted and task_input:
    with st.spinner("Agent is processing..."):
        result = api_request("post", "/tasks", json={"task": task_input})
    if result:
        st.session_state["last_result"] = result
elif submitted and not task_input:
    st.warning("Please enter a task before submitting.")

# Load result from history click
if "selected_task_id" in st.session_state:
    task_id = st.session_state.pop("selected_task_id")
    result = api_request("get", f"/tasks/{task_id}")
    if result:
        st.session_state["last_result"] = result

# Display result
if "last_result" in st.session_state:
    result = st.session_state["last_result"]

    st.divider()

    if result["success"]:
        st.success(f"**Result:** {result['final_output']}")
    else:
        st.error(f"**Error:** {result.get('error', 'Unknown error')}")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("**Task:**")
        st.code(result["task"], language=None)
    with col2:
        st.markdown("**Tools Used:**")
        render_tools_used(result.get("tools_used", []))
    with col3:
        st.markdown("**Timestamp:**")
        st.caption(result.get("timestamp", "N/A"))

    steps = result.get("steps", [])
    step_count = len(steps)
    with st.expander(f"Execution Trace ({step_count} steps)", expanded=False):
        render_execution_steps(steps)
