"""Routes / Trip Comparison page.

Page flow:
1. Location selector (saved locations or manual lat/lng input)
2. Fuel settings (collapsible)
3. Basket summary (reads basket_current_id from session state)
4. Trip comparison cards per chain
5. Recommendation banner

State keys:
  trip_lat, trip_lng, trip_label, trip_fuel_price, trip_consumption,
  trip_fuel_type, trip_location_id, trip_save_mode
"""

from __future__ import annotations

import streamlit as st

from app.db.session import get_session
from app.i18n.translations import t as tr
from app.services.basket import BasketService
from app.services.location import LocationInput, LocationService
from app.services.routing import FuelSettings, RoutingService
from app.services.trip import StoreTrip, TripComparison, TripService
from app.utils.helpers import format_price


# ── Chain colours ──────────────────────────────────────────────────────────────

_CHAIN_THEME: dict[str, dict[str, str]] = {
    "ab":          {"bg": "#FEE2E2", "fg": "#991B1B", "label": "AB"},
    "lidl":        {"bg": "#DBEAFE", "fg": "#1E40AF", "label": "Lidl"},
    "sklavenitis": {"bg": "#FFEDD5", "fg": "#9A3412", "label": "Σκλαβ."},
    "my_market":   {"bg": "#DCFCE7", "fg": "#166534", "label": "My Market"},
    "mymarket":    {"bg": "#DCFCE7", "fg": "#166534", "label": "My Market"},
    "metro":       {"bg": "#F1F5F9", "fg": "#334155", "label": "METRO"},
    "masoutis":    {"bg": "#EFF6FF", "fg": "#1D4ED8", "label": "Μασούτης"},
    "kritikos":    {"bg": "#F5F3FF", "fg": "#6D28D9", "label": "Κρητικός"},
}
_DT = {"bg": "#F0EDE8", "fg": "#5A5652", "label": ""}


def _badge(slug: str, name: str) -> str:
    theme = _CHAIN_THEME.get(slug, _DT)
    lbl = theme["label"] or name
    return (
        f'<span class="cp-chain-badge" '
        f'style="background:{theme["bg"]};color:{theme["fg"]};">{lbl}</span>'
    )


def _completeness_color(pct: float) -> str:
    if pct >= 100:
        return "var(--c-green)"
    if pct >= 70:
        return "var(--c-yellow)"
    return "var(--c-red)"


# ── State helpers ──────────────────────────────────────────────────────────────

