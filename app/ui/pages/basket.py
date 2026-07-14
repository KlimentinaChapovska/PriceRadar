"""Basket page — Smart Basket editor and multi-chain price comparison.

Page flow:
  empty state  → create basket prompt
  basket with no items → product search + add UI
  basket with items    → product list + comparison cards + savings banner

State keys (st.session_state):
  basket_current_id       int | None  — selected basket
  basket_rename_mode      bool        — show rename input
  basket_delete_confirm   bool        — show delete confirmation
  basket_add_query        str         — add-product search box
  basket_sub_master_id    int | None  — show substitutes for this master_id
  basket_sub_chain_id     int | None  — in which chain
"""

from __future__ import annotations

import streamlit as st

from app.db.session import get_session
from app.i18n.translations import t as tr
from app.services.basket import (
    BasketComparison,
    BasketService,
    ChainBasketResult,
)
from app.services.search import SearchService
from app.utils.helpers import format_price, truncate


# ── Chain badge colours ────────────────────────────────────────────────────────

_CHAIN_THEME: dict[str, dict[str, str]] = {
    "ab":           {"bg": "#FEE2E2", "fg": "#991B1B", "label": "AB"},
    "lidl":         {"bg": "#DBEAFE", "fg": "#1E40AF", "label": "Lidl"},
    "sklavenitis":  {"bg": "#FFEDD5", "fg": "#9A3412", "label": "Σκλαβ."},
    "my_market":    {"bg": "#DCFCE7", "fg": "#166534", "label": "My Market"},
    "mymarket":     {"bg": "#DCFCE7", "fg": "#166534", "label": "My Market"},
    "metro":        {"bg": "#F1F5F9", "fg": "#334155", "label": "METRO"},
    "masoutis":     {"bg": "#EFF6FF", "fg": "#1D4ED8", "label": "Μασούτης"},
    "kritikos":     {"bg": "#F5F3FF", "fg": "#6D28D9", "label": "Κρητικός"},
}
_DEFAULT_THEME = {"bg": "#F0EDE8", "fg": "#5A5652", "label": ""}


def _chain_badge(slug: str, name: str) -> str:
    theme = _CHAIN_THEME.get(slug, _DEFAULT_THEME)
    label = theme["label"] or name
    return (
        f'<span style="background:{theme["bg"]};color:{theme["fg"]};"'
        f' class="cp-chain-badge">{label}</span>'
    )


# ── Completeness colour (via CSS variables) ────────────────────────────────────

def _completeness_color(pct: float) -> str:
    if pct >= 100:
        return "var(--c-green)"
    if pct >= 70:
        return "var(--c-yellow)"
    return "var(--c-red)"


# ── State helpers ──────────────────────────────────────────────────────────────

