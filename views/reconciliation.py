import altair as alt
import pandas as pd
import streamlit as st

from twb import recon
from views.common import acting_user, colour_status, header, wb

w = wb()
header("Reconciliation & GL",
       "Statement lines are matched to what treasury expected – sent payments, open receivables, treasury deals – "
       "through a rule cascade from strongest to weakest evidence. Bank-originated items auto-post. Everything "
       "reconciled produces balanced journals for the ERP.")

stats = w.recon_stats
c = st.columns(4)
c[0].metric("Statement lines", stats["total"])
c[1].metric("Reconciled automatically", stats["auto"])
c[2].metric("Exceptions", stats["exceptions"])
c[3].metric("Auto-reconciliation rate", f"{stats['rate']:.0%}")

rules = pd.DataFrame([{"rule": k, "lines": v} for k, v in sorted(stats["by_rule"].items())])
if not rules.empty:
    st.altair_chart(alt.Chart(rules).mark_bar(color="#1F4E79").encode(
        x=alt.X("lines:Q", title="Lines"), y=alt.Y("rule:N", sort=None, title=None, axis=alt.Axis(labelLimit=320)),
        tooltip=["rule", "lines"]).properties(height=200), use_container_width=True)
st.caption("R1 EndToEndId → R2 reference + amount → R3 amount + date window + counterparty similarity → "
           "R4 one receipt settling several invoices → R5 auto-post bank charges, profit and sweeps → exception.")

entries = w.all_entries()
df = pd.DataFrame([{"entry": e.entry_id, "account": e.acct_id, "date": e.value_date, "dir": e.cdi,
                    "amount": e.amount, "EndToEndId": e.e2e_id, "counterparty / narrative": e.counterparty or e.narrative,
                    "flow code": e.flow_code, "status": e.recon_status, "rule": e.recon_rule,
                    "matched to": e.matched_to} for e in entries])
st.dataframe(colour_status(df), hide_index=True, use_container_width=True, height=380,
             column_config={"amount": st.column_config.NumberColumn(format="localized")})

st.markdown("#### Exception queue")
exc = [e for e in entries if e.recon_status == "EXCEPTION"]
if not exc:
    st.success("No open exceptions.")
for e in exc:
    with st.expander(f"{e.entry_id} · {e.acct_id} · {e.cdi} {e.amount:,.2f} · {e.counterparty or e.narrative}"):
        st.write(e.recon_rule)
        sug = recon.suggestions(e, w.sc.expected)
        if sug:
            opts = {f"{x.item_id} · {x.counterparty} · {x.amount:,.2f} · score {s:.2f}": x.item_id for s, x in sug}
            pick = st.radio("Suggested open items", list(opts), key=f"r-{e.entry_id}")
            if st.button("Match manually", key=f"b-{e.entry_id}"):
                w.manual_match(e.entry_id, opts[pick], acting_user())
                st.rerun()
        else:
            st.caption("No plausible open item – investigate with the bank or business (possible unauthorised "
                       "debit, unapplied receipt or missing ERP document).")

if not w.next_day_loaded:
    st.info("Send payments from the Payment factory (or use 'Run the day' on the Overview) to receive tomorrow's "
            "debits and watch them reconcile – including banks that drop the EndToEndId.")

st.markdown("#### GL interface file")
jl = pd.DataFrame(w.journals())
if not jl.empty:
    tot_d, tot_c = jl["debit"].sum(), jl["credit"].sum()
    st.caption(f"{jl['journal'].nunique()} journals · debits {tot_d:,.2f} = credits {tot_c:,.2f} "
               f"({'balanced' if abs(tot_d - tot_c) < 0.01 else 'UNBALANCED'}) in transaction currencies.")
    st.dataframe(jl, hide_index=True, use_container_width=True, height=300)
    st.download_button("Download GL file (CSV)", jl.to_csv(index=False).encode(), "gl_interface.csv", "text/csv")
