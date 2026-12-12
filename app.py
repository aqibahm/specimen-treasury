"""Treasury Integration Workbench – Streamlit entry point."""
from pathlib import Path

import streamlit as st

BRAND = Path(__file__).parent / "static" / "brand"

st.set_page_config(page_title="Treasury Integration Workbench", page_icon=str(BRAND / "mark.png"), layout="wide")

from views.theme import embed_redirect, footer, inject_css  # noqa: E402

inject_css()
embed_redirect()
st.logo(str(BRAND / "wordmark.png"), icon_image=str(BRAND / "mark.png"), size="large")

from views.common import sidebar  # noqa: E402

pages = {
    "Workbench": [
        st.Page("views/overview.py", title="Overview", default=True),
        st.Page("views/statements.py", title="Bank statements"),
        st.Page("views/cash.py", title="Cash position"),
    ],
    "Payments": [
        st.Page("views/payments.py", title="Payment factory"),
        st.Page("views/reconciliation.py", title="Reconciliation & GL"),
    ],
    "Liquidity & risk": [
        st.Page("views/forecast.py", title="13-week forecast"),
        st.Page("views/fx_risk.py", title="FX exposure & hedging"),
    ],
    "Engineering": [
        st.Page("views/format_lab.py", title="Format lab"),
        st.Page("views/controls_audit.py", title="Controls & audit"),
        st.Page("views/design.py", title="Design artefacts"),
    ],
    "Documentation": [
        st.Page("views/whitepaper.py", title="Technical white paper"),
    ],
}
nav = st.navigation(pages)
sidebar()
nav.run()
footer()
