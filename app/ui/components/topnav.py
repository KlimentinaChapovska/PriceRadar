"""Top navigation bar — brand, page nav, language switcher.

Replaces the sidebar as the primary navigation surface.
Rendered before page content in main.py.
"""
from __future__ import annotations

import streamlit as st

from app.i18n.translations import t


_PAGES = [
    ("search", "nav.search"),
    ("basket", "nav.basket"),
    ("routes", "nav.routes"),
]

_LANGS = [("en", "🇬🇧"), ("mk", "🇲🇰"), ("el", "🇬🇷")]


def render_topnav() -> None:
    current = st.session_state.get("current_page", "home")
    lang = st.session_state.get("lang", "en")

    logo_col, _, s_col, b_col, r_col, __, en_col, mk_col, el_col = st.columns(
        [3, 1, 2, 2, 2, 2, 1, 1, 1]
    )

    with logo_col:
        if st.button("PriceRadar", key="tn_logo"):
            st.session_state["current_page"] = "home"
            st.rerun()

    for page_key, label_key, col in [
        ("search", "nav.search", s_col),
        ("basket", "nav.basket", b_col),
        ("routes", "nav.routes", r_col),
    ]:
        with col:
            label = t(label_key)
            if current == page_key:
                st.markdown(
                    f'<span class="pr-tn-active">{label}</span>',
                    unsafe_allow_html=True,
                )
            else:
                if st.button(label, key=f"tn_{page_key}"):
                    st.session_state["current_page"] = page_key
                    st.rerun()

    for lcode, flag, col in [
        ("en", "🇬🇧", en_col),
        ("mk", "🇲🇰", mk_col),
        ("el", "🇬🇷", el_col),
    ]:
        with col:
            btn_type = "primary" if lang == lcode else "secondary"
            if st.button(flag, key=f"tn_lang_{lcode}", type=btn_type):
                st.session_state["lang"] = lcode
                st.rerun()

    st.markdown('<hr class="pr-tn-rule">', unsafe_allow_html=True)
