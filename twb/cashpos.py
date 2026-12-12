"""Daily cash position and sweep/funding proposals."""
from __future__ import annotations

from datetime import date

from .models import ExpectedItem, Payment, Statement
from .refdata import ACCOUNTS, ENTITIES, to_sar

TRAPPED = {"PV-GAMMA-SAR": "Project SPV – distributions need lender consent"}


def position(statements: list[Statement], payments: list[Payment], expected: list[ExpectedItem],
             today: date, rejected_accounts: set[str] | None = None) -> list[dict]:
    rejected_accounts = rejected_accounts or set()
    latest = {s.acct_id: s for s in statements}
    rows = []
    for acct_id, acct in ACCOUNTS.items():
        s = latest.get(acct_id)
        opening = s.closing if s and acct_id not in rejected_accounts else None
        outflows = sum(p.amount for p in payments if p.debit_acct == acct_id and
                       p.status in ("APPROVED", "SENT", "EXECUTED") and p.execution_date == today)
        pending = sum(p.amount for p in payments if p.debit_acct == acct_id and
                      p.status in ("PENDING APPROVAL",) and p.execution_date == today)
        inflows = sum(x.amount for x in expected if x.acct_id == acct_id and x.status == "OPEN" and
                      x.amount > 0 and x.expected_date == today)
        projected = None if opening is None else opening + inflows - outflows
        rows.append({
            "entity": acct.entity, "account": acct_id, "bank": acct.bic, "ccy": acct.ccy,
            "status": "Reported" if opening is not None else "MISSING / REJECTED",
            "opening": opening, "inflows": inflows, "released_out": outflows, "pending_out": pending,
            "projected": projected,
            "projected_after_pending": None if projected is None else projected - pending,
            "min_balance": acct.min_balance,
            "headroom": None if projected is None else projected - pending - acct.min_balance,
            "projected_sar": None if projected is None else to_sar(projected - pending, acct.ccy),
            "header": acct.header, "trapped": TRAPPED.get(acct_id, ""),
        })
    return rows


def proposals(rows: list[dict]) -> list[dict]:
    """Rule-based sweep/funding suggestions: fund deficits from the entity header, sweep large surpluses
    from entity headers to the group header, never move trapped cash."""
    out = []
    by_acct = {r["account"]: r for r in rows}
    group_header = {"SAR": "HQ-ALPHA-SAR", "USD": "HQ-ALPHA-USD"}
    for r in rows:
        if r["headroom"] is None:
            out.append({"type": "CHASE", "from": "", "to": r["account"], "ccy": r["ccy"], "amount": 0.0,
                        "why": "No valid statement – chase bank before deciding"})
            continue
        if r["headroom"] < 0:
            ent_header = next((a for a, x in ACCOUNTS.items() if x.entity == r["entity"] and x.header
                               and x.ccy == r["ccy"] and a != r["account"]), None)
            src = ent_header or group_header.get(r["ccy"])
            need = round(-r["headroom"], -3) + 1000
            if src and src != r["account"] and r["account"] not in TRAPPED:
                kind = "FUND (intra-entity)" if ent_header else "FUND (intercompany loan)"
                out.append({"type": kind, "from": src, "to": r["account"], "ccy": r["ccy"], "amount": need,
                            "why": f"Projected below minimum by {-r['headroom']:,.0f}"})
            else:
                out.append({"type": "FX / FUND", "from": "", "to": r["account"], "ccy": r["ccy"], "amount": need,
                            "why": "No same-currency header – buy currency or delay payments"})
        elif r["account"] in TRAPPED:
            out.append({"type": "HOLD", "from": "", "to": r["account"], "ccy": r["ccy"], "amount": 0.0,
                        "why": TRAPPED[r["account"]]})
        elif r["header"] and r["ccy"] in group_header and r["account"] != group_header[r["ccy"]] \
                and ENTITIES[r["entity"]].country == "SA" and r["headroom"] > 2_000_000:
            amt = round(r["headroom"] * 0.8, -5)
            out.append({"type": "SWEEP (to group)", "from": r["account"], "to": group_header[r["ccy"]],
                        "ccy": r["ccy"], "amount": amt, "why": "Surplus above minimum; keep 20% buffer"})
    return out
