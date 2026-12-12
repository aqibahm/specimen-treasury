import pandas as pd
import streamlit as st

from twb.refdata import FLOW_CODES
from views.common import header

header("Design artefacts",
       "The business-analysis layer behind the build: interface catalogue, requirements traceability to "
       "automated tests, and the flow-code design that drives cash position, forecast and GL.")

st.markdown("#### Interface catalogue")
st.dataframe(pd.DataFrame([
    ("IF-01", "ERP → TMS", "AP payment run", "pain.001.001.09 (or CSV) via SFTP / API", "Per run, cut-off driven",
     "Control totals, duplicate check, idempotent file IDs"),
    ("IF-02", "TMS → Bank", "Payment instruction", "pain.001 .03/.09 · MT101 legacy", "Per batch",
     "PGP/TLS, unique MsgId, CBPR+ address"),
    ("IF-03", "Bank → TMS", "Payment status", "pain.002", "Event", "Map RJCT reasons; alert ≥ SAR 1m"),
    ("IF-04", "Bank → TMS", "Prior-day statement", "camt.053 · MT940", "Daily by 07:30 AST",
     "Balance + sequence checks; missing-file alert"),
    ("IF-05", "Bank → TMS", "Intraday report", "camt.052 · MT942", "Hourly", "Not booked; position only"),
    ("IF-06", "TMS → ERP", "Payment status", "API / file", "Event", "Reopen invoices on rejection"),
    ("IF-07", "TMS → ERP", "GL journals", "CSV / API", "Daily", "Balanced; entity + GL mapping"),
    ("IF-08", "ERP → TMS", "Open AP/AR for forecast", "CSV / API", "Daily", "Mapped to flow codes"),
    ("IF-09", "Market data → TMS", "FX and rates", "Provider feed", "Daily 16:00", "Single rate source"),
], columns=["ID", "Direction", "Content", "Format / channel", "Frequency", "Key rules"]),
    hide_index=True, use_container_width=True)

st.markdown("#### Requirements traceability")
st.dataframe(pd.DataFrame([
    ("FR-STM-01", "Reject statements whose balances do not reconcile", "statement_checks.validate",
     "test_planted_statement_problems"),
    ("FR-STM-02", "Warn on sequence gaps", "statement_checks.validate", "test_planted_statement_problems"),
    ("FR-STM-03", "Parse MT940 and camt.053 into one model", "mt940 / camt053", "test_mt940_round_trip, test_camt053_round_trip"),
    ("FR-PAY-01", "Block invalid IBANs", "controls.validate_run R01", "test_iban_*, test_planted_payment_problems"),
    ("FR-PAY-02", "Block cross-border creditors without structured address", "R03", "test_planted_payment_problems"),
    ("FR-PAY-03", "Prevent duplicate payments", "R04 + lint DUPLICATE_*", "test_planted_payment_problems"),
    ("FR-PAY-04", "Roll value dates over KSA weekend and currency holidays", "bizcal", "test_ksa_weekend_and_usd_calendar"),
    ("FR-PAY-05", "Respect cut-off times", "bizcal.execution_date", "test_cutoff_moves_value_date"),
    ("FR-PAY-06", "Enforce SoD and approval tiers", "controls.approve", "test_segregation_of_duties"),
    ("FR-PAY-07", "Generate structurally valid pain.001", "pain001.build / lint", "test_pain001_lint_passes_and_catches_errors"),
    ("FR-PAY-08", "Process pain.002 rejections", "banksim / engine", "test_full_lifecycle"),
    ("FR-REC-01", "Match one receipt to several invoices", "recon R4", "test_one_to_many_receipt"),
    ("FR-REC-02", "Produce balanced journals", "accounting.journals", "test_full_lifecycle"),
    ("FR-FX-01", "Price forwards by interest rate parity", "fx.forward", "test_forward_interest_rate_parity"),
], columns=["Requirement", "Description", "Implemented in", "Automated test"]), hide_index=True, use_container_width=True)

st.markdown("#### Flow-code design")
st.dataframe(pd.DataFrame([{"code": k, "name": v[0], "direction": v[1], "GL account": v[2], "forecast bucket": v[3]}
                           for k, v in FLOW_CODES.items()]), hide_index=True, use_container_width=True)
st.caption("A lean, group-wide category list is one of the most consequential design decisions: it drives the cash "
           "position layout, forecast buckets, variance analysis, reconciliation defaults and GL postings.")
