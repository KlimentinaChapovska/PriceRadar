"""Page router — maps session_state page keys to render functions."""

from __future__ import annotations

import streamlit as st

from app.i18n.translations import t


def route() -> None:
    page = st.session_state.get("current_page", "home")

    if page == "home":
        from app.ui.pages.home import render
        render()
    elif page == "search":
        from app.ui.pages.search import render as render_search
        render_search()
    elif page == "basket":
        from app.ui.pages.basket import render as render_basket
        render_basket()
    elif page == "routes":
        from app.ui.pages.routes import render as render_routes
        render_routes()
    elif page == "history":
        _placeholder(t("nav.history"), t("common.coming_soon"))
    elif page == "notifications":
        _placeholder(t("nav.notifications"), t("common.coming_soon"))
    elif page == "ai":
        _placeholder(t("nav.ai"), t("common.coming_soon"))
    elif page == "settings":
        _placeholder(t("nav.settings"), t("common.coming_soon"))
    else:
        _placeholder("404", f"Unknown page: {page!r}")


def _placeholder(title: str, message: str) -> None:
    st.markdown(
        f"""
        <div class="pr-placeholder">
          <div class="pr-placeholder__title">{title}</div>
          <div class="pr-placeholder__sub">{message}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
