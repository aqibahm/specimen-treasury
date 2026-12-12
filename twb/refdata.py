"""Static (referential) data for the fictional 'Specimen Group'.

Everything here is invented for demonstration: entities, banks, BICs, accounts, people and
watch-list names. Bank codes inside IBANs are arbitrary; check digits are valid (mod-97).
Market rates are illustrative, not live quotes.
"""
from __future__ import annotations

from .iban import make_iban
from .models import Account, Bank, Entity

GROUP_NAME = "Specimen Group"
GROUP_SHORT = "Specimen Group"
REPORTING_CCY = "SAR"

ENTITIES = {
    e.code: e for e in [
        Entity("SPC-HQ", "Specimen Holding", "SA", "SAR", "SAP S/4HANA"),
        Entity("SPC-EPC", "Specimen Contracting", "SA", "SAR", "SAP S/4HANA"),
        Entity("SPC-PV", "Specimen Solar (SPV)", "SA", "SAR", "SAP S/4HANA"),
        Entity("SPC-MAR", "Specimen Marine Fabrication", "AE", "AED", "Oracle Fusion"),
        Entity("SPC-SUB", "Specimen Subsea", "GB", "GBP", "Dynamics 365"),
    ]
}

BANKS = {
    b.bic: b for b in [
        Bank("ALPHSAR0", "Test Bank Alpha (Saudi)", "SA", "SWIFT", "camt.053", "pain.001.001.09", True),
        Bank("BETASAR0", "Test Bank Beta (Saudi, Islamic)", "SA", "H2H", "MT940", "pain.001.001.03", False),
        Bank("GAMASAR0", "Test Bank Gamma (Saudi)", "SA", "API", "camt.053", "pain.001.001.09", True),
        Bank("DLTAAEA0", "Test Bank Delta (UAE)", "AE", "SWIFT", "MT940", "pain.001.001.03", False),
        Bank("EPSLGB20", "Test Bank Epsilon (UK)", "GB", "SWIFT", "camt.053", "pain.001.001.09", True),
    ]
}

_SA_CODE = {"ALPHSAR0": "91", "BETASAR0": "92", "GAMASAR0": "93"}


def _sa(bic: str, n: int) -> str:
    return make_iban("SA", _SA_CODE[bic] + f"{n:018d}")


ACCOUNTS = {
    a.acct_id: a for a in [
        Account("HQ-ALPHA-SAR", _sa("ALPHSAR0", 100001), "SPC-HQ", "ALPHSAR0", "SAR", "101010",
                "Group header / concentration", 5_000_000, header=True),
        Account("HQ-ALPHA-USD", _sa("ALPHSAR0", 100002), "SPC-HQ", "ALPHSAR0", "USD", "101011",
                "USD concentration", 500_000, header=True),
        Account("HQ-BETA-SAR", _sa("BETASAR0", 200001), "SPC-HQ", "BETASAR0", "SAR", "101012",
                "Murabaha deposits", 0),
        Account("EPC-ALPHA-SAR", _sa("ALPHSAR0", 100101), "SPC-EPC", "ALPHSAR0", "SAR", "101020",
                "Operating / supplier payments", 3_000_000, header=True),
        Account("EPC-ALPHA-USD", _sa("ALPHSAR0", 100102), "SPC-EPC", "ALPHSAR0", "USD", "101021",
                "Imports (USD)", 250_000),
        Account("EPC-ALPHA-EUR", _sa("ALPHSAR0", 100103), "SPC-EPC", "ALPHSAR0", "EUR", "101022",
                "Imports (EUR)", 100_000),
        Account("EPC-BETA-SAR", _sa("BETASAR0", 200101), "SPC-EPC", "BETASAR0", "SAR", "101023",
                "Payroll (WPS)", 500_000),
        Account("EPC-GAMMA-SAR", _sa("GAMASAR0", 300101), "SPC-EPC", "GAMASAR0", "SAR", "101024",
                "Project collections", 1_000_000),
        Account("PV-GAMMA-SAR", _sa("GAMASAR0", 300201), "SPC-PV", "GAMASAR0", "SAR", "101030",
                "SPV operating (lender-controlled)", 2_000_000, header=True),
        Account("MAR-DELTA-AED", make_iban("AE", "901" + "0000000000400101"), "SPC-MAR", "DLTAAEA0", "AED",
                "101040", "Operating (AED)", 750_000, header=True),
        Account("MAR-DELTA-USD", make_iban("AE", "901" + "0000000000400102"), "SPC-MAR", "DLTAAEA0", "USD",
                "101041", "Operating (USD)", 100_000),
        Account("SUB-EPSL-GBP", make_iban("GB", "EPSL" + "990011" + "50010001"), "SPC-SUB", "EPSLGB20", "GBP",
                "101050", "Operating (GBP)", 150_000, header=True),
    ]
}