def _init() -> None:
    defaults: dict = {
        "trip_lat": None,
        "trip_lng": None,
        "trip_label": tr("routes.my_location"),
        "trip_fuel_price": 1.85,
        "trip_consumption": 7.0,
        "trip_fuel_type": "unleaded_95",
        "trip_location_id": None,
        "trip_save_mode": False,
        "trip_compare_run": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _fuel_settings() -> FuelSettings:
    return FuelSettings(
        fuel_type=st.session_state["trip_fuel_type"],
        price_eur_per_litre=float(st.session_state["trip_fuel_price"]),
        consumption_l_per_100km=float(st.session_state["trip_consumption"]),
    )


# ── Page sections ──────────────────────────────────────────────────────────────

def _render_header() -> None:
    st.markdown(
        f"""
        <div class="cp-search-hero">
          <div class="cp-search-hero__title">{tr("routes.title")}</div>
          <div class="cp-search-hero__sub">{tr("routes.subtitle")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_location_section() -> tuple[float | None, float | None, str]:
    """Render location picker; return (lat, lng, label)."""
    st.markdown(
        f'<p class="cp-section-title">{tr("routes.location")}</p>',
        unsafe_allow_html=True,
    )

    tab_saved, tab_manual = st.tabs([tr("routes.saved_tab"), tr("routes.manual_tab")])

    with tab_saved:
        with get_session() as session:
            locs = LocationService(session).locations_with_coords()

        if locs:
            loc_opts = {0: "—"} | {
                loc.id: f"{loc.label} ({loc.latitude:.4f}, {loc.longitude:.4f})"
                for loc in locs
            }
            chosen = st.selectbox(
                tr("routes.select_saved"),
                options=list(loc_opts.keys()),
                format_func=lambda k: loc_opts[k],
                key="trip_location_id",
                label_visibility="collapsed",
            )
            if chosen and chosen != 0:
                loc = next((l for l in locs if l.id == chosen), None)
                if loc:
                    st.session_state["trip_lat"] = loc.latitude
                    st.session_state["trip_lng"] = loc.longitude
                    st.session_state["trip_label"] = loc.label or tr("routes.my_location")

            sel_id = st.session_state.get("trip_location_id", 0)
            if sel_id and sel_id != 0:
                if st.button(tr("routes.delete_location"), key="del_loc"):
                    with get_session() as session:
                        LocationService(session).delete_location(sel_id)
                    st.session_state["trip_location_id"] = 0
                    st.session_state["trip_lat"] = None
                    st.session_state["trip_lng"] = None
                    st.rerun()
        else:
            st.markdown(
                f'<p style="color:var(--c-muted);font-size:0.85rem;">'
                f'{tr("routes.no_saved")}</p>',
                unsafe_allow_html=True,
            )

    with tab_manual:
        col_lat, col_lng = st.columns(2)
        with col_lat:
            lat_in = st.number_input(
                tr("routes.latitude"),
                value=float(st.session_state["trip_lat"] or 37.9838),
                format="%.6f",
                step=0.0001,
                key="trip_lat_input",
            )
        with col_lng:
            lng_in = st.number_input(
                tr("routes.longitude"),
                value=float(st.session_state["trip_lng"] or 23.7275),
                format="%.6f",
                step=0.0001,
                key="trip_lng_input",
            )

        label_in = st.text_input(
            tr("routes.location_label_input"),
            value=st.session_state["trip_label"],
            placeholder=tr("routes.location_placeholder"),
            key="trip_label_input",
        )

        col_use, col_save = st.columns(2)
        with col_use:
            if st.button(tr("routes.use_location"), key="use_loc",
                         use_container_width=True, type="primary"):
                st.session_state["trip_lat"] = lat_in
                st.session_state["trip_lng"] = lng_in
                st.session_state["trip_label"] = label_in
                st.rerun()
        with col_save:
            if st.button(tr("routes.save_location"), key="save_loc_btn",
                         use_container_width=True):
                with get_session() as session:
                    LocationService(session).save_location(
                        LocationInput(
                            label=label_in or tr("routes.my_location"),
                            latitude=lat_in,
                            longitude=lng_in,
                            location_type="waypoint",
                        )
                    )
                st.session_state["trip_lat"] = lat_in
                st.session_state["trip_lng"] = lng_in
                st.session_state["trip_label"] = label_in
                st.success(tr("routes.location_saved"))
                st.rerun()

        st.markdown(
            f"""
            <div class="cp-alert cp-alert--info" style="margin-top:0.75rem;font-size:0.8rem;">
              <strong>{tr("routes.coords_hint_title")}</strong><br>
              {tr("routes.coords_hint_body")}<br>
              {tr("routes.coords_example")}
            </div>
            """,
            unsafe_allow_html=True,
        )

    return (
        st.session_state.get("trip_lat"),
        st.session_state.get("trip_lng"),
        st.session_state.get("trip_label", tr("routes.my_location")),
    )


def _render_fuel_settings() -> FuelSettings:
    """Collapsible fuel settings section."""
    fuel_labels = {
        "unleaded_95":  tr("routes.unleaded95"),
        "diesel":       tr("routes.diesel"),
        "unleaded_100": tr("routes.unleaded100"),
    }

    with st.expander(tr("routes.fuel"), expanded=False):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.selectbox(
                tr("routes.fuel_type"),
                options=list(fuel_labels.keys()),
                format_func=lambda k: fuel_labels.get(k, k),
                index=list(fuel_labels.keys()).index(
                    st.session_state.get("trip_fuel_type", "unleaded_95")
                ),
                key="trip_fuel_type",
            )
        with col2:
            st.number_input(
                tr("routes.price_per_litre"),
                min_value=0.50,
                max_value=5.00,
                value=float(st.session_state["trip_fuel_price"]),
                step=0.01,
                format="%.2f",
                key="trip_fuel_price",
            )
        with col3:
            st.number_input(
                tr("routes.consumption"),
                min_value=3.0,
                max_value=25.0,
                value=float(st.session_state["trip_consumption"]),
                step=0.5,
                format="%.1f",
                key="trip_consumption",
            )

    return _fuel_settings()


def _render_trip_card(
    trip: StoreTrip,
    is_best_effective: bool,
    is_best_basket: bool,
) -> None:
    border_class = ""
    top_badge = ""

    if is_best_effective:
        border_class = " cp-trip-card--best"
        top_badge = (
            f'<span class="cp-savings-badge" style="float:right;">'
            f'{tr("routes.best_overall")}</span>'
        )
    elif is_best_basket:
        top_badge = (
            f'<span class="cp-discount-badge" style="float:right;">'
            f'{tr("routes.cheapest_basket_badge")}</span>'
        )

    c_color = _completeness_color(trip.completeness_pct)

    if trip.distance_km is not None:
        est_mark = tr("routes.estimate_mark") if trip.distance_is_estimate else ""
        distance_html = (
            f'<div class="cp-trip-row">'
            f'<span>{tr("routes.distance")}{est_mark}</span>'
            f'<strong>{trip.distance_km:.1f} {tr("routes.km_label")}</strong></div>'
        )
        time_html = (
            f'<div class="cp-trip-row">'
            f'<span>{tr("routes.drive_time")}</span>'
            f'<strong>{trip.duration_minutes} {tr("routes.min_label")}</strong></div>'
            if trip.duration_minutes
            else ""
        )
        fuel_html = (
            f'<div class="cp-trip-row">'
            f'<span>{tr("routes.fuel_roundtrip", km=f"{trip.round_trip_km:.1f}")}</span>'
            f'<strong>{format_price(trip.fuel_cost_eur)}</strong></div>'
        )
        effective_html = (
            f'<div class="cp-trip-effective">'
            f'{tr("routes.effective_cost")}: <strong>{format_price(trip.effective_cost)}</strong>'
            f'</div>'
        )
    else:
        distance_html = (
            f'<div class="cp-trip-row" style="color:var(--c-muted);">'
            f'{tr("routes.no_coords")}</div>'
        )
        time_html = fuel_html = effective_html = ""

    st.markdown(
        f"""
        <div class="cp-trip-card{border_class}">
          <div class="cp-trip-card__header">
            {_badge(trip.chain_slug, trip.chain_name)}
            {top_badge}
          </div>
          <div class="cp-trip-card__basket">
            {tr("routes.basket_label")}
            <strong class="cp-price">{format_price(trip.basket_total)}</strong>
            <span style="font-size:0.78rem;color:{c_color};margin-left:8px;">
              ({trip.completeness_pct:.0f}% {tr("routes.coverage")})
            </span>
          </div>
          {distance_html}
          {time_html}
          {fuel_html}
          {effective_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_recommendation(comparison: TripComparison) -> None:
    style = "cp-alert--success" if comparison.basket_winner_is_also_best_effective else "cp-alert--info"
    st.markdown(
        f"""
        <div class="cp-alert {style}" style="margin-top:1.5rem;font-size:0.9rem;">
          {comparison.recommendation}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_trip_comparison(
    lat: float,
    lng: float,
    label: str,
    fuel: FuelSettings,
    basket_id: int,
) -> None:
    with get_session() as session:
        basket_comp = BasketService(session).compare(basket_id)

    if not basket_comp or not basket_comp.chain_results:
        st.markdown(
            f"""
            <div class="cp-alert cp-alert--warning">
              {tr("routes.no_prices_alert")}
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    with get_session() as session:
        comparison = TripService(session).compare(
            origin_lat=lat,
            origin_lng=lng,
            basket_comparison=basket_comp,
            fuel_settings=fuel,
            origin_label=label,
        )

    if not comparison.trips:
        st.markdown(
            f'<div class="cp-alert cp-alert--warning">{tr("routes.no_results")}</div>',
            unsafe_allow_html=True,
        )
        return

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        f'<p class="cp-section-title">{tr("routes.comparison_for")} <em>{label}</em></p>',
        unsafe_allow_html=True,
    )

    has_estimates = any(trip.distance_is_estimate for trip in comparison.trips if trip.has_location)
    if has_estimates:
        st.markdown(
            f"""
            <div class="cp-alert cp-alert--warning" style="font-size:0.8rem;">
              {tr("routes.estimate_warning")}
            </div>
            """,
            unsafe_allow_html=True,
        )

    best_eff_id = comparison.best_effective.chain_id if comparison.best_effective else None
    best_bsk_id = comparison.best_basket.chain_id if comparison.best_basket else None

    n_cols = min(len(comparison.trips), 3)
    cols = st.columns(n_cols, gap="medium")

    for i, trip in enumerate(comparison.trips):
        with cols[i % n_cols]:
            _render_trip_card(
                trip,
                is_best_effective=(trip.chain_id == best_eff_id),
                is_best_basket=(trip.chain_id == best_bsk_id),
            )

    _render_recommendation(comparison)

    with st.expander(tr("routes.full_table")):
        rows = []
        for trip in comparison.trips:
            rows.append({
                tr("routes.col_store"):      trip.chain_name,
                tr("routes.col_basket"):     f"{trip.basket_total:.2f}",
                tr("routes.col_distance"):   f"{trip.distance_km:.1f}" if trip.distance_km else "—",
                tr("routes.col_time"):       str(trip.duration_minutes) if trip.duration_minutes else "—",
                tr("routes.col_fuel"):       f"{trip.fuel_cost_eur:.2f}" if trip.fuel_cost_eur is not None else "—",
                tr("routes.col_effective"):  f"{trip.effective_cost:.2f}" if trip.effective_cost else "—",
                tr("routes.col_coverage"):   f"{trip.completeness_pct:.0f}%",
            })

        import pandas as pd
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


# ── Entry point ────────────────────────────────────────────────────────────────

def render() -> None:
    _init()
    _render_header()

    st.markdown(
        f'<p style="font-size:0.85rem;color:var(--c-mid);margin-bottom:1.5rem;">'
        f'{tr("routes.step_intro")}</p>',
        unsafe_allow_html=True,
    )

    # ── Step 1: Basket ─────────────────────────────────────────────────────────
    st.markdown(
        f'<span class="pr-step-heading">{tr("routes.step_basket")}</span>',
        unsafe_allow_html=True,
    )

    basket_id: int | None = st.session_state.get("basket_current_id")

    if basket_id is not None:
        with get_session() as session:
            basket = BasketService(session).get_basket(basket_id)
        if basket:
            n_items = len(basket.items)
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;gap:1rem;
                            padding:0.75rem 0;border-bottom:1px solid var(--c-border);">
                  <div>
                    <div style="font-family:var(--font-serif);font-weight:600;
                                font-size:1rem;color:var(--c-dark);">{basket.name}</div>
                    <div style="font-size:0.78rem;color:var(--c-muted);">
                      {tr("routes.basket_items_n", n=n_items)}
                    </div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            basket_id = None

    if basket_id is None:
        st.markdown(
            f"""
            <div class="cp-alert cp-alert--info">
              {tr("routes.no_basket_alert")}
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(tr("routes.no_basket_link"), key="routes_go_basket"):
            st.session_state["current_page"] = "basket"
            st.rerun()

    # ── Step 2: Location ───────────────────────────────────────────────────────
    st.markdown(
        f'<span class="pr-step-heading">{tr("routes.step_location")}</span>',
        unsafe_allow_html=True,
    )
    lat, lng, label = _render_location_section()

    # ── Step 3: Fuel ───────────────────────────────────────────────────────────
    st.markdown(
        f'<span class="pr-step-heading">{tr("routes.step_fuel")}</span>',
        unsafe_allow_html=True,
    )
    fuel = _render_fuel_settings()

    # ── Compare Stores button ──────────────────────────────────────────────────
    st.markdown('<div class="pr-step-compare-btn">', unsafe_allow_html=True)
    if st.button(
        tr("routes.compare_btn"),
        key="routes_compare",
        type="primary",
        use_container_width=False,
    ):
        if basket_id is None:
            st.warning(tr("routes.no_basket_alert"))
        elif lat is None or lng is None:
            st.warning(tr("routes.no_location_alert"))
        else:
            st.session_state["trip_compare_run"] = True
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Step 4: Results (only after Compare is clicked) ───────────────────────
    if not st.session_state.get("trip_compare_run"):
        return

    if basket_id is None or lat is None or lng is None:
        return

    st.markdown(
        f'<span class="pr-step-heading">{tr("routes.step_results")}</span>',
        unsafe_allow_html=True,
    )
    _render_trip_comparison(lat, lng, label, fuel, basket_id)
