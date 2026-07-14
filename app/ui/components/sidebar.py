"""Sidebar — brand wordmark, language switcher, navigation."""

from __future__ import annotations

import streamlit as st

from app.i18n.translations import t


def render_sidebar() -> None:
    with st.sidebar:
        _wordmark()
        _lang_switcher()
        st.markdown('<div class="pr-nav-divider"></div>', unsafe_allow_html=True)
        _navigation()
        st.markdown('<div class="pr-nav-divider"></div>', unsafe_allow_html=True)
        _footer()


def _wordmark() -> None:
    st.markdown(
        """
        <div style="padding: 0.25rem 0 1.25rem;">
          <span class="pr-wordmark">PriceRadar</span>
          <span class="pr-tagline">Greece · Grocery Prices</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _lang_switcher() -> None:
    st.markdown(
        '<span class="pr-lang-section-label">Language</span>',
        unsafe_allow_html=True,
    )
    current = st.session_state.get("lang", "en")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("🇬🇧 EN", key="lang_en", use_container_width=True,
                     type="primary" if current == "en" else "secondary"):
            st.session_state["lang"] = "en"
            st.rerun()
    with c2:
        if st.button("🇲🇰 MK", key="lang_mk", use_container_width=True,
                     type="primary" if current == "mk" else "secondary"):
            st.session_state["lang"] = "mk"
            st.rerun()
    with c3:
        if st.button("🇬🇷 EL", key="lang_el", use_container_width=True,
                     type="primary" if current == "el" else "secondary"):
            st.session_state["lang"] = "el"
            st.rerun()


def _navigation() -> None:
    st.markdown(
        '<span class="pr-nav-section-label">Menu</span>',
        unsafe_allow_html=True,
    )
    current = st.session_state.get("current_page", "home")

    pages = [
        ("home",          t("nav.home")),
        ("search",        t("nav.search")),
        ("basket",        t("nav.basket")),
        ("routes",        t("nav.routes")),
        ("history",       t("nav.history")),
        ("notifications", t("nav.notifications")),
        ("ai",            t("nav.ai")),
        ("settings",      t("nav.settings")),
    ]

    for page_key, label in pages:
        if current == page_key:
            st.markdown(
                f'<span class="pr-nav-active">{label}</span>',
                unsafe_allow_html=True,
            )
        else:
            if st.button(label, key=f"nav_{page_key}", use_container_width=True):
                st.session_state["current_page"] = page_key
                st.rerun()


def _footer() -> None:
    st.markdown(
        '<div style="margin-top:auto;padding-top:1rem;">'
        '<span style="font-size:0.65rem;color:var(--c-muted);">PriceRadar v0.1</span>'
        "</div>",
        unsafe_allow_html=True,
    )
