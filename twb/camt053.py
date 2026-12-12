"""camt.053 (BankToCustomerStatement) writer and version-tolerant parser."""
from __future__ import annotations

from datetime import date, datetime

from lxml import etree

from .models import Entry, Statement

NS_053 = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"


def _el(parent, tag, text=None, **attrib):
    e = etree.SubElement(parent, tag, **attrib)
    if text is not None:
        e.text = str(text)
    return e


def write(stmts: list[Statement], ibans: dict[str, str], bics: dict[str, str], msg_id: str,
          created: datetime, include_e2e: bool = True) -> bytes:
    root = etree.Element("Document", nsmap={None: NS_053})
    rpt = _el(root, "BkToCstmrStmt")
    gh = _el(rpt, "GrpHdr")
    _el(gh, "MsgId", msg_id)
    _el(gh, "CreDtTm", created.isoformat(timespec="seconds"))
    for s in stmts:
        st = _el(rpt, "Stmt")
        _el(st, "Id", s.stmt_id)
        _el(st, "ElctrncSeqNb", s.seq_no)
        _el(st, "CreDtTm", created.isoformat(timespec="seconds"))
        acct = _el(st, "Acct")
        _el(_el(acct, "Id"), "IBAN", ibans[s.acct_id])
        _el(acct, "Ccy", s.ccy)
        _el(_el(_el(acct, "Svcr"), "FinInstnId"), "BICFI", bics[s.acct_id])

        def bal(code, value):
            b = _el(st, "Bal")
            _el(_el(_el(b, "Tp"), "CdOrPrtry"), "Cd", code)
            _el(b, "Amt", f"{abs(value):.2f}", Ccy=s.ccy)
            _el(b, "CdtDbtInd", "CRDT" if value >= 0 else "DBIT")
            _el(_el(b, "Dt"), "Dt", s.stmt_date.isoformat())

        bal("OPBD", s.opening)
        bal("CLBD", s.closing)
        bal("CLAV", s.available if s.available is not None else s.closing)
        summ = _el(st, "TxsSummry")
        tot = _el(summ, "TtlNtries")
        _el(tot, "NbOfNtries", len(s.entries))
        _el(tot, "Sum", f"{sum(e.amount for e in s.entries):.2f}")
        net = sum(e.signed for e in s.entries)
        tn = _el(tot, "TtlNetNtry")
        _el(tn, "Amt", f"{abs(net):.2f}")
        _el(tn, "CdtDbtInd", "CRDT" if net >= 0 else "DBIT")
        for e in s.entries:
            n = _el(st, "Ntry")
            _el(n, "Amt", f"{e.amount:.2f}", Ccy=s.ccy)
            _el(n, "CdtDbtInd", e.cdi)
            _el(_el(n, "Sts"), "Cd", "BOOK")
            _el(_el(n, "BookgDt"), "Dt", e.booking_date.isoformat())
            _el(_el(n, "ValDt"), "Dt", e.value_date.isoformat())
            _el(n, "AcctSvcrRef", e.bank_ref)
            btc = _el(n, "BkTxCd")
            dom = _el(btc, "Domn")
            _el(dom, "Cd", e.btc_domain or "PMNT")
            fam = _el(dom, "Fmly")
            _el(fam, "Cd", e.btc_family or ("RCDT" if e.cdi == "CRDT" else "ICDT"))
            _el(fam, "SubFmlyCd", e.btc_subfamily or "OTHR")
            td = _el(_el(n, "NtryDtls"), "TxDtls")
            refs = _el(td, "Refs")
            _el(refs, "AcctSvcrRef", e.bank_ref)
            if include_e2e and e.e2e_id:
                _el(refs, "EndToEndId", e.e2e_id)
            if e.counterparty:
                rp = _el(td, "RltdPties")
                party = _el(rp, "Dbtr" if e.cdi == "CRDT" else "Cdtr")
                _el(_el(party, "Pty"), "Nm", e.counterparty)
            if e.remittance:
                _el(_el(td, "RmtInf"), "Ustrd", e.remittance[:140])
            if e.narrative:
                _el(n, "AddtlNtryInf", e.narrative[:500])
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def _local(el) -> str:
    return etree.QName(el).localname


