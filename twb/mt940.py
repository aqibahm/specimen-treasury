"""MT940 (customer statement) writer, parser and validator."""
from __future__ import annotations

import re
from datetime import date

from .models import Entry, Statement
from .swift import mt_amount, parse_mt_amount, parse_yymmdd, to_x_charset, yymmdd

# :61: Value date, optional entry date (MMDD), D/C mark (C, D, RC, RD), optional funds code,
# amount, transaction type (N/F/S + 3), customer reference, optional //bank reference.
RE_61 = re.compile(
    r"^(?P<vd>\d{6})(?P<ed>\d{4})?(?P<dc>RC|RD|C|D)(?P<fc>[A-Z])?(?P<amt>[\d,]+)"
    r"(?P<tt>[NFS][A-Z0-9]{3})(?P<cref>[^/\n]{0,16}?)(?://(?P<bref>[^\n]{0,16}))?$"
)
RE_BAL = re.compile(r"^(?P<dc>[CD])(?P<d>\d{6})(?P<ccy>[A-Z]{3})(?P<amt>[\d,]+)$")


def write(stmt: Statement, account_id_value: str, include_e2e: bool) -> str:
    """Render a Statement as MT940 block 4 text."""
    def bal(tag: str, value: float, d: date) -> str:
        dc = "C" if value >= 0 else "D"
        return f":{tag}:{dc}{yymmdd(d)}{stmt.ccy}{mt_amount(abs(value))}"

    lines = [f":20:{stmt.stmt_id[:16]}", f":25:{account_id_value}", f":28C:{stmt.seq_no:05d}/001",
             bal("60F", stmt.opening, stmt.stmt_date)]
    for e in stmt.entries:
        dc = "C" if e.cdi == "CRDT" else "D"
        cref = (e.e2e_id if include_e2e and e.e2e_id else "NONREF")[:16]
        lines.append(f":61:{yymmdd(e.value_date)}{e.booking_date.strftime('%m%d')}{dc}{mt_amount(e.amount)}"
                     f"{e.mt_type or 'NTRF'}{cref}//{e.bank_ref[:16]}")
        narrative = e.narrative or " ".join(x for x in [e.counterparty, e.remittance] if x)
        if include_e2e and e.e2e_id:
            narrative = f"/EREF/{e.e2e_id}/REMI/{narrative}"
        narrative = to_x_charset(narrative)
        chunks = [narrative[i:i + 65] for i in range(0, min(len(narrative), 390), 65)] or [""]
        lines.append(":86:" + chunks[0])
        lines.extend(chunks[1:])
    lines.append(bal("62F", stmt.closing, stmt.stmt_date))
    lines.append(bal("64", stmt.available if stmt.available is not None else stmt.closing, stmt.stmt_date))
    return "\n".join(lines) + "\n-"


def parse(text: str, account_lookup: dict[str, str] | None = None) -> list[Statement]:
    """Parse one or more MT940 statements. account_lookup maps :25: values to internal account ids."""
    account_lookup = account_lookup or {}
    statements: list[Statement] = []
    # Split into statements at each :20:
    blocks = re.split(r"(?m)^(?=:20:)", text.replace("\r\n", "\n"))
    for block in blocks:
        if ":20:" not in block:
            continue
        fields: list[tuple[str, str]] = []
        for raw in block.split("\n"):
            m = re.match(r"^:(\w{2,3}):(.*)$", raw)
            if m:
                fields.append((m.group(1), m.group(2)))
            elif fields and raw and raw not in ("-", "-}"):
                tag, val = fields[-1]
                fields[-1] = (tag, val + ("\n" if tag == "86" else "") + raw)
        stmt_id = acct = ""
        seq = 0
        opening = closing = 0.0
        available = None
        ccy = ""
        sdate = None
        entries: list[Entry] = []
        for tag, val in fields:
            if tag == "20":
                stmt_id = val.strip()
            elif tag == "25":
                acct = account_lookup.get(val.strip(), val.strip())
            elif tag == "28C":
                seq = int(val.split("/")[0])
            elif tag in ("60F", "60M"):
                m = RE_BAL.match(val.strip())
                ccy = m["ccy"]
                opening = parse_mt_amount(m["amt"]) * (1 if m["dc"] == "C" else -1)
            elif tag == "61":
                m = RE_61.match(val.strip().split("\n")[0])
                if not m:
                    raise ValueError(f"Unparseable :61: line: {val}")
                vd = parse_yymmdd(m["vd"])
                bd = date(vd.year, int(m["ed"][:2]), int(m["ed"][2:])) if m["ed"] else vd
                cref = (m["cref"] or "").strip()
                entries.append(Entry(
                    acct_id=acct, booking_date=bd, value_date=vd, amount=parse_mt_amount(m["amt"]),
                    cdi="CRDT" if m["dc"] in ("C", "RD") else "DBIT", bank_ref=(m["bref"] or "").strip(),
                    mt_type=m["tt"], e2e_id="" if cref in ("", "NONREF") else cref,
                    entry_id=f"{stmt_id}-{len(entries) + 1:03d}"))
            elif tag == "86" and entries:
                narrative = val.replace("\n", "")
                entries[-1].narrative = narrative
                m = re.search(r"/EREF/([^/]+)", narrative)
                if m and not entries[-1].e2e_id:
                    entries[-1].e2e_id = m.group(1).strip()
                rem = re.search(r"/REMI/(.*)$", narrative)
                entries[-1].remittance = (rem.group(1) if rem else narrative).strip()
            elif tag in ("62F", "62M"):
                m = RE_BAL.match(val.strip())
                closing = parse_mt_amount(m["amt"]) * (1 if m["dc"] == "C" else -1)
                sdate = parse_yymmdd(m["d"])
            elif tag == "64":
                m = RE_BAL.match(val.strip())
                available = parse_mt_amount(m["amt"]) * (1 if m["dc"] == "C" else -1)
        statements.append(Statement(acct, stmt_id, seq, sdate, ccy, opening, closing, entries, "MT940",
                                    available=available))
    return statements
