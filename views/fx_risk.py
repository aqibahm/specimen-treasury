import altair as alt
import pandas as pd
import streamlit as st

from twb import fx
from twb.refdata import MM_RATES, POLICY
from views.common import header, wb

w = wb()
header("FX exposure & hedging",
       "Interest-rate-parity forwards, exposure versus hedge coverage against treasury policy, and mark-to-market "
       "of open deals (conventional and wa'd-based Sharia-compliant forwards). Market data is illustrative.")

st.markdown("#### Forward calculator")
c = st.columns(4)
base = c[0].selectbox("Base", ["EUR", "GBP", "CNY", "USD", "AED"], index=0)
quote = c[1].selectbox("Quote", ["USD", "SAR", "EUR", "CNY"], index=0)
days = c[2].slider("Days", 1, 365, 90)
s, f = fx.spot(base, quote), fx.forward(base, quote, days)
c[3].metric(f"{base}/{quote} forward", f"{f:.5f}", f"{fx.forward_points(base, quote, days):+.1f} pts vs spot {s:.5f}")
st.latex(r"F = S \times \frac{1 + r_{quote}\,\tfrac{d}{basis}}{1 + r_{base}\,\tfrac{d}{basis}} = "
         + f"{s:.5f}" + r"\times\frac{1+" + f"{MM_RATES[quote]:.3f}" + r"\cdot\frac{" + str(days) + r"}{360}}{1+"
         + f"{MM_RATES[base]:.3f}" + r"\cdot\frac{" + str(days) + r"}{360}} = " + f"{f:.5f}")

st.markdown("#### Exposure vs hedge coverage")
cov = fx.coverage(w.sc.deals, w.as_of)
st.caption(f"Policy: hedge {POLICY['hedge_ratio_0_3m']:.0%} of exposures 0–3 months out, "
           f"{POLICY['hedge_ratio_3_6m']:.0%} at 3–6 months, {POLICY['hedge_ratio_6_12m']:.0%} at 6–12 months. "
           "USD and AED are pegged to SAR and exempt.")
ccy = st.radio("Currency", sorted(cov["ccy"].unique()), horizontal=True, index=1)
d = cov[cov["ccy"] == ccy].copy()
d["policy amount"] = d["policy"] * d["exposure"]
long = d.melt(id_vars=["month"], value_vars=["exposure", "hedged", "policy amount"])
st.altair_chart(alt.Chart(long).mark_bar().encode(
    x=alt.X("month:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset="variable:N",
    y=alt.Y("value:Q", title=ccy, axis=alt.Axis(format="~s")),
    color=alt.Color("variable:N", scale=alt.Scale(range=["#C8A96A", "#1F4E79", "#B4CADD"]), title=None),
    tooltip=["month", "variable", alt.Tooltip("value:Q", format=",.0f")]).properties(height=280),
    use_container_width=True)
gaps = cov[cov["gap_to_policy"] > 0]
st.dataframe(gaps[["ccy", "month", "months_ahead", "exposure", "hedged", "coverage", "policy", "gap_to_policy"]],
             hide_index=True, use_container_width=True,
             column_config={"coverage": st.column_config.NumberColumn(format="percent"),
                            "policy": st.column_config.NumberColumn(format="percent"),
                            "exposure": st.column_config.NumberColumn(format="localized"),
                            "hedged": st.column_config.NumberColumn(format="localized"),
                            "gap_to_policy": st.column_config.NumberColumn("hedge needed to reach policy", format="%.0f")})

st.markdown("#### Open deals – mark-to-market")
m = fx.mtm(w.sc.deals, w.as_of)
st.dataframe(m, hide_index=True, use_container_width=True,
             column_config={"mtm_sar": st.column_config.NumberColumn("MtM (SAR)", format="%.0f"),
                            "market_forward": st.column_config.NumberColumn(format="%.5f"),
                            "contract_rate": st.column_config.NumberColumn(format="%.5f")})
for _, r in m[~m["confirmed"]].iterrows():
    st.warning(f"**{r['deal']}** with {r['counterparty']} has no matched bank confirmation (MT300 / platform). "
               "Confirmation matching is a key front-to-back-office control – chase before value date.")
st.caption(f"Total MtM: SAR {m['mtm_sar'].sum():,.0f}. MtM = notional × (market forward − contract rate), "
           "discounted to today and converted to SAR.")
