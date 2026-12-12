"""Statement categorisation and the auto-reconciliation rule cascade."""
from __future__ import annotations

import re
from itertools import combinations

from .controls import name_similarity, screen
from .models import Entry, ExpectedItem
from .refdata import POLICY

# camt bank transaction codes (Domain, Family, Sub-family) -> flow code. '*' = any.
BTC_RULES = [
    (("ACMT", "MDOP", "CHRG"), "BNK-FEE"),
    (("PMNT", "*", "CHRG"), "BNK-FEE"),
    (("LDAS", "*", "INTR"), "BNK-PRF"),
    (("CAMT", "ACCB", "*"), "IC-SWEEP"),
    (("FORX", "*", "*"), "TRS-FX"),
    (("PMNT", "RCDT", "*"), "REC-CUST"),
    (("PMNT", "ICDT", "*"), "PAY-SUPP"),
]
MT_TYPE_RULES = {"NCHG": "BNK-FEE", "NINT": "BNK-PRF", "NCOM": "BNK-FEE"}
NARRATIVE_RULES = [
    (r"SWEEP|ZBA|CASH CONCENTRATION", "IC-SWEEP"),
    (r"MURABAHA|PROFIT|INTEREST", "BNK-PRF"),
    (r"\bFEE\b|CHARGE|COMMISSION", "BNK-FEE"),
    (r"PAYROLL|SALAR|WPS", "PAY-PAYR"),
    (r"SADAD|VAT|GOSI|ZAKAT", "PAY-GOV"),
    (r"\bFX\b|SPOT|FORWARD", "TRS-FX"),
    (r"IPC-|MILESTONE|PPA", "REC-CUST"),
]
AUTO_POST = {"BNK-FEE", "BNK-PRF", "IC-SWEEP"}


def categorise(e: Entry) -> None:
    key = (e.btc_domain, e.btc_family, e.btc_subfamily)
    if e.btc_domain:
        for (d, f, s), code in BTC_RULES:
            if d == key[0] and f in ("*", key[1]) and s in ("*", key[2]):
                e.flow_code, e.category_rule = code, f"BTC {'/'.join(x for x in key if x)}"
                return
    if e.mt_type in MT_TYPE_RULES:
        e.flow_code, e.category_rule = MT_TYPE_RULES[e.mt_type], f"MT940 type {e.mt_type}"
        return
    text = f"{e.narrative} {e.remittance}".upper()
    for pattern, code in NARRATIVE_RULES:
        if re.search(pattern, text):
            e.flow_code, e.category_rule = code, f"Narrative /{pattern}/"
            return
    e.flow_code = "REC-CUST" if e.cdi == "CRDT" else "OTH"
    e.category_rule = "Direction default" if e.cdi == "CRDT" else "Unclassified"


REF_RE = re.compile(r"\b(?:INV|IPC|PI|RE|PPA|FX)-[A-Z0-9-]+\b")


def _refs(e: Entry) -> set[str]:
    return set(REF_RE.findall(f"{e.remittance} {e.narrative}".upper()))


def _who(e: Entry) -> str:
    return e.counterparty or e.narrative


