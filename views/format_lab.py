from datetime import datetime

import pandas as pd
import streamlit as st

from twb import camt053, iban, mt940, pain001
from twb.refdata import ACCOUNTS
from views.common import header, wb

w = wb()
header("Format lab",
       "Hands-on tools for the formats a treasury integration lives on: convert MT940 to camt.053, see the "
       "MT101 → pain.001 field mapping, validate IBANs and BICs, check CBPR+ structured addresses and lint any "
       "pain.001.")

tab1, tab2, tab3, tab4 = st.tabs(["MT940 → camt.053", "Field mappings", "IBAN / BIC / address", "pain.001 lint"])

with tab1:
    sample = next(c for f, c in w.raw_files.values() if f == "MT940")
    txt = st.text_area("MT940 input", sample.split("\n-")[0] + "\n-", height=260)
    if st.button("Convert"):
        try:
            stmts = mt940.parse(txt, {a.iban: k for k, a in ACCOUNTS.items()})
            ibans = {s.acct_id: (ACCOUNTS[s.acct_id].iban if s.acct_id in ACCOUNTS else s.acct_id) for s in stmts}
            bics = {s.acct_id: (ACCOUNTS[s.acct_id].bic if s.acct_id in ACCOUNTS else "UNKNXXXX") for s in stmts}
            xml = camt053.write(stmts, ibans, bics, "CONV-0001", datetime.now().replace(microsecond=0))
            st.code(xml.decode(), language="xml", line_numbers=True, height=420)
            st.caption("Note what cannot be created: structured bank transaction codes and related-party names are "
                       "not present in MT940, so conversion cannot add the data camt.053 would carry natively.")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Parse error: {exc}")

with tab2:
    st.markdown("**MT940 → camt.053**")
    st.dataframe(pd.DataFrame([
        (":20:", "Stmt/Id", "Statement reference"), (":25:", "Stmt/Acct/Id/IBAN", "Account"),
        (":28C:", "Stmt/ElctrncSeqNb", "Sequence – gaps mean a missing statement"),
        (":60F:", "Bal[Tp/CdOrPrtry/Cd=OPBD]", "Opening booked"), (":61:", "Ntry", "One per movement"),
        (":61: sub-field 6 (e.g. NTRF)", "Ntry/BkTxCd (Domn/Fmly/SubFmlyCd)", "Structured in camt"),
        (":61: customer reference", "NtryDtls/TxDtls/Refs/EndToEndId", "Reconciliation key"),
        (":86:", "TxDtls/RltdPties, RmtInf, AddtlNtryInf", "Free text → structured"),
        (":62F:", "Bal[CLBD]", "Closing booked"), (":64:", "Bal[CLAV]", "Closing available")],
        columns=["MT940", "camt.053", "Note"]), hide_index=True, use_container_width=True)
    st.markdown("**MT101 → pain.001**")
    st.dataframe(pd.DataFrame([
        (":20:", "GrpHdr/MsgId, PmtInf/PmtInfId"), (":28D:", "(file-level batching)"),
        (":50H:", "PmtInf/Dbtr + DbtrAcct"), (":30:", "PmtInf/ReqdExctnDt (Dt in .09)"),
        (":21:", "CdtTrfTxInf/PmtId/InstrId + EndToEndId"), (":32B:", "Amt/InstdAmt @Ccy"),
        (":57A:", "CdtrAgt/FinInstnId/BICFI (BIC in .03)"), (":59:", "Cdtr (+ structured PstlAdr) + CdtrAcct"),
        (":70:", "RmtInf/Ustrd or Strd"), (":71A: OUR/SHA/BEN", "ChrgBr DEBT/SHAR/CRED")],
        columns=["MT101", "pain.001"]), hide_index=True, use_container_width=True)
    st.markdown("**pain.001.001.03 vs .09 – differences handled by the generator**")
    st.dataframe(pd.DataFrame([
        ("ReqdExctnDt", "<ReqdExctnDt>2026-12-10</ReqdExctnDt>", "<ReqdExctnDt><Dt>2026-12-10</Dt></ReqdExctnDt>"),
        ("Agent BIC", "<BIC>", "<BICFI>"), ("UETR", "not available", "<PmtId><UETR> for cross-border tracking"),
        ("Address", "PstlAdr (structured optional)", "Richer structured PstlAdr; CBPR+ requires TwnNm + Ctry")],
        columns=["Element", ".001.03", ".001.09"]), hide_index=True, use_container_width=True)

with tab3:
    c1, c2 = st.columns(2)
    v = c1.text_input("IBAN", ACCOUNTS["EPC-ALPHA-SAR"].iban)
    ok, why = iban.validate(v)
    (c1.success if ok else c1.error)(f"{iban.pretty(v)} — {'valid (mod-97 = 1)' if ok else why}")
    bic = c2.text_input("BIC", "ALPHSAR0")
    (c2.success if iban.validate_bic(bic) else c2.error)("BIC format valid" if iban.validate_bic(bic) else "Invalid BIC")
    st.markdown("**CBPR+ structured-address check (from 14 Nov 2026)**")
    rows = []
    for b in w.sc.beneficiaries.values():
        cross = b.country != "SA"
        rows.append({"beneficiary": b.name, "country": b.country, "town": b.town or "", "street": b.street or "",
                     "cross-border": cross,
                     "CBPR+ ready": (not cross) or bool(b.town and b.country)})
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.caption(f"{(~df['CBPR+ ready']).sum()} beneficiary record(s) need cleansing before cross-border payments.")

with tab4:
    up = st.file_uploader("Upload a pain.001 (.xml)", type=["xml"])
    data = up.getvalue() if up else (next(iter(v for k, v in w.outbound.items() if k.endswith(".xml")), None))
    if data is None:
        st.info("Upload a file, or generate bank files in the Payment factory to lint one.")
    else:
        for sev, rule, msg in pain001.lint(data, today=w.as_of):
            (st.success if sev == "OK" else st.error)(f"**{rule}** · {msg}")
        st.code(data.decode()[:6000], language="xml", line_numbers=True, height=360)