def _find(el, path: str):
    """Namespace-agnostic find using local names separated by '/'."""
    cur = [el]
    for part in path.split("/"):
        nxt = []
        for c in cur:
            nxt.extend(ch for ch in c if isinstance(ch.tag, str) and _local(ch) == part)
        cur = nxt
        if not cur:
            return None
    return cur[0]


def _findall(el, part: str):
    return [ch for ch in el if isinstance(ch.tag, str) and _local(ch) == part]


def _text(el, path: str, default: str = "") -> str:
    f = _find(el, path)
    return f.text.strip() if f is not None and f.text else default


def parse(xml: bytes, iban_lookup: dict[str, str] | None = None) -> list[Statement]:
    """Parse camt.053 versions .001.02 to .001.08 (element names are stable across them)."""
    iban_lookup = iban_lookup or {}
    root = etree.fromstring(xml)
    rpt = _find(root, "BkToCstmrStmt")
    out = []
    for st in _findall(rpt, "Stmt"):
        iban = _text(st, "Acct/Id/IBAN") or _text(st, "Acct/Id/Othr/Id")
        acct = iban_lookup.get(iban, iban)
        ccy = _text(st, "Acct/Ccy")
        bals = {}
        sdate = None
        for b in _findall(st, "Bal"):
            code = _text(b, "Tp/CdOrPrtry/Cd")
            amt_el = _find(b, "Amt")
            sign = 1 if _text(b, "CdtDbtInd") == "CRDT" else -1
            bals[code] = float(amt_el.text) * sign
            ccy = ccy or amt_el.get("Ccy")
            d = _text(b, "Dt/Dt") or _text(b, "Dt/DtTm")[:10]
            if d:
                sdate = date.fromisoformat(d[:10])
        entries = []
        stmt_id = _text(st, "Id")
        for i, n in enumerate(_findall(st, "Ntry"), 1):
            td = _find(n, "NtryDtls/TxDtls")
            cp = ""
            if td is not None:
                cp = _text(td, "RltdPties/Dbtr/Pty/Nm") or _text(td, "RltdPties/Dbtr/Nm") or \
                     _text(td, "RltdPties/Cdtr/Pty/Nm") or _text(td, "RltdPties/Cdtr/Nm")
            entries.append(Entry(
                acct_id=acct,
                booking_date=date.fromisoformat((_text(n, "BookgDt/Dt") or _text(n, "BookgDt/DtTm"))[:10]),
                value_date=date.fromisoformat((_text(n, "ValDt/Dt") or _text(n, "ValDt/DtTm"))[:10]),
                amount=float(_find(n, "Amt").text), cdi=_text(n, "CdtDbtInd"),
                bank_ref=_text(n, "AcctSvcrRef"),
                btc_domain=_text(n, "BkTxCd/Domn/Cd"), btc_family=_text(n, "BkTxCd/Domn/Fmly/Cd"),
                btc_subfamily=_text(n, "BkTxCd/Domn/Fmly/SubFmlyCd"),
                e2e_id=_text(td, "Refs/EndToEndId") if td is not None else "",
                counterparty=cp,
                remittance=_text(td, "RmtInf/Ustrd") if td is not None else "",
                narrative=_text(n, "AddtlNtryInf"),
                entry_id=f"{stmt_id}-{i:03d}"))
        seq = _text(st, "ElctrncSeqNb") or _text(st, "LglSeqNb") or "0"
        out.append(Statement(acct, stmt_id, int(seq), sdate, ccy, bals.get("OPBD", bals.get("PRCD", 0.0)),
                             bals.get("CLBD", 0.0), entries, "camt.053", available=bals.get("CLAV")))
    return out
