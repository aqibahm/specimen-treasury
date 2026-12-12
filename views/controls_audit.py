import pandas as pd
import streamlit as st

from twb.refdata import APPROVAL_MATRIX, POLICY, USERS
from views.common import header, wb

w = wb()
header("Controls & audit",
       "The control framework the hub enforces, who may do what, and an immutable trail of every action – the "
       "evidence internal audit and the external auditor will ask for.")

st.markdown("#### Control matrix")
controls = [
    ("C01", "Statement completeness", "Sequence-number and missing-statement checks per account", "Preventive",
     "Import log, alerts"),
    ("C02", "Statement integrity", "Opening + entries = closing; currency and account-master checks", "Preventive",
     "Rejected imports"),
    ("C03", "Valid identifiers", "IBAN mod-97, BIC format, account master validation", "Preventive", "R01, R02, R05"),
    ("C04", "CBPR+ compliance", "Structured town + country for cross-border creditors", "Preventive", "R03"),
    ("C05", "Duplicate prevention", "Beneficiary + amount + invoice within run and history; unique MsgId/E2E",
     "Preventive", "R04, lint"),
    ("C06", "Sanctions screening", "Fuzzy name screening; compliance hold", "Preventive", "R08"),
    ("C07", "Fraud risk scoring", "Explainable score; hold ≥ threshold needs Group Treasurer", "Preventive", "R09"),
    ("C08", "Segregation of duties", "Creator ≠ approver; beneficiary-change maker ≠ approver; no double approval",
     "Preventive", "Approval log"),
    ("C09", "Delegation of authority", "Approval tiers by SAR equivalent", "Preventive", "Approval matrix"),
    ("C10", "File integrity", "System-generated files, XSD-style lint, no manual editing, control totals",
     "Preventive", "Lint results"),
    ("C11", "Bank status follow-up", "pain.002 statuses tracked; rejections returned to ERP", "Detective",
     "Status log"),
    ("C12", "Daily reconciliation", "Rule cascade; exception queue; clearing accounts", "Detective", "Recon stats"),
    ("C13", "Deal confirmation", "Bank confirmations matched to captured deals", "Detective", "FX page"),
    ("C14", "Audit trail", "Every action timestamped with user and object", "Detective", "Audit log"),
]
st.dataframe(pd.DataFrame(controls, columns=["ID", "Control", "How it is enforced", "Type", "Evidence"]),
             hide_index=True, use_container_width=True)

l, r = st.columns(2)
with l:
    st.markdown("#### Approval matrix (SAR equivalent)")
    st.dataframe(pd.DataFrame([{"from SAR": f"{lo:,.0f}", "approvals": n, "at least one of": ", ".join(roles)}
                               for lo, n, roles in APPROVAL_MATRIX]), hide_index=True, use_container_width=True)
    st.caption(f"Risk score ≥ {POLICY['risk_hold_score']} adds one approval by the Group Treasurer. "
               f"Bank-detail changes inside {POLICY['bank_change_cooling_days']} days score +50.")
with r:
    st.markdown("#### Access matrix")
    funcs = ["Create payment", "Approve payment", "Change beneficiary", "Configure workflow", "View all entities"]
    grid = {
        "Treasury Analyst": ["✓", "✓", "✓", "", "✓"], "Treasury Manager": ["✓", "✓", "", "", "✓"],
        "Group Treasurer": ["", "✓", "", "", "✓"], "Group CFO": ["", "✓", "", "", "✓"],
        "AP Specialist": ["✓ (ERP)", "", "✓ (ERP)", "", ""], "System Administrator": ["", "", "", "✓", ""],
    }
    st.dataframe(pd.DataFrame(grid, index=funcs).T, use_container_width=True)
    st.caption("The administrator configures but cannot move money – a classic SoD requirement for SaaS TMS.")

st.markdown("#### Audit trail")
a = pd.DataFrame([{"time": e.ts, "user": USERS.get(e.user, (e.user,))[0], "action": e.action, "object": e.obj,
                   "detail": e.detail} for e in w.audit])
act = st.multiselect("Filter actions", sorted(a["action"].unique()))
st.dataframe(a[a["action"].isin(act)] if act else a, hide_index=True, use_container_width=True, height=380)
st.download_button("Download audit trail (CSV)", a.to_csv(index=False).encode(), "audit_trail.csv", "text/csv")
