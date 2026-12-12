"""Shared helpers for the Streamlit views."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from twb.engine import Workbench
from twb.refdata import GROUP_NAME, USERS

from views.theme import STATUS_STYLE, page_header  # noqa: E402


def wb() -> Workbench:
    if "wb" not in st.session_state:
        st.session_state.wb = Workbench.create()
    return st.session_state.wb


def reset():
    st.session_state.pop("wb", None)


def colour_status(df: pd.DataFrame, cols=("status",)):
    def style(v):
        c = STATUS_STYLE.get(str(v))
        return f"background-color: {c[0]}; color: {c[1]}; font-weight: 600" if c else ""
    present = [c for c in cols if c in df.columns]
    return df.style.map(style, subset=present) if present else df


def money(v, ccy: str = "") -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "—"
    return f"{v:,.2f}{(' ' + ccy) if ccy else ''}"


def header(title: str, lede: str, hero: bool = False):
    page_header(title, lede, hero)


def sidebar():
    with st.sidebar:
        st.html(f'<div class="twb-side-group">{GROUP_NAME}</div><div class="twb-side-rule"></div>'
                '<p class="twb-side-note">A fictional group with synthetic data, as of Thursday 10 December 2026.</p>')
        st.selectbox("Acting as", list(USERS), key="user",
                     format_func=lambda u: f"{USERS[u][0]}, {USERS[u][1]}", index=2)
        if st.button("Reset the scenario", use_container_width=True):
            reset()
            st.rerun()
        st.html('<p class="twb-side-by">Designed and built by<br><b>Aqib Ahmed</b></p>')


def acting_user() -> str:
    return st.session_state.get("user", "lina")
