"""R-13: the Home page, RevBot, the 2494 Cohort Operations Desk.

A learner sends a request and reads the reply with its sources and the path it took
through the graph. When the graph pauses before a simulated action, a trainer approves
or rejects it with a button.
"""

import json
import threading
import uuid

import streamlit as st

from src import config
from src.graph import build_graph, resume, sqlite_checkpointer, submit
from src.loader import show_loader
from src.path_graph import path_dot
from src.pii import mask_pii
from src.scenarios import SCENARIOS

OUTCOME_STYLE = {
    "answered": ("green", "answered"),
    "completed": ("green", "completed"),
    "rejected": ("orange", "rejected"),
    "refused": ("gray", "refused"),
    "needs_info": ("blue", "needs info"),
    "sent_to_person": ("violet", "sent to a person"),
    "failed_gracefully": ("red", "failed gracefully"),
}


@st.cache_resource
def get_graph():
    # SqliteSaver keeps each conversation's state between page reruns and restarts (R-12).
    return build_graph(sqlite_checkpointer())


def new_conversation():
    st.session_state.thread_id = f"ui-{uuid.uuid4().hex[:8]}"
    st.session_state.turns = []
    st.session_state.job = None
    st.session_state.stop = threading.Event()
    st.session_state.run_lock = threading.Lock()


if "thread_id" not in st.session_state:
    new_conversation()

graph = get_graph()


def run_safely(fn, *args):
    thread_id = st.session_state.thread_id
    try:
        # A stopped request finishes its current step in the background, so the next one waits for it.
        with st.session_state.run_lock:
            return fn(graph, thread_id, *args)
    except Exception as exc:  # the graph handles tool/model errors; this guards the page itself
        return {"final_response": f"Sorry, something went wrong ({type(exc).__name__}). Nothing was changed.",
                "outcome": "failed_gracefully", "paused": False, "visited_nodes": []}


# A click or message only queues a job. The next rerun draws the page with the request and
# the loader on it, and only then runs the graph (at the end of this file).
def send(text: str):
    st.session_state.turns.append({"user": mask_pii(text), "state": None})
    st.session_state.stop = threading.Event()  # a new one each time: the last request may still hold the old one
    st.session_state.job = (submit, text, st.session_state.stop)


def stop_request():
    st.session_state.stop.set()
    st.session_state.job = None


def decide(decision: str, note: str):
    st.session_state.turns[-1]["decision"] = decision
    st.session_state.job = (resume, decision, note)


# Controls are disabled while a job runs: a click would interrupt the script mid-request.
busy = st.session_state.job is not None
paused = bool(st.session_state.turns and (st.session_state.turns[-1]["state"] or {}).get("paused"))


# --- Sidebar ---------------------------------------------------------------------------
with st.sidebar:
    st.header("🎓 RevBot")
    st.caption("Curriculum Q&A and cohort requests, checked against policy, approved by a trainer.")
    st.button("New conversation", on_click=new_conversation, width="stretch", disabled=busy)
    st.caption(f"Conversation id: `{st.session_state.thread_id}`")
    st.divider()
    st.subheader("Try a scenario")
    for sc in SCENARIOS:
        if sc["id"] == "3b":
            continue
        first = sc["turns"][0]["message"]
        if st.button(f"{sc['id']}. {sc['name']}", key=f"sc-{sc['id']}", width="stretch", disabled=paused or busy):
            send(first)
            st.rerun()
    st.caption("Scenario 6 turn 2: “Got it - go ahead and submit that extension request for them.”")
    st.divider()
    st.subheader("Simulated actions log")
    if config.SIMULATED_ACTIONS_LOG.exists():
        entries = [json.loads(line) for line in config.SIMULATED_ACTIONS_LOG.read_text().splitlines()[-5:]]
        for e in reversed(entries):
            st.caption(f"`{e['action_id']}` {e['action_type']} · {e['learner_id']} · {e['target_id']} — [SIMULATED]")
    else:
        st.caption("Nothing recorded yet.")
    st.caption(f"Model: `{config.CHAT_MODEL_ID}` · Embeddings: `{config.EMBED_MODEL_ID}` · Region: `{config.AWS_REGION}`")


# --- Conversation ----------------------------------------------------------------------
st.title("RevBot")
st.subheader("2494 Cohort Operations Desk")
st.caption(
    "Ask about the course schedule and policies, or request an extension, QC retake or excused absence "
    "for a learner id (L-1001 … L-1012). Emails and phone numbers are masked before any model or log "
    "sees them. Every record change is **simulated**."
)


@st.dialog("The path this answer took", width="large")
def show_path(state: dict):
    paused = bool(state.get("paused"))
    st.caption("The highlighted boxes and arrows are the steps this request went through."
               + (" It is waiting for a trainer's decision." if paused else ""))
    st.graphviz_chart(path_dot(state["visited_nodes"], paused, st.context.theme.type or "light"), width="stretch",
                      alt="Workflow graph. Path: " + " → ".join(state["visited_nodes"]))


# The button that opens the path is drawn as a link, and the graph is scaled to fit the window.
st.html(
    """<style>
    [class*=st-key-path-] button { min-height: 0; padding: 0; }
    [class*=st-key-path-] button p { font-size: 0.875rem; text-decoration: underline; }
    [role=dialog] [data-testid=stGraphVizChart] svg { width: 100%; height: auto; max-height: calc(100vh - 260px); }
    </style>"""
)


