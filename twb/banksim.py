"""A deterministic bank simulator: receives pain.001, returns pain.002, and books executed payments
onto the next statement. It lets the full payment lifecycle be demonstrated without a real bank."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

from lxml import etree

from . import pain001
from .models import Beneficiary, Entry

REASONS = {
    "AC01": "Incorrect account number",
    "AC04": "Closed account number",
    "AM04": "Insufficient funds",
    "DU01": "Duplicate message ID",
    "RR03": "Missing creditor name or address",
    "FF01": "Invalid file format",
}


def _el(parent, tag, text=None):
    e = etree.SubElement(parent, tag)
    if text is not None:
        e.text = str(text)
    return e


def process(xml: bytes, beneficiaries_by_acct: dict[str, Beneficiary], available: dict[str, float],
            seen_msg_ids: set[str], created: datetime, today: date | None = None) -> tuple[bytes, list[dict]]:
    """Return (pain.002 bytes, per-transaction results)."""
    txs = pain001.parse_transactions(xml)
    msg_id = txs[0]["msg_id"] if txs else "EMPTY"
    results = []
    lint = [x for x in pain001.lint(xml) if x[0] == "ERROR"]
    file_reject = None
    if msg_id in seen_msg_ids:
        file_reject = "DU01"
    elif lint:
        file_reject = "FF01"
    remaining = dict(available)
    for t in txs:
        if file_reject:
            status, reason = "RJCT", file_reject
        else:
            ben = beneficiaries_by_acct.get(t["creditor_acct"])
            status, reason = "ACSP", ""
            if ben is not None and ben.bank_status == "CLOSED":
                status, reason = "RJCT", "AC04"
            elif ben is not None and ben.bank_status == "UNKNOWN":
                status, reason = "RJCT", "AC01"
            elif today and date.fromisoformat(t["exec_date"]) > today:
                status, reason = "ACCP", ""          # forward-dated: warehoused, funds checked on the day
            elif remaining.get(t["debtor_iban"], 0) < t["amount"]:
                status, reason = "RJCT", "AM04"
            else:
                remaining[t["debtor_iban"]] = remaining.get(t["debtor_iban"], 0) - t["amount"]
        results.append({**t, "status": status, "reason": reason})

    root = etree.Element("Document", nsmap={None: "urn:iso:std:iso:20022:tech:xsd:pain.002.001.10"})
    rpt = _el(root, "CstmrPmtStsRpt")
    gh = _el(rpt, "GrpHdr")
    _el(gh, "MsgId", f"STS-{msg_id}"[:35])
    _el(gh, "CreDtTm", created.isoformat(timespec="seconds"))
    og = _el(rpt, "OrgnlGrpInfAndSts")
    _el(og, "OrgnlMsgId", msg_id)
    _el(og, "OrgnlMsgNmId", etree.QName(etree.fromstring(xml)).namespace.rsplit(":", 1)[-1])
    n_rj = sum(r["status"] == "RJCT" for r in results)
    _el(og, "GrpSts", "RJCT" if n_rj == len(results) else ("PART" if n_rj else
                                                          ("ACSP" if any(r["status"] == "ACSP" for r in results) else "ACCP")))
    if file_reject:
        _el(_el(_el(og, "StsRsnInf"), "Rsn"), "Cd", file_reject)
    by_pi = defaultdict(list)
    for r in results:
        by_pi[r["pmt_inf_id"]].append(r)
    for pi_id, rs in by_pi.items():
        op = _el(rpt, "OrgnlPmtInfAndSts")
        _el(op, "OrgnlPmtInfId", pi_id)
        for r in rs:
            tx = _el(op, "TxInfAndSts")
            _el(tx, "OrgnlInstrId", r["instr_id"])
            _el(tx, "OrgnlEndToEndId", r["e2e"])
            _el(tx, "TxSts", r["status"])
            if r["reason"]:
                sri = _el(tx, "StsRsnInf")
                _el(_el(sri, "Rsn"), "Cd", r["reason"])
                _el(sri, "AddtlInf", REASONS.get(r["reason"], ""))
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True), results


def parse_pain002(xml: bytes) -> dict[str, tuple[str, str]]:
    """Return {EndToEndId: (status, reason)}."""
    root = etree.fromstring(xml)
    out = {}
    for tx in root.iter():
        if isinstance(tx.tag, str) and etree.QName(tx).localname == "TxInfAndSts":
            vals = {etree.QName(c).localname: c for c in tx.iter() if isinstance(c.tag, str)}
            e2e = vals["OrgnlEndToEndId"].text
            st = vals["TxSts"].text
            rsn = vals["Cd"].text if "Cd" in vals else ""
            out[e2e] = (st, rsn)
    return out


def book_executed(results: list[dict], iban_to_acct: dict[str, str], exec_date: date, carries_e2e: dict[str, bool],
                  start_ref: int = 7000) -> list[Entry]:
    """Turn accepted transactions into next-day statement debits (some banks drop the EndToEndId)."""
    entries = []
    due = [r for r in results if r["status"] == "ACSP" and date.fromisoformat(r["exec_date"]) <= exec_date]
    for i, r in enumerate(due):
        acct = iban_to_acct[r["debtor_iban"]]
        keep = carries_e2e.get(acct, True)
        entries.append(Entry(acct_id=acct, booking_date=exec_date, value_date=exec_date, amount=r["amount"],
                             cdi="DBIT", bank_ref=f"FT{exec_date:%y%j}{start_ref + i}",
                             btc_domain="PMNT", btc_family="ICDT",
                             btc_subfamily="XBCT" if r["ccy"] not in ("SAR",) else "DMCT",
                             mt_type="NTRF", e2e_id=r["e2e"] if keep else "",
                             counterparty=r["creditor"], remittance=r["remittance"] if keep else "",
                             narrative=f"TRF TO {r['creditor']} {r['remittance'][:30]}"))
    return entries
