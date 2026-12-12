"""Payment factory controls: validation, sanctions screening, fraud scoring and the approval workflow."""
from __future__ import annotations

import re
from datetime import date, datetime
from difflib import SequenceMatcher

from . import iban as ibanlib
from .bizcal import execution_date, payment_type
from .models import Beneficiary, Payment
from .refdata import ACCOUNTS, APPROVAL_MATRIX, APPROVER_ROLES, ENTITIES, POLICY, USERS, WATCHLIST, to_sar

LEGAL_SUFFIXES = r"\b(CO|COMPANY|EST|ESTABLISHMENT|LLC|LTD|LIMITED|GMBH|FZE|FZ E|FZCO|INC|PLC|SERVICES)\b"


def normalise_name(name: str) -> str:
    s = re.sub(r"[^A-Z0-9 ]", " ", name.upper())
    s = re.sub(LEGAL_SUFFIXES, " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_similarity(a: str, b: str) -> float:
    na, nb = normalise_name(a), normalise_name(b)
    if not na or not nb:
        return 0.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    jac = len(ta & tb) / len(ta | tb)
    return round(max(seq, jac), 3)


def screen(name: str) -> tuple[float, str]:
    best = max(((name_similarity(name, w), w) for w in WATCHLIST), default=(0.0, ""))
    return best


def risk_score(p: Payment, ben: Beneficiary, today: date) -> tuple[int, list[str]]:
    score, reasons = 0, []
    age = (today - ben.created).days
    if age < POLICY["new_beneficiary_days"]:
        score += 30
        reasons.append(f"+30 new beneficiary ({age} days old)")
    if ben.bank_details_changed and (today - ben.bank_details_changed).days < POLICY["bank_change_cooling_days"]:
        score += 50
        reasons.append(f"+50 bank details changed {ben.bank_details_changed:%d %b} (cooling period)")
    if ben.avg_payment == 0:
        score += 10
        reasons.append("+10 first payment to this beneficiary")
    elif to_sar(p.amount, p.ccy) > 3 * to_sar(ben.avg_payment, p.ccy):
        score += 20
        reasons.append("+20 amount > 3× beneficiary average")
    if p.amount >= 10_000 and p.amount % 10_000 == 0:
        score += 5
        reasons.append("+5 round amount")
    if p.urgent:
        score += 10
        reasons.append("+10 marked urgent")
    return score, reasons


def validate_run(payments: list[Payment], bens: dict[str, Beneficiary], today: date, submitted_at: datetime,
                 balances: dict[str, float] | None = None, history_keys: set | None = None) -> list[Payment]:
    """Apply all pre-release checks in place and set each payment's status."""
    balances = balances or {}
    history_keys = history_keys or set()
    seen = {}
    projected = dict(balances)
    for p in payments:
        p.issues = []
        ben = bens[p.ben_id]
        acct = ACCOUNTS.get(p.debit_acct)
        if acct is None:
            p.issues.append(("ERROR", "R05", f"Debit account {p.debit_acct} not in bank account master"))
            p.status = "BLOCKED"
            continue
        if acct.ccy != p.ccy:
            p.issues.append(("ERROR", "R05", f"Payment currency {p.ccy} ≠ debit account currency {acct.ccy}"))
        if acct.entity != p.entity:
            p.issues.append(("ERROR", "R05", f"Debit account belongs to {acct.entity}, not {p.entity}"))
        debit_country = ENTITIES[acct.entity].country
        # R01 / R02: identifiers
        if re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", ben.account):
            ok, why = ibanlib.validate(ben.account)
            if not ok:
                p.issues.append(("ERROR", "R01", f"Beneficiary IBAN invalid: {why}"))
        if not ibanlib.validate_bic(ben.bic):
            p.issues.append(("ERROR", "R02", f"Beneficiary bank BIC '{ben.bic}' invalid"))
        # R03: structured address for cross-border (CBPR+ from 14 Nov 2026)
        local_ccy = {"SA": "SAR", "AE": "AED", "GB": "GBP"}.get(debit_country)
        cross = ben.country != debit_country or p.ccy != local_ccy
        if cross and not (ben.town and ben.country):
            p.issues.append(("ERROR", "R03", "Cross-border creditor lacks structured town/country (CBPR+ 14 Nov 2026)"))
        # R04: duplicates (within run and against recent history)
        key = (p.ben_id, round(p.amount, 2), p.invoice_ref)
        if key in seen:
            p.issues.append(("ERROR", "R04", f"Possible duplicate of {seen[key]} (same beneficiary, amount, invoice)"))
        elif key in history_keys:
            p.issues.append(("ERROR", "R04", "Invoice already paid in a previous run"))
        else:
            seen[key] = p.pay_id
        # R06: execution date, cut-off, calendars
        p.ptype = payment_type(debit_country, p.ccy, ben.country, p.amount, own_account=False)
        p.execution_date, notes = execution_date(p.requested_date, submitted_at, debit_country, p.ccy, p.ptype)
        for n in notes:
            p.issues.append(("INFO", "R06", f"Value date moved to {p.execution_date:%a %d %b}: {n}"))
        # R08: screening
        sim, hit = screen(ben.name)
        if sim >= POLICY["screening_threshold"]:
            p.issues.append(("HOLD", "R08", f"Screening: '{ben.name}' ~ watch-list '{hit}' (score {sim:.2f}) "
                                            "– compliance review"))
        # R09: fraud risk
        p.risk_score, p.risk_reasons = risk_score(p, ben, today)
        if p.risk_score >= POLICY["risk_hold_score"]:
            p.issues.append(("RISK", "R09", f"Risk score {p.risk_score} ≥ {POLICY['risk_hold_score']} – extra "
                                            "approval by Group Treasurer required"))
        # R10: remittance quality
        if p.flow_code in ("PAY-SUPP", "PAY-SUBC") and not p.invoice_ref:
            p.issues.append(("WARN", "R10", "Supplier payment without invoice reference"))
        # R07: funds availability for payments that can proceed (warning – the bank makes the final call)
        if p.debit_acct in projected and not any(sv == "ERROR" for sv, *_ in p.issues):
            projected[p.debit_acct] -= p.amount
            if projected[p.debit_acct] < 0:
                p.issues.append(("WARN", "R07", f"Projected balance on {p.debit_acct} goes negative "
                                                f"({projected[p.debit_acct]:,.2f} {p.ccy}) – fund before release"))
        # status
        sev = {s for s, *_ in p.issues}
        set_requirements(p)
        if "ERROR" in sev:
            p.status = "BLOCKED"
        elif "HOLD" in sev:
            p.status = "COMPLIANCE HOLD"
        else:
            p.status = "PENDING APPROVAL"
    return payments


def set_requirements(p: Payment) -> None:
    sar = to_sar(p.amount, p.ccy)
    n, roles = 1, ()
    for lower, req, rls in APPROVAL_MATRIX:
        if sar >= lower:
            n, roles = req, rls
    if p.risk_score >= POLICY["risk_hold_score"]:
        n = max(n, 1) + 1            # one extra approval, which must include the Group Treasurer
    p.required_approvals, p.required_roles = n, roles


def approve(p: Payment, user: str, bens: dict[str, Beneficiary], when: datetime) -> tuple[bool, str]:
    """Apply one approval with segregation-of-duties checks. Returns (ok, message)."""
    name, role = USERS[user]
    if p.status != "PENDING APPROVAL":
        return False, f"{p.pay_id} is {p.status} and cannot be approved"
    if role not in APPROVER_ROLES:
        return False, f"{name} ({role}) has no payment approval rights"
    if user == p.created_by:
        return False, f"SoD: {name} created this payment and cannot approve it"
    if any(u == user for u, *_ in p.approvals):
        return False, f"SoD: {name} has already approved this payment"
    ben = bens[p.ben_id]
    if ben.changed_by == user:
        return False, f"SoD: {name} changed this beneficiary's bank details and cannot approve payments to it"
    p.approvals.append((user, role, when))
    if is_fully_approved(p):
        p.status = "APPROVED"
        return True, f"{p.pay_id} fully approved"
    msg = f"Approval recorded ({len(p.approvals)}/{p.required_approvals})"
    if p.required_roles and not any(r in p.required_roles for _, r, _ in p.approvals):
        msg += f"; one approver must be {' or '.join(p.required_roles)}"
    if p.risk_score >= POLICY["risk_hold_score"] and all(r != "Group Treasurer" for _, r, _ in p.approvals):
        msg += "; risk hold needs the Group Treasurer"
    return True, msg


def is_fully_approved(p: Payment) -> bool:
    roles = [r for _, r, _ in p.approvals]
    if len(p.approvals) < p.required_approvals:
        return False
    if p.required_roles and not any(r in p.required_roles for r in roles):
        return False
    if p.risk_score >= POLICY["risk_hold_score"] and "Group Treasurer" not in roles:
        return False
    return True


def reject(p: Payment, user: str, reason: str) -> tuple[bool, str]:
    if p.status not in ("PENDING APPROVAL", "COMPLIANCE HOLD", "BLOCKED"):
        return False, f"{p.pay_id} is {p.status}"
    p.status = "REJECTED"
    p.issues.append(("INFO", "WF", f"Rejected by {USERS[user][0]}: {reason}"))
    return True, f"{p.pay_id} rejected"
