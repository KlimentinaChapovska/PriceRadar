"""Search page — product search and price comparison.

Page states (driven by st.session_state):
  • Empty (no query) → popular searches prompt
  • Results (query, no product selected) → product card grid
  • Comparison (product selected) → per-chain price table
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import streamlit as st

from app.db.session import get_session
from app.services.search import SearchResult, SearchService, PriceRow
from app.utils.helpers import format_price, format_discount, format_datetime, truncate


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
_DEFAULT_CHAIN_THEME = {"bg": "#F8FAFC", "fg": "#475569", "label": "—"}


def _chain_badge_html(slug: str, name: str) -> str:
    t = _CHAIN_THEME.get(slug, _DEFAULT_CHAIN_THEME)
    label = t["label"] if t["label"] != "—" else (name or slug.upper())
    return (
        f'<span class="cp-chain-badge" '
        f'style="background:{t["bg"]};color:{t["fg"]};">'
        f"{label}</span>"
    )


# ── Helpers ────────────────────────────────────────────────────────────────────


def _relative_time(dt: datetime | None) -> str:
    """Return a Greek relative-time string like 'σήμερα', '2 μέρες πριν'."""
    if dt is None:
        return "—"
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    diff = now - dt
    days = diff.days
    if days == 0:
        return "σήμερα"
    if days == 1:
        return "χθες"
    return f"{days} μέρες πριν"


def _category_emoji(slug: str | None) -> str:
    mapping = {
        "dairy": "🥛", "meat": "🥩", "fish": "🐟", "vegetables": "🥦",
        "fruits": "🍎", "bakery": "🍞", "frozen": "🧊", "beverages": "🧃",
        "personal-care": "🧴", "cleaning": "🧹", "snacks": "🍫",
        "pasta": "🍝", "coffee": "☕", "oils": "🫙",
    }
    return mapping.get(slug or "", "📦")


def _product_image(result: SearchResult, price_rows: list[PriceRow] | None = None) -> str | None:
    """Pick the best available image URL for a product."""
    if result.master.image_url:
        return result.master.image_url
    if price_rows:
        for row in price_rows:
            if row.image_url:
                return row.image_url
    return None


# ── Page sections ──────────────────────────────────────────────────────────────


def _render_search_header() -> str:
    """Render the search hero bar; return the current query string."""
    st.markdown(
        """
        <div class="cp-search-hero">
          <div class="cp-search-hero__title">🔍 Αναζήτηση Προϊόντων</div>
          <div class="cp-search-hero__sub">
            Βρείτε και συγκρίνετε τιμές σε 7 ελληνικά σούπερ μάρκετ
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_input, col_clear = st.columns([10, 1])
    with col_input:
        query = st.text_input(
            label="Αναζήτηση",
            placeholder="π.χ. γάλα φρέσκο, φέτα ΠΟΠ, Barilla spaghetti…",
            key="search_query",
            label_visibility="collapsed",
        )
    with col_clear:
        if st.button("✕", key="search_clear", help="Καθαρισμός"):
            st.session_state["search_query"] = ""
            st.session_state.pop("search_selected_master_id", None)
            st.session_state.pop("search_selected_master_name", None)
            st.rerun()

    return (query or "").strip()


def _render_empty_state() -> None:
    """Show popular searches when no query is active."""
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        '<p class="cp-search-hint">✨ Δημοφιλείς αναζητήσεις:</p>',
        unsafe_allow_html=True,
    )

    popular = SearchService.__new__(SearchService).get_popular_searches()
    cols = st.columns(len(popular))
    for col, term in zip(cols, popular):
        with col:
            if st.button(term, key=f"pop_{term}", use_container_width=True):
                st.session_state["search_query"] = term
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        """
        <div class="cp-alert cp-alert--info" style="max-width:640px;margin:0 auto;">
          <strong>Δεν βλέπετε αποτελέσματα;</strong><br>
          Εκτελέστε πρώτα μια συλλογή δεδομένων:<br>
          <code>python -m cli.main scrape run lidl --dry-run</code>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_no_results(query: str) -> None:
    """Show a friendly empty-state after a search that found nothing."""
    st.markdown(
        f"""
        <div style="text-align:center;padding:3rem 1rem;">
          <div style="font-size:3rem;margin-bottom:1rem;">🔍</div>
          <h3 style="font-family:var(--font-display);color:var(--color-text-primary);">
            Δεν βρέθηκαν αποτελέσματα για "{query}"
          </h3>
          <p style="color:var(--color-text-secondary);">
            Δοκιμάστε διαφορετικούς όρους ή ελέγξτε αν έχετε εκτελέσει
            <code>scrape run lidl</code> για να φορτωθούν προϊόντα.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_results_list(query: str) -> None:
    """Run the search and display a grid of matching product cards."""
    with get_session() as session:
        service = SearchService(session)
        results = service.search(query, limit=30)

    if not results:
        _render_no_results(query)
        return

    st.markdown(
        f'<p class="cp-search-count">{len(results)} αποτελέσματα για '
        f'<strong>"{query}"</strong></p>',
        unsafe_allow_html=True,
    )

    # Three-column card grid
    cols = st.columns(3, gap="medium")
    for idx, result in enumerate(results):
        with cols[idx % 3]:
            _render_product_card(result)


