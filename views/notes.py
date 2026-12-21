"""The Notes page: the course notes site, with questions about highlighted text."""

import html

import streamlit as st

from src.loader import show_loader
from src.notes import ask_notes
from src.notes_frame import notes_frame
from src.pii import mask_pii

st.html(
    """<style>
    /* The gap on the left keeps a drag from the start of a line off the sidebar's resize handle. */
    .stMainBlockContainer { padding: 3.75rem 0 0 0.75rem; }
    .stMainBlockContainer iframe { height: calc(100vh - 3.75rem); display: block; }
    .stMain { overflow: hidden; }
    </style>"""
)

if "notes_asked" not in st.session_state:
    st.session_state.notes_asked = []  # newest first
    st.session_state.notes_last_id = None
asked = st.session_state.notes_asked

busy = bool(asked) and asked[0]["result"] is None and not asked[0]["started"]
ask = notes_frame(busy=busy, key="notes", default=None)
# The frame keeps reporting its last question on every rerun; the id says whether it is new.
if ask and ask["id"] != st.session_state.notes_last_id:
    st.session_state.notes_last_id = ask["id"]
    asked.insert(0, {"page": ask["page"], "highlight": mask_pii(ask["highlight"]),
                     "question": mask_pii(ask["question"]), "result": None, "started": False})
    st.rerun()

with st.sidebar:
    st.header("Ask about the notes")
    if not asked:
        st.markdown("Highlight any text in the notes, then type a question about it. The answer appears here.")
        st.caption("Answers come from the page you are reading, or from the other daily notes if it doesn't cover the question.")
    for item in asked:
        with st.container(border=True):
            quote = item["highlight"][:240] + ("…" if len(item["highlight"]) > 240 else "")
            st.html(f'<blockquote style="margin:0;padding-left:0.6rem;border-left:3px solid #f36a28;'
                    f'font-size:0.85rem;opacity:0.75">{html.escape(quote)}</blockquote>')
            st.markdown(f"**{item['question']}**")
            if item["result"]:
                st.markdown(item["result"]["answer"])
                if item["result"]["from_other_pages"]:
                    st.caption("This page doesn't cover that, so the answer comes from other notes.")
                for source in item["result"]["sources"]:
                    st.caption(f"Source: [{source['title']}]({source['url']})")
            elif item["started"]:
                st.warning("This question was interrupted. Please ask it again.")
            else:
                show_loader("Reading the page…")

if busy:
    asked[0]["started"] = True  # set before running, so an interrupted question is never repeated
    asked[0]["result"] = ask_notes(asked[0]["page"], asked[0]["highlight"], asked[0]["question"])
    st.rerun()
