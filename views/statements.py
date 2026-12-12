import pandas as pd
import streamlit as st

from twb import statement_checks
from twb.refdata import ACCOUNTS
from views.common import colour_status, header, wb

w = wb()
header("Bank statements",
       "Prior-day statements arrive in each bank's format. Every file is parsed into one canonical model, "
       "checked (balance arithmetic, sequence, currency, account master) and categorised before anyone trusts it.")

log = pd.DataFrame([{k: v for k, v in r.items() if k != "findings"} | {"findings": "; ".join(m for _, m in r["findings"])}
                    for r in w.import_log])
c = st.columns(4)
c[0].metric("Files received", len(w.raw_files))
c[1].metric("Statements accepted", int((log["status"] != "REJECTED").sum()))
c[2].metric("With warnings", int((log["status"] == "ACCEPTED WITH WARNINGS").sum()))
c[3].metric("Rejected", int((log["status"] == "REJECTED").sum()))

st.markdown("#### Import log")
st.dataframe(colour_status(log[["file", "format", "account", "seq", "date", "entries", "opening", "closing",
                                "status", "findings"]]), hide_index=True, use_container_width=True,
             column_config={"opening": st.column_config.NumberColumn(format="localized"),
                            "closing": st.column_config.NumberColumn(format="localized")})
for r in w.import_log:
    for sev, msg in r["findings"]:
        (st.error if sev == "ERROR" else st.warning)(f"**{r['account']}** — {msg}")

st.markdown("#### Raw files as received")
name = st.selectbox("File", list(w.raw_files))
fmt, content = w.raw_files[name]
st.code(content if isinstance(content, str) else content.decode(), language="xml" if fmt != "MT940" else None,
        line_numbers=True, height=380)
st.download_button("Download file", content if isinstance(content, (bytes, str)) else str(content), file_name=name)

st.markdown("#### Normalised entries")
rows = []
for s in w.statements:
    for e in s.entries:
        rows.append({"account": e.acct_id, "date": e.value_date, "dir": e.cdi, "amount": e.amount,
                     "ccy": s.ccy, "bank ref": e.bank_ref, "BTC": "/".join(x for x in (e.btc_domain, e.btc_family,
                                                                                         e.btc_subfamily) if x),
                     "MT type": e.mt_type, "EndToEndId": e.e2e_id, "counterparty": e.counterparty,
                     "narrative": e.narrative or e.remittance, "flow code": e.flow_code, "rule": e.category_rule,
                     "source": s.source_format})
df = pd.DataFrame(rows)
acct = st.multiselect("Filter accounts", sorted(df["account"].unique()))
st.dataframe(df[df["account"].isin(acct)] if acct else df, hide_index=True, use_container_width=True,
             column_config={"amount": st.column_config.NumberColumn(format="localized")})
st.info("camt.053 lines are categorised by their structured bank transaction code (Domain/Family/Sub-family); "
        "MT940 lines fall back to the :61: transaction type and narrative rules — one practical reason to move "
        "banks to camt.053.")

st.markdown("#### Try your own file")
up = st.file_uploader("Upload an MT940 (.txt/.sta) or camt.053 (.xml) – processed locally in this session",
                      type=["txt", "sta", "xml", "940"])
if up is not None:
    data = up.getvalue()
    fmt = "camt.053" if data.lstrip().startswith(b"<") else "MT940"
    try:
        stmts = w.parse_file(up.name, fmt, data)
        for s in stmts:
            st.markdown(f"**{s.acct_id}** · {fmt} · seq {s.seq_no} · {s.stmt_date} · {len(s.entries)} entries · "
                        f"opening {s.opening:,.2f} → closing {s.closing:,.2f} {s.ccy}")
            for sev, msg in statement_checks.validate(s) or [("OK", "Balance arithmetic and account checks passed")]:
                {"ERROR": st.error, "WARN": st.warning}.get(sev, st.success)(msg)
            st.dataframe(pd.DataFrame([vars(e) for e in s.entries]), hide_index=True, use_container_width=True)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not parse file: {exc}")
