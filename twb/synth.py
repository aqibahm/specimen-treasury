"""Deterministic synthetic data for the fictional Specimen Group.

The scenario is a Thursday in December 2026 (KSA weekend is Friday–Saturday). Yesterday's bank
statements have arrived; today's ERP payment run is waiting in the payment factory. Data
quality problems are planted on purpose so that every control has something to catch.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import iban as ibanlib
from .models import Beneficiary, Deal, Entry, ExpectedItem, Payment, Statement
from .refdata import ACCOUNTS, BANKS

AS_OF = date(2026, 12, 10)          # Thursday
PRIOR = date(2026, 12, 9)           # statement date
SUBMITTED_AT = datetime(2026, 12, 10, 11, 30)


def _sa_iban(bank_code: str, n: int) -> str:
    return ibanlib.make_iban("SA", bank_code + f"{n:018d}")


def beneficiaries() -> dict[str, Beneficiary]:
    b = []
    add = b.append
    # Saudi suppliers and subcontractors (SAR)
    add(Beneficiary("B001", "Structural steel supplier (KSA)", _sa_iban("94", 5501), "ZBKASAR0", "SA", "Riyadh",
                    "Test Street", "4410", "12271", avg_payment=1_150_000))
    add(Beneficiary("B002", "Cable supplier (KSA)", _sa_iban("95", 5502), "ZBKBSAR0", "SA", "Dammam",
                    "Test Street", "2208", "32241", avg_payment=640_000))
    add(Beneficiary("B003", "Logistics provider (KSA)", _sa_iban("94", 5503), "ZBKASAR0", "SA", "Riyadh",
                    created=date(2023, 5, 1), bank_details_changed=AS_OF - timedelta(days=1), changed_by="omar",
                    avg_payment=85_000))
    add(Beneficiary("B004", "Civil works contractor (KSA)", _sa_iban("95", 5504), "ZBKBSAR0", "SA", "Jeddah",
                    avg_payment=2_300_000))
    add(Beneficiary("B005", "Transformer servicing firm (KSA)", _sa_iban("94", 5505), "ZBKASAR0", "SA", "Jubail",
                    bank_status="CLOSED", avg_payment=410_000))
    add(Beneficiary("B006", "Crane hire firm (KSA)", _sa_iban("95", 5506), "ZBKBSAR0", "SA", "Riyadh",
                    avg_payment=120_000))
    add(Beneficiary("B007", "Ready-mix concrete supplier (KSA)", _sa_iban("94", 5507), "ZBKASAR0", "SA", "Madinah",
                    avg_payment=380_000))
    add(Beneficiary("B008", "Electrical subcontractor (KSA)", _sa_iban("95", 5508), "ZBKBSAR0", "SA", "Jazan",
                    avg_payment=1_750_000))
    add(Beneficiary("B009", "Safety equipment supplier (KSA)", _sa_iban("94", 5509), "ZBKASAR0", "SA", "Riyadh",
                    avg_payment=18_000))
    bad = _sa_iban("95", 5510)
    bad = bad[:2] + ("00" if bad[2:4] != "00" else "01") + bad[4:]     # corrupt the check digits
    add(Beneficiary("B010", "General trading vendor (KSA)", bad, "ZBKBSAR0", "SA", "Riyadh", avg_payment=55_000))
    add(Beneficiary("B011", "Port services agent (KSA)", _sa_iban("94", 5511), "ZBKASAR0", "SA", "Jeddah",
                    bank_status="UNKNOWN", avg_payment=96_000))
    add(Beneficiary("B012", "Fencing and security contractor (KSA)", _sa_iban("95", 5512), "ZBKBSAR0", "SA", "Buraydah",
                    created=AS_OF - timedelta(days=9), avg_payment=0))
    add(Beneficiary("B013", "Tax Authority (SADAD)", _sa_iban("94", 9001), "ZBKASAR0", "SA", "Riyadh",
                    avg_payment=2_100_000))
    add(Beneficiary("B014", "Social Insurance (SADAD)", _sa_iban("94", 9002), "ZBKASAR0", "SA", "Riyadh",
                    avg_payment=730_000))
    add(Beneficiary("B015", "Employees – WPS payroll file", _sa_iban("92", 9100), "BETASAR0", "SA", "Riyadh",
                    avg_payment=4_800_000))
    # International suppliers
    add(Beneficiary("B020", "Battery cell manufacturer (China)", "6222000011112222", "ZBNKCNS0", "CN", "Hefei",
                    "Test Street", "88", "230088", avg_payment=1_900_000))
    add(Beneficiary("B021", "Cable manufacturer (China)", "6222000033334444", "ZBNKCNS0", "CN", None,
                    avg_payment=420_000))
    add(Beneficiary("B022", "Switchgear manufacturer (Germany)", ibanlib.make_iban("DE", "50070010" + "0123456789"),
                    "ZBNKDEF0", "DE", "Mannheim", "Test Street", "12", "68169", avg_payment=310_000))
    add(Beneficiary("B023", "Listed Test Entity One FZ-E", ibanlib.make_iban("AE", "026" + "0000000012345678"),
                    "ZBNKAEA0", "AE", "Dubai", created=AS_OF - timedelta(days=4), avg_payment=0))
    add(Beneficiary("B024", "Marine coatings supplier (UAE)", ibanlib.make_iban("AE", "026" + "0000000022223333"),
                    "ZBNKAEA0", "AE", "Sharjah", avg_payment=260_000))
    add(Beneficiary("B025", "Steel stockist (UAE)", ibanlib.make_iban("AE", "026" + "0000000044445555"),
                    "ZBNKAEA0", "AE", "Sharjah", avg_payment=540_000))
    add(Beneficiary("B026", "Subsea tooling supplier (UK)", ibanlib.make_iban("GB", "ZBNK" + "400515" + "31926819"),
                    "ZBNKGB20", "GB", "Aberdeen", "Test Street", "7", "AB12 3BX", avg_payment=95_000))
    add(Beneficiary("B027", "ROV services contractor (UK)", ibanlib.make_iban("GB", "ZBNK" + "400515" + "44120077"),
                    "ZBNKGB20", "GB", "Aberdeen", avg_payment=140_000))
    add(Beneficiary("B028", "Heavy-lift carrier (Korea)", "110223344556", "ZBNKKRS0", "KR", "Busan",
                    avg_payment=780_000))
    return {x.ben_id: x for x in b}


# Today's ERP payment run (requested for today unless stated).
_RUN = [
    # (entity, debit account, beneficiary, amount, ccy, flow, invoice, requested offset days, urgent, source)
    ("SPC-EPC", "EPC-ALPHA-SAR", "B001", 1_284_500.00, "SAR", "PAY-SUPP", "INV-NSS-7781", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B002", 612_300.00, "SAR", "PAY-SUPP", "INV-ECC-22019", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B002", 612_300.00, "SAR", "PAY-SUPP", "INV-ECC-22019", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B003", 92_750.00, "SAR", "PAY-SUPP", "INV-DL-3310", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B004", 2_450_000.00, "SAR", "PAY-SUBC", "IPC-SAF-014", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B005", 405_900.00, "SAR", "PAY-SUPP", "INV-GTS-0907", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B006", 118_400.00, "SAR", "PAY-SUPP", "INV-RCR-1188", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B007", 377_215.50, "SAR", "PAY-SUPP", "INV-HRC-5402", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B008", 1_690_000.00, "SAR", "PAY-SUBC", "IPC-TEC-009", 1, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B009", 17_480.00, "SAR", "PAY-SUPP", "INV-SSS-0451", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B010", 54_900.00, "SAR", "PAY-SUPP", "INV-AMT-0098", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B011", 96_120.00, "SAR", "PAY-SUPP", "INV-JPS-6620", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-SAR", "B012", 240_000.00, "SAR", "PAY-SUPP", "INV-QFS-0001", 0, True, "ERP"),
    ("SPC-EPC", "EPC-GAMMA-SAR", "B013", 2_084_330.00, "SAR", "PAY-GOV", "VAT-Q4-ADV", 0, False, "TREASURY"),
    ("SPC-EPC", "EPC-GAMMA-SAR", "B014", 731_640.00, "SAR", "PAY-GOV", "GOSI-2026-11", 0, False, "TREASURY"),
    ("SPC-EPC", "EPC-BETA-SAR", "B015", 4_812_000.00, "SAR", "PAY-PAYR", "WPS-2026-12", 0, False, "TREASURY"),
    ("SPC-EPC", "EPC-ALPHA-USD", "B020", 1_250_000.00, "USD", "PAY-SUPP", "PI-HEC-2026-118", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-USD", "B021", 418_600.00, "USD", "PAY-SUPP", "PI-NCW-4471", 0, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-USD", "B028", 776_000.00, "USD", "PAY-SUPP", "INV-BHL-2207", 1, False, "ERP"),
    ("SPC-EPC", "EPC-ALPHA-EUR", "B022", 455_000.00, "EUR", "PAY-SUPP", "RE-2026-11873", 0, False, "ERP"),
    ("SPC-MAR", "MAR-DELTA-AED", "B023", 368_000.00, "AED", "PAY-SUPP", "INV-NWT-0001", 0, False, "ERP"),
    ("SPC-MAR", "MAR-DELTA-AED", "B024", 254_800.00, "AED", "PAY-SUPP", "INV-SMC-3390", 0, False, "ERP"),
    ("SPC-MAR", "MAR-DELTA-AED", "B025", 1_890_000.00, "AED", "PAY-SUPP", "INV-HST-7712", 0, False, "ERP"),
    ("SPC-SUB", "SUB-EPSL-GBP", "B026", 96_450.00, "GBP", "PAY-SUPP", "INV-AST-15520", 0, False, "ERP"),
    ("SPC-SUB", "SUB-EPSL-GBP", "B027", 152_300.00, "GBP", "PAY-SUPP", "INV-GRS-0882", 0, False, "ERP"),
]


def payment_run() -> list[Payment]:
    out = []
    for i, (ent, acct, ben, amt, ccy, flow, inv, off, urgent, src) in enumerate(_RUN, 1):
        doc = 1500004700 + i
        creator = "ravi" if src == "ERP" else "sara"
        out.append(Payment(
            pay_id=f"PAY-{AS_OF:%Y%m%d}-{i:04d}", entity=ent, debit_acct=acct, ben_id=ben, amount=amt, ccy=ccy,
            requested_date=AS_OF + timedelta(days=off), flow_code=flow, invoice_ref=inv,
            remittance=inv, e2e_id=f"{ent.split('-')[1]}{doc}",
            created_by=creator, source=src, urgent=urgent))
    return out


# Yesterday's payments (already sent and executed on PRIOR) – expected on the statements.
_HISTORY = [
    ("EPC-ALPHA-SAR", "B007", 412_600.00, "INV-HRC-5377"),
    ("EPC-ALPHA-SAR", "B009", 9_870.00, "INV-SSS-0447"),
    ("EPC-ALPHA-SAR", "B006", 64_300.00, "INV-RCR-1161"),
    ("EPC-ALPHA-SAR", "B001", 980_000.00, "INV-NSS-7740"),
    ("EPC-ALPHA-USD", "B020", 640_000.00, "PI-HEC-2026-109"),
    ("EPC-BETA-SAR", "B008", 1_120_000.00, "IPC-TEC-008"),       # MT940 bank, no E2E but invoice in narrative
    ("EPC-BETA-SAR", "B004", 715_500.00, "IPC-SAF-013"),         # MT940, no E2E, no ref -> amount/date/name
    ("MAR-DELTA-AED", "B024", 118_250.00, "INV-SMC-3361"),
    ("MAR-DELTA-AED", "B025", 302_400.00, "INV-HST-7690"),
    ("SUB-EPSL-GBP", "B026", 41_200.00, "INV-AST-15488"),
    ("PV-GAMMA-SAR", "B008", 266_000.00, "IPC-TEC-PV-03"),
]

# Open AR invoices (customer milestone billing) that receipts should clear.
_AR = [
    ("AR-001", "EPC-GAMMA-SAR", "Al-Noor Utility Co.", 8_640_000.00, "IPC-NJR-BESS-07"),
    ("AR-002", "EPC-GAMMA-SAR", "Renewables developer client", 1_200_000.00, "IPC-WED-031"),
    ("AR-003", "EPC-GAMMA-SAR", "Renewables developer client", 950_000.00, "IPC-WED-032"),
    ("AR-004", "EPC-GAMMA-SAR", "Renewables developer client", 610_500.00, "IPC-WED-033"),
    ("AR-005", "EPC-GAMMA-SAR", "Water utility client Co.", 2_315_000.00, "IPC-EPW-112"),
    ("AR-006", "MAR-DELTA-AED", "Offshore operator client Services", 1_480_000.00, "INV-MAR-2026-221"),
    ("AR-007", "SUB-EPSL-GBP", "UK energy client Ltd", 286_000.00, "INV-SUB-77104"),
    ("AR-008", "PV-GAMMA-SAR", "Power Offtaker (PPA)", 4_105_000.00, "PPA-INV-2026-11"),
    ("AR-009", "EPC-GAMMA-SAR", "Al-Noor Utility Co.", 5_200_000.00, "IPC-NJR-BESS-08"),   # stays open
]

OPENING = {
    "HQ-ALPHA-SAR": 48_200_000.00, "HQ-ALPHA-USD": 3_150_000.00, "HQ-BETA-SAR": 25_000_000.00,
    "EPC-ALPHA-SAR": 9_800_000.00, "EPC-ALPHA-USD": 2_400_000.00, "EPC-ALPHA-EUR": 180_000.00,
    "EPC-BETA-SAR": 6_500_000.00, "EPC-GAMMA-SAR": 4_200_000.00, "PV-GAMMA-SAR": 12_600_000.00,
    "MAR-DELTA-AED": 5_300_000.00, "MAR-DELTA-USD": 900_000.00, "SUB-EPSL-GBP": 1_150_000.00,
}
LAST_SEQ = {a: 300 + i * 7 for i, a in enumerate(ACCOUNTS)}     # last imported sequence numbers


@dataclass
class Scenario:
    beneficiaries: dict
    payments: list
    statements: list
    expected: list
    ar_open: list
    deals: list
    last_seq: dict
    planted: dict = field(default_factory=dict)


def _ref(rng, prefix="FT"):
    return f"{prefix}{rng.randint(25300000, 25399999)}"


def build_statements(rng: random.Random, bens: dict) -> tuple[list[Statement], list[ExpectedItem]]:
    entries: dict[str, list[Entry]] = {a: [] for a in ACCOUNTS}
    expected: list[ExpectedItem] = []

    # 1. Yesterday's executed payments
    for i, (acct, ben_id, amt, inv) in enumerate(_HISTORY, 1):
        ben = bens[ben_id]
        e2e = f"{ACCOUNTS[acct].entity.split('-')[1]}{1500004600 + i}"
        expected.append(ExpectedItem(f"PAY-{PRIOR:%Y%m%d}-{i:04d}", acct, PRIOR, -amt, ACCOUNTS[acct].ccy,
                                     ben.name, inv, e2e, "PAYMENT", "PAY-SUPP"))
        carries = BANKS[ACCOUNTS[acct].bic].carries_e2e
        narrative = f"TRF TO {ben.name.upper()}"
        rem = inv
        if acct == "EPC-BETA-SAR" and inv == "IPC-SAF-013":
            rem = ""                       # bank strips the reference entirely
            narrative = f"OUTWARD TRF {ben.name.upper()[:18]}"
        entries[acct].append(Entry(acct, PRIOR, PRIOR, amt, "DBIT", _ref(rng), "PMNT", "ICDT",
                                   "DMCT" if ACCOUNTS[acct].ccy in ("SAR",) else "XBCT", "NTRF",
                                   e2e if carries else "", ben.name, rem,
                                   f"{narrative} {rem}".strip()))

    # 2. Customer receipts
    entries["EPC-GAMMA-SAR"].append(Entry("EPC-GAMMA-SAR", PRIOR, PRIOR, 8_640_000.00, "CRDT", _ref(rng), "PMNT",
                                          "RCDT", "DMCT", "NTRF", "", "BATTERY STORAGE CLIENT CO", "IPC-NJR-BESS-07",
                                          "INWARD TRF BATTERY STORAGE CLIENT CO IPC-NJR-BESS-07"))
    entries["EPC-GAMMA-SAR"].append(Entry("EPC-GAMMA-SAR", PRIOR, PRIOR, 2_760_500.00, "CRDT", _ref(rng), "PMNT",
                                          "RCDT", "DMCT", "NTRF", "", "RENEWABLES DEVELOPER CLIENT",
                                          "PAYMENT DEC BATCH", "INWARD TRF RENEWABLES DEVELOPER CLIENT"))
    entries["EPC-GAMMA-SAR"].append(Entry("EPC-GAMMA-SAR", PRIOR, PRIOR, 2_315_000.00, "CRDT", _ref(rng), "PMNT",
                                          "RCDT", "DMCT", "NTRF", "", "WATER UTILITY CLIENT COMPANY", "",
                                          "INWARD TRF WATER UTILITY CLIENT COMPANY"))
    entries["EPC-GAMMA-SAR"].append(Entry("EPC-GAMMA-SAR", PRIOR, PRIOR, 187_350.00, "CRDT", _ref(rng), "PMNT",
                                          "RCDT", "DMCT", "NTRF", "", "UNKNOWN REMITTER 4471", "",
                                          "INWARD TRF REF 99812"))
    entries["MAR-DELTA-AED"].append(Entry("MAR-DELTA-AED", PRIOR, PRIOR, 1_480_000.00, "CRDT", _ref(rng), "PMNT",
                                          "RCDT", "DMCT", "NTRF", "", "OFFSHORE OPERATOR CLIENT SERVICES", "INV-MAR-2026-221",
                                          "INWARD TT OFFSHORE OPERATOR CLIENT SERVICES INV-MAR-2026-221"))
    entries["SUB-EPSL-GBP"].append(Entry("SUB-EPSL-GBP", PRIOR, PRIOR, 286_000.00, "CRDT", _ref(rng), "PMNT",
                                         "RCDT", "DMCT", "NTRF", "", "UK energy client Ltd", "INV-SUB-77104",
                                         "FASTER PAYMENT UK ENERGY CLIENT"))
    entries["PV-GAMMA-SAR"].append(Entry("PV-GAMMA-SAR", PRIOR, PRIOR, 4_105_000.00, "CRDT", _ref(rng), "PMNT",
                                         "RCDT", "DMCT", "NTRF", "", "POWER OFFTAKER PPA", "PPA-INV-2026-11",
                                         "PPA SETTLEMENT NOV 2026"))

    # 3. Bank-originated items
    entries["EPC-ALPHA-SAR"].append(Entry("EPC-ALPHA-SAR", PRIOR, PRIOR, 1_265.00, "DBIT", _ref(rng, "CH"), "ACMT",
                                          "MDOP", "CHRG", "NCHG", "", "", "", "MONTHLY ACCOUNT AND RTGS CHARGES"))
    entries["EPC-ALPHA-USD"].append(Entry("EPC-ALPHA-USD", PRIOR, PRIOR, 35.00, "DBIT", _ref(rng, "CH"), "PMNT",
                                          "ICDT", "CHRG", "NCHG", "", "", "", "SWIFT OUTWARD CHARGE"))
    entries["HQ-BETA-SAR"].append(Entry("HQ-BETA-SAR", PRIOR, PRIOR, 96_438.36, "CRDT", _ref(rng, "MB"), "LDAS",
                                        "FTDP", "INTR", "NINT", "", "", "", "MURABAHA PROFIT DEAL MB-2026-044"))
    entries["HQ-BETA-SAR"].append(Entry("HQ-BETA-SAR", PRIOR, PRIOR, 410.00, "DBIT", _ref(rng, "CH"), "ACMT",
                                        "MDOP", "CHRG", "NCHG", "", "", "", "H2H SERVICE FEE NOV"))
    # Zero-balance sweep: EPC collections -> EPC operating header (same bank group, booked both sides)
    sweep_amt = 3_000_000.00
    entries["EPC-GAMMA-SAR"].append(Entry("EPC-GAMMA-SAR", PRIOR, PRIOR, sweep_amt, "DBIT", _ref(rng, "SW"), "CAMT",
                                          "ACCB", "ZABA", "NTRF", "", "SPECIMEN CONTRACTING", "",
                                          "CASH CONCENTRATION SWEEP TO OPERATING"))
    entries["EPC-ALPHA-SAR"].append(Entry("EPC-ALPHA-SAR", PRIOR, PRIOR, sweep_amt, "CRDT", _ref(rng, "SW"), "CAMT",
                                          "ACCB", "ZABA", "NTRF", "", "SPECIMEN CONTRACTING", "",
                                          "CASH CONCENTRATION SWEEP FROM COLLECTIONS"))
    expected.append(ExpectedItem("TRS-SWP-001", "EPC-GAMMA-SAR", PRIOR, -sweep_amt, "SAR", "Specimen Contracting",
                                 "ZBA", "", "TREASURY", "IC-SWEEP"))
    # FX: HQ bought USD 400,000 against SAR (spot settled yesterday)
    entries["HQ-ALPHA-USD"].append(Entry("HQ-ALPHA-USD", PRIOR, PRIOR, 400_000.00, "CRDT", _ref(rng, "FX"), "FORX",
                                         "SPOT", "OTHR", "NTRF", "FX-2026-1207", "TEST BANK ALPHA TREASURY", "FX-2026-1207",
                                         "FX SPOT FX-2026-1207 BUY USD SELL SAR"))
    entries["HQ-ALPHA-SAR"].append(Entry("HQ-ALPHA-SAR", PRIOR, PRIOR, 1_500_400.00, "DBIT", _ref(rng, "FX"), "FORX",
                                         "SPOT", "OTHR", "NTRF", "FX-2026-1207", "TEST BANK ALPHA TREASURY", "FX-2026-1207",
                                         "FX SPOT FX-2026-1207 BUY USD SELL SAR"))
    expected.append(ExpectedItem("FX-2026-1207-B", "HQ-ALPHA-USD", PRIOR, 400_000.00, "USD", "Test Bank Alpha Treasury",
                                 "FX-2026-1207", "FX-2026-1207", "TREASURY", "TRS-FX"))
    expected.append(ExpectedItem("FX-2026-1207-S", "HQ-ALPHA-SAR", PRIOR, -1_500_400.00, "SAR", "Test Bank Alpha Treasury",
                                 "FX-2026-1207", "FX-2026-1207", "TREASURY", "TRS-FX"))
    # Unknown direct debit -> exception
    entries["MAR-DELTA-AED"].append(Entry("MAR-DELTA-AED", PRIOR, PRIOR, 12_480.00, "DBIT", _ref(rng, "DD"), "PMNT",
                                          "RDDT", "PMDD", "NDDT", "", "", "", "DD TELECOM PROVIDER 88120034"))
    entries["MAR-DELTA-AED"].append(Entry("MAR-DELTA-AED", PRIOR, PRIOR, 22_000.00, "DBIT", _ref(rng), "PMNT",
                                          "ICDT", "XBCT", "NTRF", "", "", "", "TRF TO LISTED TEST ENTITY FOUR SERVICES"))
    entries["MAR-DELTA-USD"].append(Entry("MAR-DELTA-USD", PRIOR, PRIOR, 25.00, "DBIT", _ref(rng, "CH"), "ACMT",
                                          "MDOP", "CHRG", "NCHG", "", "", "", "ACCOUNT MAINTENANCE FEE"))

    for x in _AR:
        ar_id, acct, cust, amt, ref = x
        expected.append(ExpectedItem(ar_id, acct, PRIOR + timedelta(days=rng.randint(-6, 3)), amt,
                                     ACCOUNTS[acct].ccy, cust, ref, "", "AR_INVOICE", "REC-CUST"))

    statements = []
    for acct_id, es in entries.items():
        acct = ACCOUNTS[acct_id]
        for k, e in enumerate(es, 1):
            e.entry_id = f"{acct_id}-{PRIOR:%m%d}-{k:03d}"
        opening = OPENING[acct_id]
        closing = round(opening + sum(e.signed for e in es), 2)
        seq = LAST_SEQ[acct_id] + 1
        if acct_id == "HQ-BETA-SAR":
            seq += 2                                    # planted: sequence gap
        stmt = Statement(acct_id, f"{acct_id[:8]}{PRIOR:%y%m%d}", seq, PRIOR, acct.ccy, opening, closing, es,
                         BANKS[acct.bic].statement_format, datetime(2026, 12, 10, 2, 15), available=closing)
        if acct_id == "MAR-DELTA-USD":
            stmt.closing = round(closing + 2_500.00, 2)  # planted: bank closing balance does not add up
            stmt.available = stmt.closing
        statements.append(stmt)
    return statements, expected


def deals() -> list[Deal]:
    return [
        Deal("FWD-EUR-001", "FX_FORWARD", "SPC-EPC", "EUR", 1_500_000, "USD", 1.0790, date(2026, 10, 14),
             date(2027, 1, 20), "Test Bank Alpha (Saudi)"),
        Deal("FWD-EUR-002", "WAAD_FORWARD", "SPC-EPC", "EUR", 1_000_000, "USD", 1.0835, date(2026, 11, 18),
             date(2027, 3, 17), "Test Bank Beta (Saudi, Islamic)"),
        Deal("FWD-CNY-001", "WAAD_FORWARD", "SPC-EPC", "CNY", 20_000_000, "USD", 1 / 7.05, date(2026, 11, 2),
             date(2027, 2, 10), "Test Bank Beta (Saudi, Islamic)"),
        Deal("FWD-GBP-001", "FX_FORWARD", "SPC-HQ", "GBP", 600_000, "USD", 1.2655, date(2026, 11, 25),
             date(2027, 1, 28), "Test Bank Epsilon (UK)", confirmed=False),
    ]


def scenario(seed: int = 7) -> Scenario:
    rng = random.Random(seed)
    bens = beneficiaries()
    stmts, expected = build_statements(rng, bens)
    return Scenario(bens, payment_run(), stmts, expected, [e for e in expected if e.kind == "AR_INVOICE"],
                    deals(), dict(LAST_SEQ),
                    planted={
                        "B010": "Invalid IBAN check digits",
                        "B021": "Cross-border beneficiary without structured town (CBPR+)",
                        "B003": "Bank details changed yesterday by Omar (cooling period + SoD)",
                        "B023": "Fuzzy match to fictional watch-list name",
                        "B002": "Same invoice submitted twice",
                        "B005": "Beneficiary account closed at bank (AC04)",
                        "B011": "Account unknown at bank (AC01)",
                        "EPC-ALPHA-EUR": "EUR payment exceeds balance (AM04)",
                        "HQ-BETA-SAR": "Statement sequence gap",
                        "MAR-DELTA-USD": "Statement closing balance does not add up",
                    })
