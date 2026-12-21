"""The Streamlit app: Home (the Cohort Operations Desk) and Notes (the course notes).

    streamlit run app.py
"""

import streamlit as st

st.set_page_config(page_title="2494 Cohort Operations Desk", page_icon="🎓", layout="wide")

# The top navigation sits on the left by default, with a fixed gap kept for the Stop button.
st.html(
    """<style>
    [data-testid=stTopNav] { justify-content: flex-end; flex: 1; max-width: none; }
    [data-testid=stTopNav] + div { width: auto; min-width: 0; flex: none; }
    </style>"""
)

page = st.navigation(
    [
        st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
        st.Page("views/notes.py", title="Notes", icon=":material/menu_book:"),
    ],
    position="top",
)
page.run()