def reconcile(entries: list[Entry], expected: list[ExpectedItem]) -> dict:
    """Run the rule cascade. Mutates entries/expected statuses and returns statistics."""
    open_items = [x for x in expected if x.status == "OPEN"]
    by_rule = {}

    def match(e: Entry, items: list[ExpectedItem], rule: str):
        e.recon_status, e.recon_rule = "MATCHED", rule
        e.matched_to = ", ".join(x.item_id for x in items)
        if items[0].flow_code:
            e.flow_code = items[0].flow_code
        for x in items:
            x.status = "MATCHED"
            open_items.remove(x)
        by_rule[rule] = by_rule.get(rule, 0) + 1

    pending = [e for e in entries if e.recon_status == "OPEN"]
    # R1 EndToEndId
    for e in list(pending):
        if not e.e2e_id:
            continue
        cand = [x for x in open_items if x.e2e_id and x.e2e_id == e.e2e_id and x.acct_id == e.acct_id
                and abs(x.amount - e.signed) < 0.005]
        if len(cand) == 1:
            match(e, cand, "R1 EndToEndId")
            pending.remove(e)
    # R2 Reference + amount
    for e in list(pending):
        refs = _refs(e)
        if not refs:
            continue
        cand = [x for x in open_items if x.acct_id == e.acct_id and x.reference.upper() in refs
                and abs(x.amount - e.signed) < 0.005]
        if len(cand) == 1:
            match(e, cand, "R2 Reference + amount")
            pending.remove(e)
    # R3 Amount + date window + counterparty similarity (unique candidate)
    for e in list(pending):
        cand = []
        for x in open_items:
            if x.acct_id != e.acct_id or abs(x.amount - e.signed) >= 0.005:
                continue
            window = 45 if x.kind == "AR_INVOICE" else 3
            if abs((e.value_date - x.expected_date).days) > window:
                continue
            if name_similarity(_who(e), x.counterparty) >= 0.6 or x.counterparty.upper()[:10] in _who(e).upper():
                cand.append(x)
        if len(cand) == 1:
            match(e, cand, "R3 Amount + date + counterparty")
            pending.remove(e)
    # R4 One receipt settling several invoices of the same customer
    for e in list(pending):
        if e.cdi != "CRDT":
            continue
        pool = [x for x in open_items if x.acct_id == e.acct_id and x.kind == "AR_INVOICE"
                and name_similarity(_who(e), x.counterparty) >= 0.6]
        found = None
        for k in range(2, min(4, len(pool)) + 1):
            for combo in combinations(pool, k):
                if abs(sum(x.amount for x in combo) - e.amount) < 0.005:
                    found = list(combo)
                    break
            if found:
                break
        if found:
            match(e, found, f"R4 One-to-many ({len(found)} invoices)")
            pending.remove(e)
    # R5 Bank-originated items auto-posted by category
    for e in list(pending):
        if e.flow_code in AUTO_POST:
            e.recon_status, e.recon_rule = "AUTO-POSTED", f"R5 Auto-post {e.flow_code}"
            by_rule[e.recon_rule] = by_rule.get(e.recon_rule, 0) + 1
            pending.remove(e)
    # Exceptions, with screening of unknown counterparties
    for e in pending:
        e.recon_status = "EXCEPTION"
        sim, hit = screen(_who(e).replace("TRF TO ", ""))
        e.recon_rule = (f"Unrecognised – counterparty resembles watch-list '{hit}' ({sim:.2f}): escalate"
                        if sim >= POLICY["screening_threshold"] - 0.1 else "No rule matched – manual review")
    total = len(entries)
    auto = sum(e.recon_status in ("MATCHED", "AUTO-POSTED") for e in entries)
    by_rule = {}
    for e in entries:
        if e.recon_status in ("MATCHED", "AUTO-POSTED"):
            key = e.recon_rule if not e.recon_rule.startswith("R4") else "R4 One-to-many"
            by_rule[key] = by_rule.get(key, 0) + 1
    return {"total": total, "auto": auto, "exceptions": total - auto,
            "rate": auto / total if total else 0.0, "by_rule": by_rule}


def suggestions(e: Entry, expected: list[ExpectedItem], n: int = 3) -> list[tuple[float, ExpectedItem]]:
    """Score open items for an exception to help the analyst."""
    scored = []
    for x in expected:
        if x.status != "OPEN" or x.acct_id != e.acct_id or (x.amount > 0) != (e.signed > 0):
            continue
        amt = 1 - min(abs(abs(x.amount) - e.amount) / max(e.amount, 1), 1)
        nm = name_similarity(_who(e), x.counterparty)
        scored.append((round(0.6 * amt + 0.4 * nm, 3), x))
    return sorted(scored, key=lambda t: -t[0])[:n]
