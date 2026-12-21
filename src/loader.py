"""The animated logo both pages show while the model works."""

import base64

import streamlit as st

from src import config

LOADING_SVG = base64.b64encode((config.ROOT / "assets" / "loading.svg").read_bytes()).decode()


def show_loader(label: str):
    st.html(
        '<div role="status" style="display:flex;align-items:center;gap:0.75rem">'
        f'<img src="data:image/svg+xml;base64,{LOADING_SVG}" alt="" width="56" height="56">'
        f"<span>{label}</span></div>"
    )
