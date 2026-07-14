"""Reusable card components rendered via st.markdown."""

from __future__ import annotations

import streamlit as st

from app.utils.helpers import format_discount, format_price


def metric_card(value: str, label: str, icon: str = "") -> None:
    """Render a styled metric card."""
    st.markdown(
        f"""
        <div class="cp-metric">
          <div class="cp-metric__value">{icon} {value}</div>
          <div class="cp-metric__label">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def price_card(
    name: str,
    price: float | None,
    was_price: float | None = None,
    discount_pct: float | None = None,
    chain: str = "",
    image_url: str | None = None,
) -> None:
    """Render a product price card."""
    price_str = format_price(price)
    was_html = (
        f'<span class="cp-price--was">{format_price(was_price)}</span>'
        if was_price
        else ""
    )
    discount_html = (
        f'<span class="cp-discount-badge">{format_discount(discount_pct)}</span>'
        if discount_pct
        else ""
    )
    chain_html = (
        f'<span class="cp-chain-pill">{chain}</span>' if chain else ""
    )
    st.markdown(
        f"""
        <div class="cp-card cp-card--compact">
          <div style="font-size:0.85rem;color:var(--color-text-secondary);
                      font-weight:500;margin-bottom:4px;">{name}</div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="cp-price">{price_str}</span>
            {was_html}
            {discount_html}
          </div>
          <div style="margin-top:8px;">{chain_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def info_banner(message: str, kind: str = "info") -> None:
    """Render a styled alert banner.

    Args:
        kind: one of 'info' | 'success' | 'warning' | 'error'
    """
    icons = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
    icon = icons.get(kind, "ℹ️")
    st.markdown(
        f"""
        <div class="cp-alert cp-alert--{kind}">
          {icon}&nbsp; {message}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str, subtitle: str = "") -> None:
    """Render a styled section title with optional subtitle."""
    subtitle_html = (
        f'<p style="color:var(--color-text-secondary);margin-top:4px;'
        f'font-size:0.9rem;">{subtitle}</p>'
        if subtitle
        else ""
    )
    st.markdown(
        f"""
        <div style="margin-bottom:1.5rem;">
          <span class="cp-section-title">{title}</span>
          {subtitle_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def hero_banner(title: str, subtitle: str = "") -> None:
    """Render the top hero section."""
    st.markdown(
        f"""
        <div class="cp-hero">
          <h1 class="cp-hero__title">{title}</h1>
          <p class="cp-hero__subtitle">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def savings_badge(amount: float, label: str = "Εξοικονόμηση") -> None:
    """Render a green savings badge."""
    st.markdown(
        f'<span class="cp-savings-badge">💰 {label}: €{amount:.2f}</span>',
        unsafe_allow_html=True,
    )
