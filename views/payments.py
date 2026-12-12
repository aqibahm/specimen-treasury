import pandas as pd
import streamlit as st

from twb import pain001
from twb.refdata import ACCOUNTS, USERS, to_sar
from views.common import acting_user, colour_status, header, wb

w = wb()
header("Payment factory",
       "The ERP payment run enters the hub, is validated against payment controls, screened, risk-scored, routed "
       "through policy-based approvals with segregation of duties, formatted per bank and transmitted. Bank "
       "status returns as pain.002.")

ps = w.sc.payments
bens = w.sc.beneficiaries
counts = pd.Series([p.status for p in ps]).value_counts()
c = st.columns(6)
for i, s in enumerate(["PENDING APPROVAL", "APPROVED", "BLOCKED", "COMPLIANCE HOLD", "EXECUTED", "REJECTED BY BANK"]):
    c[i].metric(s.capitalize(), int(counts.get(s, 0)))

rows = []
for p in ps:
    b = bens[p.ben_id]
    rows.append({"payment": p.pay_id, "entity": p.entity, "debit account": p.debit_acct, "beneficiary": b.name,
                 "country": b.country, "amount": p.amount, "ccy": p.ccy, "SAR eq.": to_sar(p.amount, p.ccy),
                 "type": p.ptype, "requested": p.requested_date, "value date": p.execution_date,
                 "risk": p.risk_score, "approvals": f"{len(p.approvals)} (min {p.required_approvals})",
                 "status": p.status, "bank": f"{p.bank_status} {p.bank_reason}".strip(),
                 "findings": "; ".join(f"{r}" for s, r, _ in p.issues if s != "INFO")})
df = pd.DataFrame(rows)[["payment", "beneficiary", "amount", "ccy", "status", "value date", "risk", "approvals",
                         "bank", "findings", "entity", "debit account", "type", "requested", "SAR eq.", "country"]]
st.dataframe(colour_status(df), hide_index=True, use_container_width=True, height=420,
             column_config={"amount": st.column_config.NumberColumn(format="localized"),
                            "SAR eq.": st.column_config.NumberColumn(format="localized"),
                            "risk": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d")})

st.markdown("#### Inspect and approve")
user = acting_user()
st.caption(f"Acting as **{USERS[user][0]}** ({USERS[user][1]}). Change user in the sidebar to test segregation of duties.")
ids = [p.pay_id for p in ps]
deep = st.query_params.get("pay")
sel = st.selectbox("Payment", ids, index=ids.index(deep) if deep in ids else 0,
                   format_func=lambda x: f"{x} · {bens[next(p for p in ps if p.pay_id == x).ben_id].name} · "
                                         f"{next(p for p in ps if p.pay_id == x).status}")
p = next(x for x in ps if x.pay_id == sel)
b = bens[p.ben_id]
l, r = st.columns([3, 2])
with l:
    st.markdown(f"**{b.name}** · {b.town or '—'}, {b.country} · `{b.account}` · BIC `{b.bic}`  \n"
                f"{p.ccy} **{p.amount:,.2f}** from `{p.debit_acct}` ({ACCOUNTS[p.debit_acct].iban}) · "
                f"invoice `{p.invoice_ref}` · EndToEndId `{p.e2e_id}`  \n"
                f"Requested {p.requested_date:%a %d %b} → value date **{p.execution_date:%a %d %b}** · type {p.ptype}")
    for sev, rule, msg in p.issues or [("OK", "—", "No findings")]:
        {"ERROR": st.error, "HOLD": st.error, "RISK": st.warning, "WARN": st.warning}.get(sev, st.info)(
            f"**{rule}** · {msg}")
with r:
    st.markdown(f"**Risk score {p.risk_score}**")
    for reason in p.risk_reasons or ["No risk indicators"]:
        st.markdown(f"- {reason}")
    st.markdown(f"**Approval rule:** {p.required_approvals} approval(s)"
                + (f", at least one by {' or '.join(p.required_roles)}" if p.required_roles else "")
                + ("; risk hold: Group Treasurer must approve" if p.risk_score >= 50 else ""))
    for u, role, ts in p.approvals:
        st.markdown(f"- ✓ {USERS[u][0]} ({role}) · {ts:%H:%M:%S}")
    a1, a2 = st.columns(2)
    if a1.button("Approve", type="primary", use_container_width=True):
        ok, msg = w.approve(p.pay_id, user)
        (st.success if ok else st.error)(msg)
    if a2.button("Reject", use_container_width=True):
        ok, msg = w.reject(p.pay_id, user, "Rejected in workbench")
        (st.success if ok else st.error)(msg)

st.divider()
st.markdown("#### Format and transmit")
c1, c2, c3 = st.columns(3)
if c1.button("Approve all eligible (demo chain)", use_container_width=True):
    w.auto_approve_demo()
    st.rerun()
if c2.button("Generate bank files", use_container_width=True,
             disabled=not any(x.status == "APPROVED" for x in ps)):
    w.generate_files()
if c3.button("Send to banks", type="primary", use_container_width=True, disabled=not w.outbound or bool(w.bank_results)):
    w.send_to_banks()
    st.rerun()

if w.outbound:
    name = st.selectbox("Outbound file", list(w.outbound))
    content = w.outbound[name]
    if name.endswith(".xml"):
        for sev, rule, msg in pain001.lint(content, today=w.as_of):
            (st.success if sev == "OK" else st.error)(f"**{rule}** · {msg}")
    st.code(content.decode() if isinstance(content, bytes) else content,
            language="xml" if name.endswith(".xml") else None, line_numbers=True, height=420)
    st.download_button("Download", content, file_name=name)

if w.pain002:
    st.markdown("#### Bank status reports (pain.002)")
    res = pd.DataFrame(w.bank_results)[["msg_id", "e2e", "creditor", "amount", "ccy", "exec_date", "status", "reason"]]
    st.dataframe(res, hide_index=True, use_container_width=True)
    n = st.selectbox("pain.002 file", list(w.pain002))
    st.code(w.pain002[n].decode(), language="xml", line_numbers=True, height=320)