def _init_state() -> None:
    defaults = {
        "basket_current_id": None,
        "basket_rename_mode": False,
        "basket_delete_confirm": False,
        "basket_add_query": "",
        "basket_sub_master_id": None,
        "basket_sub_chain_id": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _select_basket(bid: int | None) -> None:
    st.session_state["basket_current_id"] = bid
    st.session_state["basket_rename_mode"] = False
    st.session_state["basket_delete_confirm"] = False
    st.session_state["basket_add_query"] = ""
    st.session_state["basket_sub_master_id"] = None


# ── Section renderers ──────────────────────────────────────────────────────────

def _render_page_header() -> None:
    st.markdown(
        f"""
        <div class="cp-search-hero">
          <div class="cp-search-hero__title">{tr("basket.title")}</div>
          <div class="cp-search-hero__sub">{tr("basket.subtitle")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_basket_selector() -> int | None:
    """Render basket picker + create/rename/delete controls. Returns current basket_id."""
    bid = st.session_state["basket_current_id"]

    with get_session() as session:
        svc = BasketService(session)
        baskets = svc.get_baskets()

    col_sel, col_new = st.columns([6, 2])

    with col_sel:
        if baskets:
            options = {b.id: b.name for b in baskets}
            if bid not in options:
                bid = baskets[0].id
                st.session_state["basket_current_id"] = bid

            chosen = st.selectbox(
                tr("basket.select"),
                options=list(options.keys()),
                format_func=lambda k: options[k],
                index=list(options.keys()).index(bid),
                key="basket_selector",
                label_visibility="collapsed",
            )
            if chosen != bid:
                _select_basket(chosen)
                st.rerun()
        else:
            st.markdown(
                f'<p style="color:var(--c-muted);font-size:0.9rem;">'
                f'{tr("basket.no_baskets")}</p>',
                unsafe_allow_html=True,
            )

    with col_new:
        if st.button(tr("basket.new_short"), key="basket_new", use_container_width=True):
            with get_session() as session:
                svc = BasketService(session)
                nb = svc.create_basket()
            _select_basket(nb.id)
            st.rerun()

    # ── Rename / delete controls ───────────────────────────────────────────────
    if bid:
        col_r, col_d = st.columns([8, 2])

        with col_r:
            if st.session_state["basket_rename_mode"]:
                current_basket = next((b for b in baskets if b.id == bid), None)
                new_name = st.text_input(
                    tr("basket.new_name"),
                    value=current_basket.name if current_basket else "",
                    key="basket_new_name",
                    label_visibility="collapsed",
                )
                c1, c2 = st.columns(2)
                with c1:
                    if st.button(tr("basket.save_name"), key="basket_save_name",
                                 use_container_width=True, type="primary"):
                        with get_session() as session:
                            BasketService(session).rename_basket(bid, new_name)
                        st.session_state["basket_rename_mode"] = False
                        st.rerun()
                with c2:
                    if st.button(tr("basket.cancel"), key="basket_cancel_rename",
                                 use_container_width=True):
                        st.session_state["basket_rename_mode"] = False
                        st.rerun()
            else:
                if st.button(tr("basket.rename_btn"), key="basket_rename",
                             use_container_width=True):
                    st.session_state["basket_rename_mode"] = True
                    st.rerun()

        with col_d:
            if st.session_state["basket_delete_confirm"]:
                if st.button(tr("basket.confirm_delete"), key="basket_delete_confirm_btn",
                             use_container_width=True, type="primary"):
                    with get_session() as session:
                        BasketService(session).delete_basket(bid)
                    _select_basket(None)
                    st.rerun()
            else:
                if st.button(tr("basket.delete_btn"), key="basket_delete",
                             use_container_width=True):
                    st.session_state["basket_delete_confirm"] = True
                    st.rerun()

    return st.session_state["basket_current_id"]


def _render_add_product_section(basket_id: int) -> None:
    """Search box + result list for adding products to the basket."""
    st.markdown(
        f'<p class="cp-section-title">{tr("basket.add_section")}</p>',
        unsafe_allow_html=True,
    )

    query = st.text_input(
        tr("basket.add_section"),
        placeholder=tr("basket.add_placeholder"),
        key="basket_add_query",
        label_visibility="collapsed",
    )

    if not query or len(query.strip()) < 2:
        return

    with get_session() as session:
        results = SearchService(session).search(query.strip(), limit=8)

    if not results:
        st.markdown(
            f'<p style="color:var(--c-muted);font-size:0.85rem;">'
            f'{tr("basket.no_results_for")} &ldquo;{query}&rdquo;</p>',
            unsafe_allow_html=True,
        )
        return

    for result in results:
        m = result.master
        pkg = (
            f"{m.package_size:g} {m.package_unit}"
            if m.package_size and m.package_unit
            else ""
        )
        label = truncate(m.name, 45)
        meta_parts = [p for p in [m.brand, pkg] if p]
        meta = " · ".join(meta_parts)

        col_name, col_add = st.columns([8, 2])
        with col_name:
            st.markdown(
                f"""
                <div class="cp-add-result">
                  <div class="cp-add-result__name">{label}</div>
                  <div class="cp-add-result__meta">{meta}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_add:
            if st.button(tr("basket.add_btn"), key=f"add_{m.id}", use_container_width=True):
                with get_session() as session:
                    BasketService(session).add_item(basket_id, m.id)
                st.session_state["basket_add_query"] = ""
                st.rerun()


def _render_basket_items(basket_id: int) -> list:
    """Render the current basket item list with quantity controls and remove buttons."""
    with get_session() as session:
        svc = BasketService(session)
        basket = svc.get_basket(basket_id)

    if not basket or not basket.items:
        st.markdown(
            f"""
            <div class="cp-alert cp-alert--info" style="margin-top:1rem;">
              {tr("basket.empty_go_search")}
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(tr("basket.go_search"), key="basket_items_go_search"):
            st.session_state["current_page"] = "search"
            st.rerun()
        return []

    st.markdown(
        f'<p class="cp-section-title">'
        f'{tr("basket.items_section")} ({len(basket.items)})</p>',
        unsafe_allow_html=True,
    )

    for item in basket.items:
        m = item.master
        pkg = (
            f"{m.package_size:g} {m.package_unit}"
            if m.package_size and m.package_unit
            else ""
        )
        col_name, col_qty, col_del = st.columns([6, 3, 1])

        with col_name:
            st.markdown(
                f"""
                <div style="padding:6px 0;">
                  <div style="font-family:var(--font-serif);font-weight:600;
                              font-size:0.9rem;color:var(--c-dark);">
                    {truncate(m.name, 50)}
                  </div>
                  <div style="font-size:0.75rem;color:var(--c-muted);">
                    {" · ".join(p for p in [m.brand, pkg] if p)}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with col_qty:
            new_qty = st.number_input(
                tr("basket.items_section"),
                min_value=1,
                max_value=99,
                value=item.quantity,
                step=1,
                key=f"qty_{item.master_id}",
                label_visibility="collapsed",
            )
            if new_qty != item.quantity:
                with get_session() as session:
                    BasketService(session).update_quantity(basket_id, item.master_id, new_qty)
                st.rerun()

        with col_del:
            if st.button("×", key=f"del_{item.master_id}", help=tr("basket.remove")):
                with get_session() as session:
                    BasketService(session).remove_item(basket_id, item.master_id)
                st.rerun()

    return basket.items


def _render_chain_card(
    result: ChainBasketResult,
    comparison: BasketComparison,
    is_cheapest: bool,
    master_name_map: dict[int, str],
) -> None:
    cheapest_mark = " cp-basket-chain-card--cheapest" if is_cheapest else ""
    cheapest_badge = (
        f'<span class="cp-savings-badge" style="float:right;">{tr("basket.cheapest_label")}</span>'
        if is_cheapest
        else ""
    )

    c_color = _completeness_color(result.completeness_pct)
    completeness_bar_fill = int(result.completeness_pct)

    missing_html = ""
    if result.missing_master_ids:
        missing_names = [
            truncate(master_name_map.get(mid, f"#{mid}"), 30)
            for mid in result.missing_master_ids[:3]
        ]
        more = len(result.missing_master_ids) - 3
        items_str = "".join(
            f'<span class="cp-missing-tag">{n}</span>' for n in missing_names
        )
        if more > 0:
            items_str += f' <span class="cp-missing-tag">{tr("basket.more", n=more)}</span>'
        missing_html = (
            f'<div class="cp-chain-card__missing">'
            f'{tr("basket.missing_label")} {items_str}</div>'
        )

    st.markdown(
        f"""
        <div class="cp-basket-chain-card{cheapest_mark}">
          <div class="cp-basket-chain-card__header">
            {_chain_badge(result.chain_slug, result.chain_name)}
            {cheapest_badge}
          </div>
          <div class="cp-basket-chain-card__price">{format_price(result.total_price)}</div>
          <div class="cp-basket-chain-card__completeness">
            <div class="cp-completeness-bar">
              <div class="cp-completeness-bar__fill"
                   style="width:{completeness_bar_fill}%;background:{c_color};"></div>
            </div>
            <span style="font-size:0.78rem;color:{c_color};font-weight:600;">
              {result.completeness_pct:.0f}% {tr("basket.completeness")}
              ({result.available_count}/{result.total_items})
            </span>
          </div>
          {missing_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if result.missing_master_ids:
        with st.expander(tr("basket.alternatives_for", n=len(result.missing_master_ids))):
            for mid in result.missing_master_ids[:3]:
                original_name = master_name_map.get(mid, f"#{mid}")
                st.markdown(
                    f'<p style="font-size:0.82rem;font-weight:600;margin-bottom:4px;">'
                    f'{tr("basket.instead_of")} <em>{truncate(original_name, 40)}</em></p>',
                    unsafe_allow_html=True,
                )
                with get_session() as session:
                    svc = BasketService(session)
                    subs = svc.get_substitutes(mid, result.chain_id, limit=3)

                if subs:
                    for s in subs:
                        st.markdown(
                            f"""
                            <div class="cp-sub-row">
                              <span class="cp-sub-row__name">{truncate(s.suggested.name, 40)}</span>
                              <span class="cp-sub-row__score">{s.score:.0f}{tr("basket.similar_pct")}</span>
                              <span class="cp-sub-row__price">{format_price(s.price)}</span>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                else:
                    st.markdown(
                        f'<p style="font-size:0.8rem;color:var(--c-muted);">'
                        f'{tr("basket.not_found")}</p>',
                        unsafe_allow_html=True,
                    )


def _render_mixed_card(comparison: BasketComparison) -> None:
    mixed = comparison.mixed
    uncovered = comparison.total_items - mixed.covered_count

    uncovered_note = (
        f'<div style="font-size:0.78rem;color:var(--c-yellow);margin-top:4px;">'
        f'{tr("basket.uncovered", n=uncovered)}</div>'
        if uncovered > 0
        else ""
    )

    chain_counts: dict[str, int] = {}
    for mi in mixed.items:
        chain_counts[mi.chain_name] = chain_counts.get(mi.chain_name, 0) + 1

    dist_html = " · ".join(
        f'<strong>{name}</strong> ({n})'
        for name, n in sorted(chain_counts.items(), key=lambda x: x[1], reverse=True)
    )

    st.markdown(
        f"""
        <div class="cp-basket-mixed-card">
          <div class="cp-basket-mixed-card__label">{tr("basket.mixed_title")}</div>
          <div class="cp-basket-mixed-card__sub">{tr("basket.mixed_sub")}</div>
          <div class="cp-basket-mixed-card__price">{format_price(mixed.total_price)}</div>
          <div style="font-size:0.78rem;color:var(--c-mid);margin-top:6px;">{dist_html}</div>
          {uncovered_note}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_savings_banner(comparison: BasketComparison) -> None:
    if not comparison.most_expensive_single or comparison.saveable_amount <= 0.01:
        return

    st.markdown(
        f"""
        <div class="cp-basket-savings-banner">
          <div class="cp-basket-savings-banner__title">
            {tr("basket.savings_title",
                 amount=format_price(comparison.saveable_amount),
                 pct=f"{comparison.saveable_pct:.1f}")}
          </div>
          <div class="cp-basket-savings-banner__sub">
            {tr("basket.savings_vs", chain=comparison.most_expensive_single.chain_name)}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_comparison(basket_id: int) -> None:
    with get_session() as session:
        comparison = BasketService(session).compare(basket_id)

    if not comparison or not comparison.items:
        return

    if not comparison.chain_results:
        st.markdown(
            f"""
            <div class="cp-alert cp-alert--warning" style="margin-top:1rem;">
              {tr("basket.no_prices_alert")}
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        f'<p class="cp-section-title">{tr("basket.comparison_title")}</p>',
        unsafe_allow_html=True,
    )

    master_name_map: dict[int, str] = {
        item.master_id: item.master.name for item in comparison.items
    }
    cheapest_id = (
        comparison.cheapest_single.chain_id if comparison.cheapest_single else None
    )

    n_chains = len(comparison.chain_results)
    n_cols = min(n_chains + 1, 3)
    card_cols = st.columns(n_cols, gap="medium")

    for i, result in enumerate(comparison.chain_results):
        with card_cols[i % n_cols]:
            _render_chain_card(
                result,
                comparison,
                is_cheapest=(result.chain_id == cheapest_id),
                master_name_map=master_name_map,
            )

    mixed_col_idx = len(comparison.chain_results) % n_cols
    with card_cols[mixed_col_idx]:
        _render_mixed_card(comparison)

    _render_savings_banner(comparison)


def _render_trip_cta() -> None:
    """Prompt user to run the trip comparison from the basket page."""
    st.markdown('<div class="pr-trip-cta">', unsafe_allow_html=True)
    col_text, col_btn = st.columns([5, 3])
    with col_text:
        st.markdown(
            f'<div class="pr-trip-cta__text">{tr("basket.compare_trip_hint")}</div>',
            unsafe_allow_html=True,
        )
    with col_btn:
        if st.button(tr("basket.compare_trip"), key="basket_go_trip",
                     use_container_width=True, type="primary"):
            st.session_state["current_page"] = "routes"
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)


# ── Entry point ────────────────────────────────────────────────────────────────

def render() -> None:
    _init_state()
    _render_page_header()

    basket_id = _render_basket_selector()

    if basket_id is None:
        st.markdown(
            f"""
            <div style="padding:3rem 0 2rem;">
              <div style="font-family:var(--font-serif);font-size:1.75rem;
                          font-weight:700;color:var(--c-dark);margin-bottom:0.5rem;
                          letter-spacing:-0.01em;">
                {tr("basket.create_first")}
              </div>
              <p style="color:var(--c-mid);font-size:0.9rem;margin-bottom:1.5rem;">
                {tr("basket.create_first_hint")}
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col_new, col_search, _ = st.columns([2, 2, 4])
        with col_new:
            if st.button(tr("basket.new_short"), key="basket_new_empty",
                         use_container_width=True, type="primary"):
                with get_session() as session:
                    nb = BasketService(session).create_basket()
                _select_basket(nb.id)
                st.rerun()
        with col_search:
            if st.button(tr("basket.go_search"), key="basket_go_search",
                         use_container_width=True):
                st.session_state["current_page"] = "search"
                st.rerun()
        return

    st.markdown('<div class="cp-divider"></div>', unsafe_allow_html=True)

    _render_add_product_section(basket_id)
    st.markdown("<br>", unsafe_allow_html=True)

    items = _render_basket_items(basket_id)

    if items:
        _render_comparison(basket_id)
        _render_trip_cta()
