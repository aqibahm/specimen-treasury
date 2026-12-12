import altair as alt
import pandas as pd
import streamlit as st

from twb.refdata import ENTITIES
from views.common import acting_user, colour_status, header, wb

w = wb()
header("Cash position",
       "Today's position per account: prior-day closing booked balance, plus today's expected receipts, minus "
       "released and pending payments, against each account's minimum balance. Group view in SAR.")

df = pd.DataFrame(w.cash_position())
group_sar = df["projected_sar"].sum()
c = st.columns(4)
c[0].metric("Group projected cash (SAR)", f"{group_sar / 1e6:,.1f} m")
c[1].metric("Accounts reporting", f"{(df['status'] == 'Reported').sum()} / {len(df)}")
c[2].metric("Accounts below minimum", int((df["headroom"] < 0).sum()))
c[3].metric("Trapped cash (SAR)", f"{df.loc[df['trapped'] != '', 'projected_sar'].sum() / 1e6:,.1f} m",
            help="Cash in the project SPV cannot be swept without lender consent")

show = df[["entity", "account", "ccy", "status", "opening", "inflows", "released_out", "pending_out",
           "projected_after_pending", "min_balance", "headroom", "projected_sar", "trapped"]]
st.dataframe(colour_status(show), hide_index=True, use_container_width=True,
             column_config={k: st.column_config.NumberColumn(format="localized") for k in
                            ["opening", "inflows", "released_out", "pending_out", "projected_after_pending",
                             "min_balance", "headroom", "projected_sar"]})

ent = df.dropna(subset=["projected_sar"]).groupby("entity", as_index=False)["projected_sar"].sum()
ent["entity name"] = ent["entity"].map(lambda e: ENTITIES[e].name)
st.altair_chart(alt.Chart(ent).mark_bar(color="#1F4E79").encode(
    x=alt.X("projected_sar:Q", title="Projected cash (SAR)", axis=alt.Axis(format="~s")),
    y=alt.Y("entity name:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
    tooltip=["entity name", alt.Tooltip("projected_sar:Q", format=",.0f")]).properties(height=220),
    use_container_width=True)

st.markdown("#### Sweep and funding proposals")
st.caption("Rules: fund deficits from the entity's header account (else an intercompany loan from the group "
           "header); sweep large surpluses from Saudi entity headers to the group header; never move trapped cash; "
           "chase banks where the statement is missing.")
props = pd.DataFrame(w.proposals())
st.dataframe(props, hide_index=True, use_container_width=True,
             column_config={"amount": st.column_config.NumberColumn(format="localized")})
if st.button("Execute funding proposals as book transfers", type="primary"):
    done = w.execute_funding(acting_user())
    st.success(f"{len(done)} book transfer(s) executed and logged." if done else "Nothing to fund.")
    st.rerun()
if w.intraday:
    st.markdown("**Intraday book transfers executed:** " +
                ", ".join(f"{a} {v:+,.0f}" for a, v in w.intraday.items()))
