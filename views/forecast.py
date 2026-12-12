import altair as alt
import pandas as pd
import streamlit as st

from twb import forecast
from views.common import header, wb

w = wb()
header("13-week cash forecast",
       "Direct-method forecast in SAR: probability-weighted customer milestones, AP, payroll (WPS), tax and "
       "government, debt service and equipment imports. Stress the receipts and watch headroom against the "
       "minimum buffer and undrawn facility.")

rows = w.cash_position()
opening = sum(r["projected_sar"] or 0 for r in rows)
c1, c2 = st.columns(2)
delay = c1.slider("Delay all customer receipts (weeks)", 0, 6, 0)
haircut = c2.slider("Haircut on receipts", 0, 50, 0, step=5, format="%d%%") / 100
df = forecast.build(w.as_of, opening, delay, haircut)

closing = df.loc["Closing cash"]
low = closing.min()
m = st.columns(4)
m[0].metric("Opening cash (SAR)", f"{opening / 1e6:,.1f} m")
m[1].metric("Lowest weekly closing", f"{low / 1e6:,.1f} m", help=f"Week of {closing.idxmin()}")
m[2].metric("Weeks below buffer", int((closing < forecast.MIN_BUFFER_SAR).sum()))
m[3].metric("Minimum headroom incl. RCF", f"{df.loc['Headroom incl. undrawn RCF'].min() / 1e6:,.1f} m")

chart = pd.DataFrame({"week": list(df.columns), "Closing cash": closing.values,
                      "Minimum buffer": df.loc["Minimum buffer"].values})
base = alt.Chart(chart).encode(x=alt.X("week:N", sort=None, title="Week starting (Sunday)",
                                       axis=alt.Axis(labelAngle=0, labelOverlap=True)))
st.altair_chart(
    base.mark_area(opacity=0.12, color="#1F4E79", interpolate="monotone").encode(y=alt.Y("Closing cash:Q", axis=alt.Axis(format="~s"),
                                                                 title="SAR")) +
    base.mark_line(color="#1F4E79", strokeWidth=2, interpolate="monotone",
                   point=alt.OverlayMarkDef(filled=True, size=36, color="#1F4E79")).encode(y="Closing cash:Q") +
    alt.Chart(pd.DataFrame({"buffer": [forecast.MIN_BUFFER_SAR]})).mark_rule(
        color="#C8A96A", strokeDash=[6, 4], size=1.5).encode(y="buffer:Q") +
    alt.Chart(pd.DataFrame({"buffer": [forecast.MIN_BUFFER_SAR], "t": ["Minimum buffer"]})).mark_text(
        align="left", dx=6, dy=-8, color="#7A5212", fontSize=12).encode(y="buffer:Q", text="t:N", x=alt.value(0)),
    use_container_width=True)

fmt = {c: st.column_config.NumberColumn(format="localized") for c in df.columns}
st.dataframe((df / 1).round(0), use_container_width=True, column_config=fmt)

st.markdown("#### Forecast accuracy over the last eight weeks")
v = forecast.variance_history(w.as_of)
acc = v.groupby("category")["accuracy"].mean().reset_index()
cc = st.columns(len(acc))
for i, r in acc.iterrows():
    cc[i].metric(r["category"], f"{r['accuracy']:.0%}")
st.altair_chart(alt.Chart(v).mark_bar().encode(
    x=alt.X("week:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("variance:Q", title="Actual − forecast (SAR)", axis=alt.Axis(format="~s")),
    color=alt.Color("category:N", scale=alt.Scale(range=["#1F4E79", "#C8A96A", "#6E8FAE", "#2E7D5B"]), title=None),
    tooltip=["week", "category", alt.Tooltip("forecast:Q", format=",.0f"), alt.Tooltip("actual:Q", format=",.0f")]),
    use_container_width=True)
st.caption("Accuracy = 1 − |actual − forecast| ÷ |actual|. The two receipt misses are delayed milestones – timing "
           "variances that a project-linked forecast (milestone dates from project controls) would reduce.")
