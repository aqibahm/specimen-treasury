from collections import Counter

import pandas as pd
import streamlit as st

from twb.refdata import ACCOUNTS, BANKS, ENTITIES, GROUP_NAME
from views.common import header, wb
from views.theme import architecture, day_rail

w = wb()
ps = w.sc.payments
status = Counter(p.status for p in ps)
k = w.kpis()

top, action = st.columns([5, 1.35], vertical_alignment="bottom")
with top:
    header("Treasury Integration Workbench",
           f"A working model of a Kyriba-style treasury hub for {GROUP_NAME}, a fictional Saudi group. "
           "It takes bank statements in, runs controlled payments out in ISO 20022, and reconciles, forecasts and "
           "manages FX risk in between.", hero=True)
with action:
    ran = w.next_day_loaded
    if st.button("Day complete" if ran else "Run the day", type="primary", use_container_width=True,
                 icon=":material/check:" if ran else None,
                 disabled=ran, help="Approve, fund and send the payments, receive bank status and reconcile"):
        with st.spinner("Approving, funding, sending and reconciling…"):
            w.run_end_to_end()
        st.rerun()

# ---- the treasury day: one row, live state -------------------------------------------------------
reported = len({s.acct_id for s in w.statements})
group_sar = pd.DataFrame(w.cash_position())["projected_sar"].sum()  # same basis as the cash page
transfers = sum(e.action == "BOOK_TRANSFER" for e in w.audit)
pending = status["PENDING APPROVAL"]
approved = sum(status[s] for s in ("APPROVED", "SENT", "EXECUTED", "REJECTED BY BANK"))
stopped = status["BLOCKED"] + status["COMPLIANCE HOLD"]
rejected = status["REJECTED BY BANK"]
journals = pd.DataFrame(w.journals())["journal"].nunique() if w.next_day_loaded else 0

stops = [
    dict(time="07:00", name="Statements", detail=f"{reported} of {len(ACCOUNTS)} accounts reported", done=True),
    dict(time="08:30", name="Cash position", detail=f"SAR {group_sar / 1e6:,.1f} m across the group", done=True),
    dict(time="09:30", name="Payment run", detail=f"{len(ps)} checked, {stopped} stopped", done=True),
    dict(time="10:30", name="Funding", detail=(f"{transfers} book transfer" + ("s" if transfers > 1 else "")) if transfers else "Transfers proposed",
         done=transfers > 0),
    dict(time="11:30", name="Approvals", detail=f"{approved} approved" if not pending else f"{pending} awaiting approval",
         done=pending == 0),
    dict(time="13:00", name="To the banks", detail=f"{len(w.outbound)} pain.001 files" if w.bank_results
         else "pain.001 files", done=bool(w.bank_results)),
    dict(time="14:30", name="Bank status", detail=f"{rejected} rejected by banks" if w.pain002 else "pain.002 reports",
         done=bool(w.pain002)),
    dict(time="16:30", name="Reconciliation", detail=f"{k['auto_recon']:.0%} matched automatically",
         done=w.next_day_loaded),
    dict(time="17:30", name="Ledger", detail=f"{journals} balanced journals" if journals else "Journals to the ERP",
         done=w.next_day_loaded),
]
first_open = next((i for i, s in enumerate(stops) if not s["done"]), None)
for i, s in enumerate(stops):
    s["state"] = "done" if s["done"] else ("now" if i == first_open else "next")
day_rail(stops)
st.html('<p class="rail-note">Times follow a typical working day in Riyadh. Each stage updates as you work.</p>')

# ---- the numbers a treasurer checks first ---------------------------------------------------------
c = st.columns(6)
c[0].metric("Statement receipt", f"{k['statement_receipt']:.0%}", help="Accounts with a valid prior-day statement")
c[1].metric("Auto-reconciled", f"{k['auto_recon']:.0%}", help="Statement lines matched without a person")
c[2].metric("Straight-through", f"{k['stp']:.0%}", help="Payments with no control finding")
c[3].metric("Bank rejections", f"{k['bank_rejections']:.0%}", help="Share of sent payments rejected in pain.002")
c[4].metric("Blocked by controls", k["blocked"])
c[5].metric("Compliance holds", k["held"])

st.write("")
st.html(
    '<div class="twb-panel twb-band">'
    "<div><h5>Thursday 10 December 2026</h5><p>Yesterday's statements have arrived from five banks in two formats, and "
    "25 payments from the SAP payment run are waiting for approval.</p></div>"
    "<div><h5>Problems on purpose</h5><p>Bad IBANs, a duplicate invoice, a changed bank account and a watch-list near "
    "match are planted so the controls have something to catch. The Saudi weekend and the US dollar calendar move "
    "some value dates.</p></div>"
    "<div><h5>Run the day, or step through it</h5><p>Run the day approves, funds and sends the payments, takes back the "
    "banks' status reports and reconciles tomorrow's debits. Each page also works on its own.</p></div></div>")
st.page_link("views/whitepaper.py", label="Read the technical white paper", icon=":material/menu_book:")

st.markdown("#### How the pieces connect")
architecture()

st.markdown("#### What the controls should catch")
st.dataframe(pd.DataFrame([{"Object": o, "Planted problem": v} for o, v in w.sc.planted.items()]),
             hide_index=True, use_container_width=True)

st.markdown("#### Reference data")
t1, t2, t3 = st.tabs(["Entities", "Banks", "Accounts"])
t1.dataframe(pd.DataFrame([vars(e) for e in ENTITIES.values()]), hide_index=True, use_container_width=True)
t2.dataframe(pd.DataFrame([vars(b) for b in BANKS.values()]), hide_index=True, use_container_width=True)
t3.dataframe(pd.DataFrame([vars(a) for a in ACCOUNTS.values()]), hide_index=True, use_container_width=True)