def render_trace(state: dict, key: str):
    route = state.get("route") or "—"
    color, label = OUTCOME_STYLE.get(state.get("outcome"), ("gray", "paused for approval" if state.get("paused") else "—"))
    ops = route == "ops_request"
    st.markdown(f":blue-badge[route: {route}] :{color}-badge[outcome: {label}]"
                + (f" :gray-badge[learner: {state['learner_id']}]" if ops and state.get("learner_id") else "")
                + (f" :gray-badge[checkpoint: {state['target_checkpoint']}]" if ops and state.get("target_checkpoint") else ""))
    path = state.get("visited_nodes", [])
    if path:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            if st.button(":blue[Path:]", key=f"path-{key}", type="tertiary", disabled=busy, help="Show this path on the workflow graph"):
                show_path(state)
            st.caption(" → ".join(f"`{n}`" for n in path))
    if state.get("citations") or state.get("unverified_citations"):
        with st.expander("Sources", expanded=True):
            for c in state.get("citations", []):
                st.markdown(f"- [{c['line']}]({c['url']})" if c.get("url") else f"- {c['line']}")
            for bad in state.get("unverified_citations", []):
                st.markdown(f"- :red[⚠ `{bad}` was cited but never retrieved — flagged and not shown as a source]")
    if state.get("review_history"):
        with st.expander(f"Policy review ({len(state['review_history'])} draft(s), limit {config.MAX_RETRIES} retries)"):
            for h in state["review_history"]:
                verdict = "✅ approved" if h["approved"] else "❌ rejected"
                st.markdown(f"**Draft {h['draft_number']}** — decision `{h['decision']}` — {verdict}")
                for v in h["code_violations"]:
                    st.markdown(f"- code check: {v}")
                for v in h["model_violations"]:
                    st.markdown(f"- reviewer model: {v}")
    if state.get("retrieved_docs"):
        with st.expander("Retrieved chunks"):
            for d in state["retrieved_docs"]:
                st.markdown(f"**{d['chunk_id']}** · {d['doc_type']} · week {d['week']}")
                st.caption(d["text"][:400])
    if state.get("record_snapshot"):
        with st.expander("Records read by the tools"):
            st.json(state["record_snapshot"])


for i, turn in enumerate(st.session_state.turns):
    with st.chat_message("user"):
        st.markdown(turn["user"])
    state = turn["state"]
    is_last = i == len(st.session_state.turns) - 1
    if state is None:
        with st.chat_message("assistant"):
            if busy and is_last:
                show_loader("Working on your request…")
            else:
                st.warning("This request was stopped before it finished.")
        continue
    with st.chat_message("assistant"):
        if state.get("paused"):
            st.info("This request is eligible and is waiting for a trainer's decision.")
            st.markdown(state["interrupt"]["draft_response"])
        else:
            st.markdown(state.get("final_response") or "—")
        render_trace(state, str(i))

    if state.get("paused") and is_last and busy:
        show_loader("Applying the trainer's decision…")
    elif state.get("paused") and is_last:
        action = state["interrupt"]["action"]
        with st.container(border=True):
            st.subheader("🧑‍🏫 Trainer approval needed")
            st.markdown(
                f"The desk wants to run **`{action['action_type']}`** for **{action['learner_id']}** "
                f"on **{action['target_id']}** ({action['reason']}). This writes a **[SIMULATED]** entry "
                "to the local log only."
            )
            st.markdown("Policy checks (computed by code from the records):")
            st.table([{"clause": c["clause"], "passed": "✅" if c["passed"] else "❌", "record": c["detail"]}
                      for c in action["clause_results"]])
            note = st.text_input("Trainer note (optional)", key=f"note-{i}")
            col1, col2 = st.columns(2)
            if col1.button("✅ Approve", type="primary", width="stretch", key=f"approve-{i}"):
                decide("approve", note)
                st.rerun()
            if col2.button("❌ Reject", width="stretch", key=f"reject-{i}"):
                decide("reject", note)
                st.rerun()

prompt = st.chat_input(
    "Waiting for the trainer's decision above…" if paused else "Ask a question or make a request",
    disabled=paused or busy,
)
# While a request runs, a square stop button covers the send button. A trainer's decision has none:
# stopping halfway could leave the action recorded but the approval still showing.
if busy and st.session_state.job[0] is submit:
    st.html(
        """<style>
        [data-testid=stChatInputSubmitButton] { visibility: hidden; }
        /* The send button's box: 32px square, 17px from the right and 13px from the top of the input. */
        [data-testid=stBottomBlockContainer] > [data-testid=stVerticalBlock] { position: relative; }
        .st-key-stop-request { position: absolute; top: 13px; right: 17px; width: 32px; z-index: 1; }
        .st-key-stop-request button { width: 32px; height: 32px; min-height: 0; padding: 0; border: 0; }
        .st-key-stop-request button p { font-size: 0; }
        .st-key-stop-request button p::before {
            content: ""; display: block; width: 12px; height: 12px; border-radius: 2px; background: currentColor;
        }
        </style>"""
    )
    st.bottom.button("Stop", key="stop-request", type="primary", on_click=stop_request)
if prompt:
    send(prompt)
    st.rerun()

if busy:
    fn, *args = st.session_state.job
    st.session_state.job = None  # taken before running, so an interrupted run is never repeated
    st.session_state.turns[-1]["state"] = run_safely(fn, *args)
    st.rerun()
