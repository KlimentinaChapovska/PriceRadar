"""Home page — asymmetric editorial hero with working search."""

from __future__ import annotations

import streamlit as st

from app.i18n.translations import t


_POPULAR_EN = ["Milk", "Feta", "Pasta", "Olive oil", "Beer", "Yoghurt"]
_POPULAR_EL = ["Γάλα", "Φέτα", "Ζυμαρικά", "Ελαιόλαδο", "Μπύρα", "Γιαούρτι"]
_POPULAR_MK = ["Млеко", "Фета", "Тестенини", "Маслиново масло", "Пиво", "Јогурт"]

_CHAINS = [
    "Lidl", "AB Vassilopoulos", "Σκλαβενίτης",
    "My Market", "METRO", "Μασούτης", "Κρητικός",
]

# Editorial price labels — static decorative display, NOT database results
_PRICE_LABELS = [
    {"name": "FETA",     "price": "€1.29", "meta": "500 G · AB",    "cls": "pr-ep-item--blue"},
    {"name": "MILK",     "price": "€0.89", "meta": "1 L · LIDL",   "cls": "pr-ep-item--red"},
    {"name": "TOMATOES", "price": "€2.49", "meta": "1 KG · METRO", "cls": "pr-ep-item--yellow"},
    {"name": "BEER",     "price": "€0.79", "meta": "500 ML · MY",  "cls": "pr-ep-item--green"},
]


def _popular_terms() -> list[str]:
    lang = st.session_state.get("lang", "en")
    if lang == "el":
        return _POPULAR_EL
    if lang == "mk":
        return _POPULAR_MK
    return _POPULAR_EN


def render() -> None:
    left_col, right_col = st.columns([6, 4], gap="large")

    with left_col:
        # ── Editorial headline ─────────────────────────────────────────────────
        st.markdown(
            f"""
            <div class="pr-home-hero">
              <div class="pr-hero__eyebrow">{t("home.eyebrow")}</div>
              <h1 class="pr-home-title">
                {t("home.title_1")}<br>
                <em>{t("home.title_2")}</em>
              </h1>
              <p class="pr-home-desc">{t("home.desc")}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # ── Search input + button ──────────────────────────────────────────────
        col_input, col_btn = st.columns([8, 3])
        with col_input:
            query = st.text_input(
                label=t("nav.search"),
                placeholder=t("home.search_placeholder"),
                key="home_search_query",
                label_visibility="collapsed",
            )
        with col_btn:
            go = st.button(
                t("home.go_search"),
                key="home_go",
                use_container_width=True,
                type="primary",
            )

        if go or (query and st.session_state.get("_home_query_submitted") == query):
            if query:
                st.session_state["current_page"] = "search"
                st.session_state["search_query"] = query.strip()
                st.rerun()
            else:
                st.session_state["current_page"] = "search"
                st.rerun()

        # ── Popular search chips ───────────────────────────────────────────────
        st.markdown(
            f'<span class="pr-popular-label">{t("home.popular_label")}</span>',
            unsafe_allow_html=True,
        )
        terms = _popular_terms()
        st.markdown('<div class="pr-popular-wrap">', unsafe_allow_html=True)
        chip_cols = st.columns(len(terms))
        for col, term in zip(chip_cols, terms):
            with col:
                if st.button(term, key=f"home_chip_{term}"):
                    st.session_state["current_page"] = "search"
                    st.session_state["search_query"] = term
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        # ── Decorative editorial price labels ──────────────────────────────────
        # These are static display elements — not database results.
        items_html = "".join(
            f"""
            <div class="pr-ep-item {item["cls"]}">
              <div class="pr-ep-price">{item["price"]}</div>
              <div class="pr-ep-name">{item["name"]}</div>
              <div class="pr-ep-meta">{item["meta"]}</div>
            </div>
            """
            for item in _PRICE_LABELS
        )
        st.markdown(
            f'<div class="pr-ep-stack">{items_html}</div>',
            unsafe_allow_html=True,
        )

    # ── Chain strip ────────────────────────────────────────────────────────────
    chain_items = "".join(
        f'<span class="pr-chain-strip__item">{c}</span>' for c in _CHAINS
    )
    st.markdown(
        f"""
        <div class="pr-chain-strip">
          <span class="pr-chain-strip__label">{t("home.chains_label")}</span>
          {chain_items}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Data notice ────────────────────────────────────────────────────────────
    st.markdown(
        f"""
        <div class="cp-alert cp-alert--info">
          <code style="font-size:0.8rem;">{t("home.coming_soon")}</code>
        </div>
        """,
        unsafe_allow_html=True,
    )
