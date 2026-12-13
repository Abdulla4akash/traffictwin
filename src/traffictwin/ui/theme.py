"""Shared local styles. Layout and inputs remain native Streamlit controls."""

from __future__ import annotations

from pathlib import Path

import streamlit as st


def apply_research_theme() -> None:
    """Include only the packaged stylesheet, without injecting user content."""

    st.html(Path(__file__).with_name("workspace.css"))
