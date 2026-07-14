"""Search page — editorial product list and price comparison.

States (st.session_state):
  search_query                str       — current search text
  search_selected_master_id   int|None  — product selected for comparison
  search_selected_master_name str|None  — its display name
"""

from __future__ import annotations

from datetime import datetime, timezone

import streamlit as st

from app.db.session import get_session
from app.i18n.translations import t
from app.services.basket import BasketService
from app.services.search import SearchResult, SearchService, PriceRow
from app.utils.helpers import format_price, format_discount, truncate


# ── Chain visual identity ──────────────────────────────────────────────────────

_CHAIN_THEME: dict[str, dict[str, str]] = {
    "ab":               {"bg": "#FEE2E2", "fg": "#991B1B", "label": "AB"},
    "ab_vassilopoulos": {"bg": "#FEE2E2", "fg": "#991B1B", "label": "AB"},
    "lidl":             {"bg": "#DBEAFE", "fg": "#1E40AF", "label": "Lidl"},
    "sklavenitis":      {"bg": "#FFEDD5", "fg": "#9A3412", "label": "Σκλαβ."},
    "my_market":        {"bg": "#DCFCE7", "fg": "#166534", "label": "My Market"},
    "mymarket":         {"bg": "#DCFCE7", "fg": "#166534", "label": "My Market"},
    "metro":            {"bg": "#F1F5F9", "fg": "#334155", "label": "METRO"},
    "masoutis":         {"bg": "#EFF6FF", "fg": "#1D4ED8", "label": "Μασούτης"},
    "kritikos":         {"bg": "#F5F3FF", "fg": "#6D28D9", "label": "Κρητικός"},
}
_DEFAULT_CHAIN_THEME = {"bg": "#F0EDE8", "fg": "#5A5652", "label": "—"}


def _chain_badge_html(slug: str, name: str) -> str:
    th = _CHAIN_THEME.get(slug, _DEFAULT_CHAIN_THEME)
    label = th["label"] if th["label"] != "—" else (name or slug.upper())
    return (
        f'<span class="cp-chain-badge" '
        f'style="background:{th["bg"]};color:{th["fg"]};">'
        f"{label}</span>"
    )


# ── Time helper ────────────────────────────────────────────────────────────────

def _relative_time(dt: datetime | None) -> str:
    if dt is None:
        return "—"
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    days = (now - dt).days
    if days == 0:
        return t("today")
    if days == 1:
        return t("yesterday")
    return t("days_ago", n=days)


# ── Page sections ──────────────────────────────────────────────────────────────