def _render_product_card(result: SearchResult) -> None:
    """Render a compact product card with a 'See prices' button."""
    m = result.master
    category_emoji = _category_emoji(None)  # no category on master yet
    name_display = truncate(m.name, 55)
    brand_html = (
        f'<span class="cp-card__brand">{m.brand}</span>'
        if m.brand
        else ""
    )
    price_blurb = (
        f'<span class="cp-card__price-hint">Από τιμές σε '
        f'<strong>{result.price_count}</strong> '
        f'{"κατάστημα" if result.price_count == 1 else "καταστήματα"}</span>'
        if result.price_count
        else '<span class="cp-card__price-hint" style="color:var(--color-text-muted);">'
             "Δεν υπάρχουν τιμές ακόμα</span>"
    )
    package = (
        f"{m.package_size:g} {m.package_unit}"
        if m.package_size and m.package_unit
        else ""
    )

    st.markdown(
        f"""
        <div class="cp-card cp-card--compact cp-product-card">
          <div class="cp-product-card__emoji">{category_emoji}</div>
          <div class="cp-product-card__name" title="{m.name}">{name_display}</div>
          <div class="cp-product-card__meta">
            {brand_html}
            {"· " + package if package else ""}
          </div>
          {price_blurb}
        </div>
        """,
        unsafe_allow_html=True,
    )

    btn_label = "📊 Δες τιμές" if result.price_count else "ℹ️ Λεπτομέρειες"
    if st.button(btn_label, key=f"select_{m.id}", use_container_width=True):
        st.session_state["search_selected_master_id"] = m.id
        st.session_state["search_selected_master_name"] = m.name
        st.rerun()


def _render_price_comparison(master_id: int) -> None:
    """Render the full price comparison table for a selected product."""
    master_name = st.session_state.get("search_selected_master_name", "Προϊόν")

    # Back button
    if st.button("← Πίσω στα αποτελέσματα", key="back_btn"):
        st.session_state.pop("search_selected_master_id", None)
        st.session_state.pop("search_selected_master_name", None)
        st.rerun()

    # Load data
    with get_session() as session:
        service = SearchService(session)
        price_rows = service.get_price_comparison(master_id)
        # Also reload the master for metadata
        from app.db.models.product_master import ProductMaster
        master = session.get(ProductMaster, master_id)

    # ── Product header ─────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)

    if master:
        pkg = (
            f"{master.package_size:g} {master.package_unit}"
            if master.package_size and master.package_unit
            else ""
        )
        brand_str = master.brand or ""

        st.markdown(
            f"""
            <div class="cp-product-header">
              <div class="cp-product-header__title">{master_name}</div>
              <div class="cp-product-header__meta">
                {"<strong>" + brand_str + "</strong> · " if brand_str else ""}
                {pkg}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div class="cp-divider"></div>', unsafe_allow_html=True)

    # ── Price comparison table ─────────────────────────────────────────────────
    if not price_rows:
        st.markdown(
            """
            <div class="cp-alert cp-alert--warning">
              Δεν βρέθηκαν τιμές για αυτό το προϊόν ακόμα.
              Εκτελέστε <code>scrape run</code> για να φορτωθούν τιμές.
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    st.markdown(
        '<p class="cp-section-title">Σύγκριση τιμών</p>',
        unsafe_allow_html=True,
    )

    # Build comparison rows
    cheapest = min(r.current_price for r in price_rows)
    most_expensive = max(r.current_price for r in price_rows)
    savings = most_expensive - cheapest

    for row in price_rows:
        _render_price_row(row, is_cheapest=(row.current_price == cheapest))

    # Savings summary
    if len(price_rows) > 1 and savings > 0.005:
        st.markdown(
            f"""
            <div class="cp-savings-summary">
              💰 Εξοικονομήστε έως <strong>{format_price(savings)}</strong>
              αγοράζοντας από το φθηνότερο κατάστημα
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_price_row(row: PriceRow, is_cheapest: bool = False) -> None:
    """Render a single chain's price as a styled row."""
    badge_html = _chain_badge_html(row.chain_slug, row.chain_name)

    # Price display
    if row.original_price and row.original_price > row.current_price:
        was_html = (
            f'<span class="cp-price--was">{format_price(row.original_price)}</span>'
        )
        price_class = "cp-price cp-price--sale"
    else:
        was_html = ""
        price_class = "cp-price"

    discount_html = (
        f'<span class="cp-discount-badge">{format_discount(row.discount_percentage)}</span>'
        if row.discount_percentage
        else ""
    )

    ppu_html = (
        f'<span class="cp-ppu">{format_price(row.price_per_unit)}/μον.</span>'
        if row.price_per_unit
        else ""
    )

    in_stock_html = (
        '<span class="cp-instock cp-instock--yes">✓ Διαθέσιμο</span>'
        if row.in_stock
        else '<span class="cp-instock cp-instock--no">✕ Μη διαθέσιμο</span>'
    )

    updated_html = (
        f'<span class="cp-updated">{_relative_time(row.last_updated)}</span>'
    )

    cheapest_mark = ' cp-price-row--cheapest' if is_cheapest else ''
    link_html = (
        f'<a href="{row.product_url}" target="_blank" class="cp-ext-link">↗</a>'
        if row.product_url
        else ""
    )

    st.markdown(
        f"""
        <div class="cp-price-row{cheapest_mark}">
          <div class="cp-price-row__chain">
            {badge_html} {link_html}
          </div>
          <div class="cp-price-row__prices">
            <span class="{price_class}">{format_price(row.current_price)}</span>
            {was_html} {discount_html}
          </div>
          <div class="cp-price-row__ppu">{ppu_html}</div>
          <div class="cp-price-row__stock">{in_stock_html}</div>
          <div class="cp-price-row__updated">{updated_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ── Entry point ────────────────────────────────────────────────────────────────


def render() -> None:
    """Render the search page."""
    # Initialize session state keys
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
