"""The notes site as a Streamlit component (which must be declared in an imported module)."""

import streamlit.components.v1 as components

from src.notes import NOTES_DIR

notes_frame = components.declare_component("course_notes", path=str(NOTES_DIR))
