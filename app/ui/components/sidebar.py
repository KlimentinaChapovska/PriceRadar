"""Sidebar component — branding, navigation links, quick settings."""

from __future__ import annotations

import streamlit as st

from app.core.constants import APP_NAME, SUPERMARKET_DISPLAY_NAMES


def render_sidebar() -> None:
    """Render the full sidebar."""
    with st.sidebar:
        _logo()
        st.markdown('<div class="cp-divider"></div>', unsafe_allow_html=True)
        _navigation()
        st.markdown('<div class="cp-divider"></div>', unsafe_allow_html=True)
        _chain_filter()
        _footer()


def _logo() -> None:
    st.markdown(
        """
        <div style="text-align:center;padding:1rem 0 0.5rem;">
          <div style="font-size:2.2rem;">🛒</div>
          <div style="font-family:'Plus Jakarta Sans',sans-serif;
                      font-size:1.4rem;font-weight:800;
                      background:linear-gradient(135deg,#0EA5E9,#14B8A6);
                      -webkit-background-clip:text;-webkit-text-fill-color:transparent;
                      background-clip:text;">
            CartPilot
          </div>
          <div style="font-size:0.72rem;color:var(--color-text-muted);
                      letter-spacing:0.1em;text-transform:uppercase;margin-top:2px;">
            Έξυπνες Αγορές στην Ελλάδα
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _navigation() -> None:
    pages = {
        "🏠 Αρχική": "home",
        "🔍 Αναζήτηση": "search",
        "🛒 Καλάθι": "basket",
        "📊 Ιστορικό Τιμών": "history",
        "🗺️ Διαδρομές": "routes",
        "🔔 Ειδοποιήσεις": "notifications",
        "🤖 AI Συμβουλές": "ai",
        "⚙️ Ρυθμίσεις": "settings",
    }

    st.markdown(
        '<p style="font-size:0.7rem;font-weight:700;color:var(--color-text-muted);'
        'text-transform:uppercase;letter-spacing:0.1em;margin-bottom:0.5rem;">'
        "ΠΛΟΗΓΗΣΗ</p>",
        unsafe_allow_html=True,
    )

    current_page = st.session_state.get("current_page", "home")

    for label, page_key in pages.items():
        is_active = current_page == page_key
        btn_style = (
            "background:linear-gradient(135deg,#0EA5E9,#14B8A6);"
            "color:white;border-radius:10px;"
            if is_active
            else "background:transparent;color:var(--color-text-secondary);border-radius:10px;"
        )
        if st.button(
            label,
            key=f"nav_{page_key}",
            use_container_width=True,
        ):
            st.session_state["current_page"] = page_key
            st.rerun()


def _chain_filter() -> None:
    st.markdown(
        '<p style="font-size:0.7rem;font-weight:700;color:var(--color-text-muted);'
        'text-transform:uppercase;letter-spacing:0.1em;margin-bottom:0.5rem;">'
        "SUPERMARKET</p>",
        unsafe_allow_html=True,
    )
    options = list(SUPERMARKET_DISPLAY_NAMES.values())
    selected = st.multiselect(
        label="Supermarket",
        options=options,
        default=options,
        label_visibility="collapsed",
        key="sidebar_chain_filter",
    )
    st.session_state["active_chains"] = selected


def _footer() -> None:
    st.markdown(
        """
        <div style="position:absolute;bottom:1rem;left:0;right:0;
                    text-align:center;padding:0 1rem;">
          <div style="font-size:0.7rem;color:var(--color-text-muted);">
            CartPilot v0.1.0 · Made with ☀️ in Greece
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
