"""Home / landing page — placeholder until features are implemented."""

from __future__ import annotations

import streamlit as st

from app.ui.components.cards import hero_banner, info_banner, metric_card, section_header


def render() -> None:
    """Render the home page."""
    hero_banner(
        title="Καλώς ήρθατε στο CartPilot 🛒",
        subtitle="Συγκρίνετε τιμές σε όλα τα μεγάλα σούπερ μάρκετ της Ελλάδας",
    )

    # ── Coming Soon Metrics ───────────────────────────────────────────────────
    section_header("Στατιστικά Πλατφόρμας", "Δεδομένα σε πραγματικό χρόνο")

    cols = st.columns(4)
    metrics = [
        ("—", "Προϊόντα", "📦"),
        ("—", "Καταστήματα", "🏪"),
        ("—", "Τιμές Σήμερα", "💶"),
        ("—", "Εξοικονόμηση Μέσω Όρου", "💰"),
    ]
    for col, (value, label, icon) in zip(cols, metrics):
        with col:
            metric_card(value, label, icon)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Feature Preview Cards ─────────────────────────────────────────────────
    section_header("Τι μπορείτε να κάνετε", "Πλήρης λίστα δυνατοτήτων")

    feature_cols = st.columns(3)
    features = [
        ("🔍", "Αναζήτηση & Σύγκριση", "Βρείτε το ίδιο προϊόν σε όλα τα σούπερ μάρκετ."),
        ("🛒", "Έξυπνο Καλάθι", "Φτιάξτε το τέλειο καλάθι και εξοικονομήστε χρήματα."),
        ("📊", "Ιστορικό Τιμών", "Δείτε πώς κινήθηκαν οι τιμές τον τελευταίο μήνα."),
        ("🗺️", "Σύγκριση Διαδρομών", "Υπολογίστε κόστος καυσίμων ανά κατάστημα."),
        ("🔔", "Ειδοποιήσεις Τιμών", "Ενημερωθείτε όταν πέσει η τιμή που θέλετε."),
        ("🤖", "AI Συμβουλές", "Εξατομικευμένες προτάσεις για έξυπνες αγορές."),
    ]

    for i, (icon, title, desc) in enumerate(features):
        with feature_cols[i % 3]:
            st.markdown(
                f"""
                <div class="cp-card" style="margin-bottom:1rem;min-height:120px;">
                  <div style="font-size:1.8rem;margin-bottom:8px;">{icon}</div>
                  <div style="font-weight:700;font-size:0.95rem;
                              color:var(--color-text-primary);margin-bottom:4px;">
                    {title}
                  </div>
                  <div style="font-size:0.82rem;color:var(--color-text-secondary);">
                    {desc}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    info_banner(
        "Το CartPilot βρίσκεται σε ανάπτυξη. "
        "Σύντομα θα είναι διαθέσιμες όλες οι λειτουργίες.",
        kind="info",
    )
