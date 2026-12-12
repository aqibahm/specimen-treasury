"""Canonical data model. Every bank format is parsed into, and generated from, these objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


@dataclass(frozen=True)
class Entity:
    code: str
    name: str
    country: str
    functional_ccy: str
    erp: str


@dataclass(frozen=True)
class Bank:
    bic: str
    name: str
    country: str
    channel: str            # SWIFT / H2H / API
    statement_format: str   # MT940 / camt.053
    pain001_version: str    # pain.001.001.09 / pain.001.001.03
    carries_e2e: bool = True  # does the bank return EndToEndId on statements?


@dataclass(frozen=True)
class Account:
    acct_id: str
    iban: str
    entity: str
    bic: str
    ccy: str
    gl_account: str
    purpose: str
    min_balance: float
    header: bool = False    # header account for the entity's sweeps


@dataclass
class Beneficiary:
    ben_id: str
    name: str
    account: str            # IBAN or local account number
    bic: str
    country: str
    town: Optional[str]
    street: Optional[str] = None
    building: Optional[str] = None
    postcode: Optional[str] = None
    created: date = date(2024, 1, 1)
    bank_details_changed: Optional[date] = None
    changed_by: Optional[str] = None
    bank_status: str = "OPEN"   # OPEN / CLOSED (known only to the bank simulator)
    avg_payment: float = 0.0


@dataclass
class Payment:
    pay_id: str
    entity: str
    debit_acct: str
    ben_id: str
    amount: float
    ccy: str
    requested_date: date
    flow_code: str
    invoice_ref: str
    remittance: str
    e2e_id: str
    created_by: str
    source: str = "ERP"          # ERP / TREASURY
    urgent: bool = False
    status: str = "IMPORTED"
    execution_date: Optional[date] = None
    ptype: str = ""
    issues: list = field(default_factory=list)      # (severity, rule, message)
    risk_score: int = 0
    risk_reasons: list = field(default_factory=list)
    approvals: list = field(default_factory=list)   # (user, role, timestamp)
    required_approvals: int = 1
    required_roles: tuple = ()
    bank_status: str = ""
    bank_reason: str = ""
    msg_id: str = ""


@dataclass
class Entry:
    """One statement line, normalised."""
    acct_id: str
    booking_date: date
    value_date: date
    amount: float                # always positive
    cdi: str                     # CRDT / DBIT
    bank_ref: str
    btc_domain: str = ""
    btc_family: str = ""
    btc_subfamily: str = ""
    mt_type: str = ""            # MT940 :61: transaction type, e.g. NTRF
    e2e_id: str = ""
    counterparty: str = ""
    remittance: str = ""
    narrative: str = ""
    entry_id: str = ""
    flow_code: str = ""
    category_rule: str = ""
    recon_status: str = "OPEN"   # OPEN / MATCHED / AUTO-POSTED / EXCEPTION
    recon_rule: str = ""
    matched_to: str = ""

    @property
    def signed(self) -> float:
        return self.amount if self.cdi == "CRDT" else -self.amount


@dataclass
class Statement:
    acct_id: str
    stmt_id: str
    seq_no: int
    stmt_date: date
    ccy: str
    opening: float               # signed
    closing: float               # signed
    entries: list
    source_format: str
    created: Optional[datetime] = None
    available: Optional[float] = None


@dataclass
class ExpectedItem:
    """Something we expect to see on a statement: a sent payment, an AR invoice, a forecast flow."""
    item_id: str
    acct_id: str
    expected_date: date
    amount: float                # signed (+ in, - out)
    ccy: str
    counterparty: str
    reference: str
    e2e_id: str = ""
    kind: str = "PAYMENT"        # PAYMENT / AR_INVOICE / TREASURY
    flow_code: str = ""
    status: str = "OPEN"


@dataclass
class Deal:
    deal_id: str
    deal_type: str               # FX_FORWARD / WAAD_FORWARD
    entity: str
    buy_ccy: str
    buy_amount: float
    sell_ccy: str
    rate: float                  # sell per 1 buy (e.g. USD per EUR)
    trade_date: date
    value_date: date
    counterparty: str
    confirmed: bool = True