def _render_search_header() -> str:
    """Render editorial header and search input; return the trimmed query."""
    st.markdown(
        f"""
        <div class="cp-search-hero">
          <div class="cp-search-hero__title">{t("search.title")}</div>
          <div class="cp-search-hero__sub">{t("search.subtitle")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_input, col_clear = st.columns([11, 1])
    with col_input:
        query = st.text_input(
            label=t("search.title"),
            placeholder=t("search.placeholder"),
            key="search_query",
            label_visibility="collapsed",
        )
    with col_clear:
        if st.button("×", key="search_clear", help=t("search.clear")):
            st.session_state["search_query"] = ""
            st.session_state.pop("search_selected_master_id", None)
            st.session_state.pop("search_selected_master_name", None)
            st.rerun()

    return (query or "").strip()


def _render_empty_state() -> None:
    """Show popular searches when no query is typed."""
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        f'<span class="cp-search-hint">{t("search.popular")}</span>',
        unsafe_allow_html=True,
    )

    popular = SearchService.__new__(SearchService).get_popular_searches()
    st.markdown('<div class="pr-popular-wrap">', unsafe_allow_html=True)
    cols = st.columns(min(len(popular), 8))
    for col, term in zip(cols, popular):
        with col:
            if st.button(term, key=f"pop_{term}"):
                st.session_state["search_query"] = term
                st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="cp-alert cp-alert--info" style="max-width:600px;">
          <strong>{t("search.empty_hint")}</strong><br>
          <span style="font-size:0.82rem;color:var(--c-mid);">{t("search.no_prices_hint")}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_no_results(query: str) -> None:
    st.markdown(
        f"""
        <div style="padding:4rem 0;">
          <div style="font-family:var(--font-serif);font-size:1.4rem;
                      font-weight:600;color:var(--c-dark);margin-bottom:0.5rem;">
            {t("search.no_results_for")} &ldquo;{query}&rdquo;
          </div>
          <p style="color:var(--c-mid);font-size:0.9rem;line-height:1.6;">
            {t("search.no_results_hint")}
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_results_list(query: str) -> None:
    """Editorial list of matching products — one product per row."""
    with get_session() as session:
        service = SearchService(session)
        results = service.search(query, limit=30)

    if not results:
        _render_no_results(query)
        return

    lang = st.session_state.get("lang", "en")
    count_word = t("search.chains_found") if lang != "el" else "αλυσίδες"

    st.markdown(
        f'<p class="cp-search-count">'
        f'<strong>{len(results)}</strong> {t("search.results_for")} '
        f'&ldquo;{query}&rdquo;</p>',
        unsafe_allow_html=True,
    )

    for result in results:
        _render_result_row(result, count_word)


def _render_result_row(result: SearchResult, count_word: str) -> None:
    """Single product row in editorial list style."""
    m = result.master
    name_display = truncate(m.name, 70)
    package = (
        f"{m.package_size:g} {m.package_unit}"
        if m.package_size and m.package_unit
        else ""
    )
    meta_parts = [p for p in [m.brand, package] if p]
    meta_str = " · ".join(meta_parts) if meta_parts else ""

    if result.price_count:
        count_label = (
            f"{result.price_count} "
            f"{t('search.store_singular') if result.price_count == 1 else count_word}"
        )
        btn_label = t("search.compare")
    else:
        count_label = t("search.no_prices")
        btn_label = t("search.details")

    col_main, col_btn = st.columns([7, 2])

    with col_main:
        st.markdown(
            f"""
            <div class="pr-result-row">
              <div class="pr-result-row__main">
                <div class="pr-result-row__name">{name_display}</div>
                <div class="pr-result-row__meta">{meta_str}</div>
              </div>
              <div class="pr-result-row__side">
                <span class="pr-result-row__count">{count_label}</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_btn:
        st.markdown("<div style='padding-top:12px;'>", unsafe_allow_html=True)
        if st.button(btn_label, key=f"sel_{m.id}", use_container_width=True):
            st.session_state["search_selected_master_id"] = m.id
            st.session_state["search_selected_master_name"] = m.name
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def _render_add_to_basket(master_id: int, master_name: str) -> None:
    """Show basket selector and add-to-basket CTA after the price comparison."""
    st.markdown(
        '<div class="pr-add-basket-section">'
        f'<span class="pr-add-basket-label">{t("search.add_to_basket")}</span>',
        unsafe_allow_html=True,
    )

    with get_session() as session:
        baskets = BasketService(session).get_baskets()

    confirm_key = f"_search_added_{master_id}"

    if st.session_state.get(confirm_key):
        basket_name = st.session_state.pop(confirm_key)
        st.success(f"{t('search.added_confirm')} — {basket_name}")
        if st.button(t("search.view_basket"), key=f"view_basket_{master_id}"):
            st.session_state["current_page"] = "basket"
            st.rerun()
    elif baskets:
        col_sel, col_add = st.columns([5, 3])
        with col_sel:
            options = {b.id: b.name for b in baskets}
            chosen_id = st.selectbox(
                t("search.select_basket"),
                options=list(options.keys()),
                format_func=lambda k: options[k],
                key=f"search_basket_sel_{master_id}",
                label_visibility="collapsed",
            )
        with col_add:
            if st.button(
                t("search.add_to_basket"),
                key=f"search_add_{master_id}",
                use_container_width=True,
                type="primary",
            ):
                with get_session() as session:
                    BasketService(session).add_item(chosen_id, master_id)
                st.session_state["basket_current_id"] = chosen_id
                st.session_state[confirm_key] = options[chosen_id]
                st.rerun()
    else:
        st.markdown(
            f'<p style="font-size:0.82rem;color:var(--c-mid);margin-bottom:0.5rem;">'
            f'{t("search.no_basket_hint")}</p>',
            unsafe_allow_html=True,
        )
        if st.button(
            t("search.create_basket_add"),
            key=f"search_create_basket_{master_id}",
            type="primary",
        ):
            with get_session() as session:
                svc = BasketService(session)
                nb = svc.create_basket()
                svc.add_item(nb.id, master_id)
            st.session_state["basket_current_id"] = nb.id
            st.session_state[confirm_key] = nb.name
            st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)


def _render_price_comparison(master_id: int) -> None:
    """Editorial price showcase for the selected product."""
    master_name = st.session_state.get("search_selected_master_name", "Product")

    if st.button(f"← {t('search.back')}", key="back_btn"):
        st.session_state.pop("search_selected_master_id", None)
        st.session_state.pop("search_selected_master_name", None)
        st.rerun()

    with get_session() as session:
        service = SearchService(session)
        price_rows = service.get_price_comparison(master_id)
        from app.db.models.product_master import ProductMaster
        master = session.get(ProductMaster, master_id)

    # ── Product identity ───────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)

    if master:
        pkg = (
            f"{master.package_size:g} {master.package_unit}"
            if master.package_size and master.package_unit
            else ""
        )
        brand_str = master.brand or ""
        meta_str = " · ".join(p for p in [brand_str, pkg] if p)

        st.markdown(
            f"""
            <div class="cp-product-header">
              <div class="cp-product-header__title">{master_name}</div>
              <div class="cp-product-header__meta">{meta_str}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div class="cp-divider"></div>', unsafe_allow_html=True)

    if not price_rows:
        st.markdown(
            f"""
            <div class="cp-alert cp-alert--warning">
              {t("search.no_prices")} — {t("search.no_prices_hint")}
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # ── Editorial price showcase ───────────────────────────────────────────────
    st.markdown(
        f'<span class="cp-section-title">{t("search.price_comparison")}</span>',
        unsafe_allow_html=True,
    )

    cheapest_price = min(r.current_price for r in price_rows)
    most_expensive = max(r.current_price for r in price_rows)
    savings = most_expensive - cheapest_price

    # Show prices as large typographic numbers in columns
    cols = st.columns(len(price_rows))
    for col, row in zip(cols, price_rows):
        is_best = row.current_price == cheapest_price
        price_cls = "pr-price-showcase__price--best" if is_best else ""
        badge = (
            f'<span class="pr-price-showcase__best-label">{t("basket.cheapest")}</span>'
            if is_best
            else ""
        )
        ppu_html = (
            f'<div class="pr-price-showcase__ppu">'
            f'{format_price(row.price_per_unit)}/{t("search.per_unit")}'
            f"</div>"
            if row.price_per_unit
            else ""
        )
        was_html = (
            f'<div style="font-size:0.82rem;color:var(--c-muted);text-decoration:line-through;">'
            f'{format_price(row.original_price)}</div>'
            if row.original_price and row.original_price > row.current_price
            else ""
        )
        stock_color = "var(--c-green)" if row.in_stock else "var(--c-muted)"
        stock_text = t("search.in_stock") if row.in_stock else t("search.out_of_stock")
        chain_label = _CHAIN_THEME.get(row.chain_slug, _DEFAULT_CHAIN_THEME).get(
            "label", row.chain_name
        )
        if chain_label == "—":
            chain_label = row.chain_name

        with col:
            link_open = f'<a href="{row.product_url}" target="_blank" style="text-decoration:none;">' if row.product_url else ""
            link_close = "</a>" if row.product_url else ""

            st.markdown(
                f"""
                <div style="padding:1rem 0.5rem 1.5rem;border-bottom:2px solid var(--c-border);">
                  <span class="pr-price-showcase__chain-label">{chain_label}</span>
                  {link_open}
                  <div class="pr-price-showcase__price {price_cls}">
                    {format_price(row.current_price)}
                  </div>
                  {link_close}
                  {was_html}
                  {badge}
                  {ppu_html}
                  <div class="pr-price-showcase__updated"
                       style="color:{stock_color};font-size:0.72rem;margin-top:4px;">
                    {stock_text}
                  </div>
                  <div class="pr-price-showcase__updated">
                    {t("search.updated")} {_relative_time(row.last_updated)}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # ── Savings callout ────────────────────────────────────────────────────────
    if len(price_rows) > 1 and savings > 0.005:
        st.markdown(
            f"""
            <div class="cp-savings-summary" style="margin-top:1.5rem;">
              {t("search.savings")} <strong>{format_price(savings)}</strong>
              {t("search.by_buying_from")}
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ── Add to basket ──────────────────────────────────────────────────────────
    _render_add_to_basket(master_id, master_name)


# ── Entry point ────────────────────────────────────────────────────────────────

def render() -> None:
    if "search_query" not in st.session_state:
        st.session_state["search_query"] = ""

    query = _render_search_header()
    selected_id: int | None = st.session_state.get("search_selected_master_id")

    if selected_id is not None:
        _render_price_comparison(selected_id)
    elif query:
        _render_results_list(query)
    else:
        _render_empty_state()
