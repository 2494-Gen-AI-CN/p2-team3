"""The Streamlit app: Home (RevBot, the 2494 Cohort Operations Desk) and Notes (the course notes).

    streamlit run app.py
"""

import streamlit as st

st.set_page_config(page_title="RevBot | 2494 Cohort Operations Desk", page_icon="🎓", layout="wide")

# The top navigation sits on the left by default, with a fixed gap kept for the Stop button.
# That button and its running icon are hidden: the pages show their own loader, and Home its own
# stop button. The same widget's connection status stays visible.
st.html(
    """<style>
    [data-testid=stTopNav] { justify-content: flex-end; flex: 1; max-width: none; }
    [data-testid=stTopNav] + div { width: auto; min-width: 0; flex: none; }
    [data-testid=stStatusWidget]:has([data-testid=stStatusWidgetRunningIcon]) { display: none; }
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
