"""Statement import validation: the checks a TMS runs before trusting a statement."""
from __future__ import annotations

from .models import Statement
from .refdata import ACCOUNTS


def validate(stmt: Statement, last_seq: dict[str, int] | None = None, expected_date=None) -> list[tuple[str, str]]:
    """Return a list of (severity, message). severity: ERROR blocks import, WARN flags it."""
    findings = []
    last_seq = last_seq or {}
    acct = ACCOUNTS.get(stmt.acct_id)
    if acct is None:
        findings.append(("ERROR", f"Unknown account '{stmt.acct_id}' – not in bank account master"))
        return findings
    if stmt.ccy != acct.ccy:
        findings.append(("ERROR", f"Currency {stmt.ccy} does not match account currency {acct.ccy}"))
    movement = round(sum(e.signed for e in stmt.entries), 2)
    expected_close = round(stmt.opening + movement, 2)
    if abs(expected_close - stmt.closing) > 0.005:
        findings.append(("ERROR", f"Balance check failed: opening {stmt.opening:,.2f} + movements "
                                  f"{movement:,.2f} = {expected_close:,.2f} ≠ closing {stmt.closing:,.2f} "
                                  f"(difference {stmt.closing - expected_close:,.2f})"))
    prev = last_seq.get(stmt.acct_id)
    if prev is not None:
        if stmt.seq_no == prev:
            findings.append(("ERROR", f"Duplicate statement: sequence {stmt.seq_no} already imported"))
        elif stmt.seq_no != prev + 1:
            missing = ", ".join(str(n) for n in range(prev + 1, stmt.seq_no))
            findings.append(("WARN", f"Sequence gap: last imported {prev}, received {stmt.seq_no} "
                                     f"(missing {missing}) – request from bank"))
    if expected_date and stmt.stmt_date != expected_date:
        findings.append(("WARN", f"Statement date {stmt.stmt_date} ≠ expected {expected_date}"))
    for e in stmt.entries:
        if e.value_date > stmt.stmt_date and e.cdi == "DBIT":
            findings.append(("WARN", f"Forward-valued debit {e.bank_ref} ({e.value_date})"))
    return findings
