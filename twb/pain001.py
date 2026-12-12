"""pain.001 (CustomerCreditTransferInitiation) builder for versions .001.03 and .001.09, plus a
structural 'lint' that applies the rules a bank's XSD and usage guidelines would enforce.

Production systems should additionally validate against the official ISO 20022 XSD and each
bank's implementation guide; the lint here makes those rules explicit and testable.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from lxml import etree

from . import iban as ibanlib
from .bizcal import CCY_COUNTRY
from .models import Beneficiary, Payment
from .refdata import ACCOUNTS, BANKS, ENTITIES

CATEGORY_PURPOSE = {"PAY-SUPP": "SUPP", "PAY-SUBC": "SUPP", "PAY-PAYR": "SALA", "PAY-GOV": "GOVT",
                    "IC-SWEEP": "INTC", "TRS-FX": "TREA", "TRS-DEP": "TREA", "FIN-DEBT": "LOAN"}

ENTITY_ADDR = {"SA": "Riyadh", "AE": "Sharjah", "GB": "Aberdeen"}


def _el(parent, tag, text=None, **attrib):
    e = etree.SubElement(parent, tag, **attrib)
    if text is not None:
        e.text = str(text)
    return e


def is_cross_border(p: Payment, ben: Beneficiary) -> bool:
    debit_country = ENTITIES[ACCOUNTS[p.debit_acct].entity].country
    return ben.country != debit_country or CCY_COUNTRY.get(p.ccy) != debit_country


def build(payments: list[Payment], beneficiaries: dict[str, Beneficiary], version: str, msg_id: str,
          created: datetime, initiating_party: str) -> bytes:
    v09 = version.endswith(".09")
    ns = f"urn:iso:std:iso:20022:tech:xsd:{version}"
    root = etree.Element("Document", nsmap={None: ns})
    cti = _el(root, "CstmrCdtTrfInitn")
    gh = _el(cti, "GrpHdr")
    _el(gh, "MsgId", msg_id)
    _el(gh, "CreDtTm", created.isoformat(timespec="seconds"))
    _el(gh, "NbOfTxs", len(payments))
    _el(gh, "CtrlSum", f"{sum(Decimal(f'{p.amount:.2f}') for p in payments)}")
    _el(_el(gh, "InitgPty"), "Nm", initiating_party)

    groups: dict[tuple, list[Payment]] = defaultdict(list)
    for p in payments:
        groups[(p.debit_acct, p.execution_date or p.requested_date, p.flow_code == "PAY-PAYR", p.urgent)].append(p)

    for i, ((acct_id, exec_date, payroll, urgent), items) in enumerate(sorted(groups.items(), key=lambda x: str(x[0])), 1):
        acct = ACCOUNTS[acct_id]
        ent = ENTITIES[acct.entity]
        pi = _el(cti, "PmtInf")
        _el(pi, "PmtInfId", f"{msg_id}-{i:03d}"[:35])
        _el(pi, "PmtMtd", "TRF")
        _el(pi, "BtchBookg", "true" if payroll else "false")
        _el(pi, "NbOfTxs", len(items))
        _el(pi, "CtrlSum", f"{sum(Decimal(f'{p.amount:.2f}') for p in items)}")
        pti = _el(pi, "PmtTpInf")
        _el(pti, "InstrPrty", "HIGH" if urgent else "NORM")
        if payroll:
            _el(_el(pti, "CtgyPurp"), "Cd", "SALA")
        if v09:
            _el(_el(pi, "ReqdExctnDt"), "Dt", exec_date.isoformat())
        else:
            _el(pi, "ReqdExctnDt", exec_date.isoformat())
        dbtr = _el(pi, "Dbtr")
        _el(dbtr, "Nm", ent.name)
        pa = _el(dbtr, "PstlAdr")
        _el(pa, "TwnNm", ENTITY_ADDR.get(ent.country, "Riyadh"))
        _el(pa, "Ctry", ent.country)
        _el(_el(_el(pi, "DbtrAcct"), "Id"), "IBAN", acct.iban)
        _el(_el(_el(pi, "DbtrAgt"), "FinInstnId"), "BICFI" if v09 else "BIC", acct.bic)
        _el(pi, "ChrgBr", "SHAR")
        for p in items:
            ben = beneficiaries[p.ben_id]
            tx = _el(pi, "CdtTrfTxInf")
            pid = _el(tx, "PmtId")
            _el(pid, "InstrId", p.pay_id[:35])
            _el(pid, "EndToEndId", p.e2e_id[:35])
            if v09 and is_cross_border(p, ben):
                _el(pid, "UETR", str(uuid.UUID(bytes=hashlib.md5(p.e2e_id.encode()).digest(), version=4)))
            if p.flow_code in CATEGORY_PURPOSE and not payroll:
                _el(_el(_el(tx, "PmtTpInf"), "CtgyPurp"), "Cd", CATEGORY_PURPOSE[p.flow_code])
            _el(_el(tx, "Amt"), "InstdAmt", f"{p.amount:.2f}", Ccy=p.ccy)
            _el(_el(_el(tx, "CdtrAgt"), "FinInstnId"), "BICFI" if v09 else "BIC", ben.bic)
            cdtr = _el(tx, "Cdtr")
            _el(cdtr, "Nm", ben.name[:140])
            if ben.town or ben.street or ben.country:
                pa = _el(cdtr, "PstlAdr")
                if ben.street:
                    _el(pa, "StrtNm", ben.street)
                if ben.building:
                    _el(pa, "BldgNb", ben.building)
                if ben.postcode:
                    _el(pa, "PstCd", ben.postcode)
                if ben.town:
                    _el(pa, "TwnNm", ben.town)
                if ben.country:
                    _el(pa, "Ctry", ben.country)
            ca = _el(_el(tx, "CdtrAcct"), "Id")
            if re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", ben.account):
                _el(ca, "IBAN", ben.account)
            else:
                _el(_el(ca, "Othr"), "Id", ben.account)
            _el(_el(tx, "RmtInf"), "Ustrd", p.remittance[:140])
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


# ---------------------------------------------------------------------------------------------
def _local(el):
    return etree.QName(el).localname


def _iter(root, name):
    return [e for e in root.iter() if isinstance(e.tag, str) and _local(e) == name]


def _child(el, name):
    for c in el:
        if isinstance(c.tag, str) and _local(c) == name:
            return c
    return None


def _txt(el, path):
    cur = el
    for part in path.split("/"):
        cur = _child(cur, part) if cur is not None else None
    return cur.text.strip() if cur is not None and cur.text else ""


MAX_LEN = {"MsgId": 35, "PmtInfId": 35, "InstrId": 35, "EndToEndId": 35, "Nm": 140, "Ustrd": 140,
           "TwnNm": 35, "StrtNm": 70}


def lint(xml: bytes, today: date | None = None, seen_msg_ids: set[str] | None = None) -> list[tuple[str, str, str]]:
    """Return findings as (severity, rule, message)."""
    f = []
    try:
        root = etree.fromstring(xml)
    except etree.XMLSyntaxError as exc:
        return [("ERROR", "XML", f"Not well-formed: {exc}")]
    ns = etree.QName(root).namespace or ""
    version = ns.rsplit(":", 1)[-1]
    if not version.startswith("pain.001.001."):
        f.append(("ERROR", "VERSION", f"Unexpected namespace {ns}"))
    v09 = version.endswith(".09")
    gh = _iter(root, "GrpHdr")[0]
    msg_id = _txt(gh, "MsgId")
    if seen_msg_ids and msg_id in seen_msg_ids:
        f.append(("ERROR", "DUPLICATE_MSGID", f"MsgId {msg_id} already sent – bank will reject (DU01)"))
    for name, limit in MAX_LEN.items():
        for e in _iter(root, name):
            if e.text and len(e.text) > limit:
                f.append(("ERROR", "LENGTH", f"{name} exceeds {limit} characters: '{e.text[:40]}…'"))
    txs = _iter(root, "CdtTrfTxInf")
    if int(_txt(gh, "NbOfTxs") or 0) != len(txs):
        f.append(("ERROR", "NBOFTXS", f"GrpHdr/NbOfTxs {_txt(gh, 'NbOfTxs')} ≠ {len(txs)} transactions"))
    total = sum(Decimal(_txt(t, "Amt/InstdAmt")) for t in txs)
    if Decimal(_txt(gh, "CtrlSum") or "0") != total:
        f.append(("ERROR", "CTRLSUM", f"GrpHdr/CtrlSum {_txt(gh, 'CtrlSum')} ≠ sum of amounts {total}"))
    for pi in _iter(root, "PmtInf"):
        pts = [c for c in pi if isinstance(c.tag, str) and _local(c) == "CdtTrfTxInf"]
        if int(_txt(pi, "NbOfTxs") or 0) != len(pts):
            f.append(("ERROR", "NBOFTXS", f"{_txt(pi, 'PmtInfId')}: NbOfTxs mismatch"))
        if Decimal(_txt(pi, "CtrlSum") or "0") != sum(Decimal(_txt(t, "Amt/InstdAmt")) for t in pts):
            f.append(("ERROR", "CTRLSUM", f"{_txt(pi, 'PmtInfId')}: CtrlSum mismatch"))
        d = _txt(pi, "ReqdExctnDt/Dt") if v09 else _txt(pi, "ReqdExctnDt")
        if not d:
            f.append(("ERROR", "EXEC_DATE", f"{_txt(pi, 'PmtInfId')}: ReqdExctnDt missing or wrong shape for {version}"))
        elif today and date.fromisoformat(d) < today:
            f.append(("ERROR", "EXEC_DATE", f"{_txt(pi, 'PmtInfId')}: execution date {d} in the past"))
        ok, why = ibanlib.validate(_txt(pi, "DbtrAcct/Id/IBAN"))
        if not ok:
            f.append(("ERROR", "DEBTOR_IBAN", why))
        dctry = _txt(pi, "Dbtr/PstlAdr/Ctry")
        for t in pts:
            e2e = _txt(t, "PmtId/EndToEndId")
            amt = _txt(t, "Amt/InstdAmt")
            ccy = _child(_child(t, "Amt"), "InstdAmt").get("Ccy", "")
            if not re.fullmatch(r"\d{1,15}(\.\d{1,2})?", amt) or Decimal(amt) <= 0:
                f.append(("ERROR", "AMOUNT", f"{e2e}: invalid amount {amt}"))
            if not re.fullmatch(r"[A-Z]{3}", ccy):
                f.append(("ERROR", "CCY", f"{e2e}: invalid currency '{ccy}'"))
            bic = _txt(t, "CdtrAgt/FinInstnId/BICFI" if v09 else "CdtrAgt/FinInstnId/BIC")
            if not ibanlib.validate_bic(bic):
                f.append(("ERROR", "BIC", f"{e2e}: creditor agent BIC '{bic}' invalid"))
            cib = _txt(t, "CdtrAcct/Id/IBAN")
            if cib:
                ok, why = ibanlib.validate(cib)
                if not ok:
                    f.append(("ERROR", "CREDITOR_IBAN", f"{e2e}: {why}"))
            cctry = _txt(t, "Cdtr/PstlAdr/Ctry")
            town = _txt(t, "Cdtr/PstlAdr/TwnNm")
            cross = (cctry and cctry != dctry) or CCY_COUNTRY.get(ccy) != dctry
            if cross and not (town and cctry):
                f.append(("ERROR", "CBPR_ADDRESS", f"{e2e}: cross-border creditor needs structured TwnNm and Ctry "
                                                   f"(SWIFT CBPR+ rule from 14 Nov 2026)"))
    e2es = [_txt(t, "PmtId/EndToEndId") for t in txs]
    dups = {x for x in e2es if e2es.count(x) > 1}
    for d in dups:
        f.append(("ERROR", "DUPLICATE_E2E", f"EndToEndId {d} appears more than once"))
    if not f:
        f.append(("OK", "ALL", f"{len(txs)} transactions passed {version} structural checks"))
    return f


def parse_transactions(xml: bytes) -> list[dict]:
    """Flatten a pain.001 into transaction dicts (used by the bank simulator)."""
    root = etree.fromstring(xml)
    ns = etree.QName(root).namespace
    v09 = ns.endswith(".09")
    out = []
    gh = _iter(root, "GrpHdr")[0]
    for pi in _iter(root, "PmtInf"):
        for t in [c for c in pi if isinstance(c.tag, str) and _local(c) == "CdtTrfTxInf"]:
            amt = _child(_child(t, "Amt"), "InstdAmt")
            out.append({
                "msg_id": _txt(gh, "MsgId"), "pmt_inf_id": _txt(pi, "PmtInfId"),
                "exec_date": _txt(pi, "ReqdExctnDt/Dt") if v09 else _txt(pi, "ReqdExctnDt"),
                "debtor_iban": _txt(pi, "DbtrAcct/Id/IBAN"),
                "e2e": _txt(t, "PmtId/EndToEndId"), "instr_id": _txt(t, "PmtId/InstrId"),
                "amount": float(amt.text), "ccy": amt.get("Ccy"),
                "creditor": _txt(t, "Cdtr/Nm"),
                "creditor_acct": _txt(t, "CdtrAcct/Id/IBAN") or _txt(t, "CdtrAcct/Id/Othr/Id"),
                "remittance": _txt(t, "RmtInf/Ustrd"),
            })
    return out
