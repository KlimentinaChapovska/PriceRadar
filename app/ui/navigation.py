"""Page router — maps session_state page keys to render functions."""

from __future__ import annotations

import streamlit as st


def route() -> None:
    """Dispatch to the correct page based on st.session_state['current_page']."""
    page = st.session_state.get("current_page", "home")

    if page == "home":
        from app.ui.pages.home import render
        render()
    elif page == "search":
        from app.ui.pages.search import render as render_search
        render_search()
    elif page == "basket":
        _placeholder("🛒 Καλάθι Αγορών", "Διαχείριση καλαθιού — σύντομα διαθέσιμο")
    elif page == "history":
        _placeholder("📊 Ιστορικό Τιμών", "Γράφημα ιστορικού τιμών — σύντομα διαθέσιμο")
    elif page == "routes":
        _placeholder("🗺️ Σύγκριση Διαδρομών", "Κόστος καυσίμων & χάρτης — σύντομα διαθέσιμο")
    elif page == "notifications":
        _placeholder("🔔 Ειδοποιήσεις", "Alerts τιμών — σύντομα διαθέσιμο")
    elif page == "ai":
        _placeholder("🤖 AI Συμβουλές", "Έξυπνες προτάσεις αγορών — σύντομα διαθέσιμο")
    elif page == "settings":
        _placeholder("⚙️ Ρυθμίσεις", "Προτιμήσεις χρήστη — σύντομα διαθέσιμο")
    else:
        _placeholder("404", f"Άγνωστη σελίδα: {page!r}")


def _placeholder(title: str, message: str) -> None:
    """Temporary placeholder for unbuilt pages."""
    st.markdown(
        f"""
        <div style="text-align:center;padding:4rem 2rem;">
          <div style="font-size:3rem;margin-bottom:1rem;">🚧</div>
          <h2 style="font-family:'Plus Jakarta Sans',sans-serif;
                     color:var(--color-text-primary);">{title}</h2>
          <p style="color:var(--color-text-secondary);font-size:1rem;">{message}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