# Lean, group-wide cash flow categories. Each drives cash position rows, forecast buckets and GL.
FLOW_CODES = {
    "REC-CUST": ("Customer milestone receipts", "IN", "118000", "Receipts"),
    "REC-ADV": ("Advance payments received", "IN", "118000", "Receipts"),
    "PAY-SUPP": ("Supplier payments", "OUT", "119000", "Operating payments"),
    "PAY-SUBC": ("Subcontractor payments", "OUT", "119000", "Operating payments"),
    "PAY-PAYR": ("Payroll (WPS)", "OUT", "119000", "Payroll"),
    "PAY-GOV": ("Government, tax and GOSI", "OUT", "119000", "Tax & government"),
    "BNK-FEE": ("Bank charges", "OUT", "681000", "Bank charges"),
    "BNK-PRF": ("Profit / interest received", "IN", "711000", "Finance income"),
    "FIN-DEBT": ("Debt service", "OUT", "250000", "Debt service"),
    "IC-SWEEP": ("Intercompany sweeps and funding", "BOTH", "150000", "Intercompany"),
    "TRS-FX": ("FX settlements", "BOTH", "119500", "FX"),
    "TRS-DEP": ("Deposit placements and maturities", "BOTH", "103000", "Investments"),
    "OTH": ("Unclassified", "BOTH", "999999", "Unclassified"),
}

# Users and roles (fictional).
USERS = {
    "sara": ("Sara Al-Qahtani", "Treasury Analyst"),
    "omar": ("Omar Haddad", "Treasury Analyst"),
    "lina": ("Lina Farouk", "Treasury Manager"),
    "faisal": ("Faisal Al-Dosari", "Group Treasurer"),
    "hana": ("Hana Rahman", "Group CFO"),
    "ravi": ("Ravi Menon", "AP Specialist"),
    "itadmin": ("IT Administrator", "System Administrator"),
}

APPROVER_ROLES = {"Treasury Analyst", "Treasury Manager", "Group Treasurer", "Group CFO"}

# Approval matrix in SAR equivalent: (lower bound, approvals required, roles of which at least one must approve)
APPROVAL_MATRIX = [
    (0, 1, ("Treasury Analyst", "Treasury Manager", "Group Treasurer")),
    (100_000, 2, ("Treasury Manager", "Group Treasurer")),
    (1_000_000, 2, ("Group Treasurer", "Group CFO")),
]

# Illustrative market data (NOT live): spot rates as units of currency per 1 USD, and money-market rates.
SPOT_PER_USD = {"USD": 1.0, "SAR": 3.75, "AED": 3.6725, "EUR": 1 / 1.08, "GBP": 1 / 1.27, "CNY": 7.10}
MM_RATES = {"USD": 0.045, "SAR": 0.050, "AED": 0.043, "EUR": 0.025, "GBP": 0.040, "CNY": 0.018}


def to_sar(amount: float, ccy: str) -> float:
    return amount / SPOT_PER_USD[ccy] * SPOT_PER_USD["SAR"]


# Fictional watch-list used to demonstrate screening logic. Not a real sanctions list.
WATCHLIST = ["Listed Test Entity One FZE", "Listed Test Entity Two LLC", "Listed Test Entity Three", "Listed Test Entity Four Services"]

# Treasury policy parameters used by the controls.
POLICY = {
    "new_beneficiary_days": 30,
    "bank_change_cooling_days": 7,
    "hedge_ratio_0_3m": 0.80,
    "hedge_ratio_3_6m": 0.50,
    "hedge_ratio_6_12m": 0.25,
    "risk_hold_score": 50,
    "screening_threshold": 0.86,
}
