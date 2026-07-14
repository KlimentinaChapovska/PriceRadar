"""PriceRadar — Streamlit application entry point.

Run with:
    streamlit run app/main.py
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from app.core.config import get_settings
from app.db.session import create_all_tables, health_check
from app.logging import setup_logging

# ── Bootstrap ─────────────────────────────────────────────────────────────────
settings = get_settings()
setup_logging(
    log_dir=settings.log_dir,
    log_level=settings.log_level,
    rotation=settings.log_rotation,
    retention=settings.log_retention,
)

# Ensure DB tables exist on first run
create_all_tables()


# ── Page Config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="PriceRadar — Grocery Prices Greece",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": None,
        "Report a Bug": None,
        "About": "**PriceRadar** — Compare grocery prices across Greece.",
    },
)


# ── Inject Custom CSS ─────────────────────────────────────────────────────────
_css_path = Path(__file__).parent / "ui" / "styles" / "theme.css"
if _css_path.exists():
    st.markdown(f"<style>{_css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


# ── Session State Defaults ────────────────────────────────────────────────────
if "lang" not in st.session_state:
    st.session_state["lang"] = "en"
if "current_page" not in st.session_state:
    st.session_state["current_page"] = "home"
if "active_chains" not in st.session_state:
    st.session_state["active_chains"] = []
if "basket_items" not in st.session_state:
    st.session_state["basket_items"] = []


# ── Layout ────────────────────────────────────────────────────────────────────
from app.ui.components.topnav import render_topnav  # noqa: E402
from app.ui.navigation import route                  # noqa: E402

render_topnav()

# DB health warning (only in dev)
if settings.is_development and not health_check():
    st.error("Database connection failed. Check your settings.")

route()
