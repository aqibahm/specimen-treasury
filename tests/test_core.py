from datetime import date, datetime

import pytest

from twb import camt053, controls, fx, iban, mt940, pain001, recon
from twb.bizcal import execution_date, roll_forward
from twb.engine import Workbench
from twb.models import Entry, ExpectedItem, Statement
from twb.refdata import ACCOUNTS
from twb.synth import AS_OF, PRIOR, SUBMITTED_AT


@pytest.fixture(scope="module")
def wb():
    return Workbench.create()


# --- identifiers ------------------------------------------------------------------------------
def test_iban_known_example():
    assert iban.validate("SA0380000000608010167519") == (True, "")


def test_iban_generation_round_trip():
    for a in ACCOUNTS.values():
        assert iban.validate(a.iban)[0], a.acct_id


def test_iban_bad_check_digits():
    ok, why = iban.validate("SA0080000000608010167519")
    assert not ok and "mod-97" in why


def test_bic():
    assert iban.validate_bic("ALPHSAR0") and iban.validate_bic("EPSLGB20XXX")
    assert not iban.validate_bic("ALPH5ARI")


# --- calendars --------------------------------------------------------------------------------
def test_ksa_weekend_and_usd_calendar():
    fri = date(2026, 12, 11)
    assert roll_forward(fri, {"SA"}) == date(2026, 12, 13)          # Sunday is a KSA business day
    assert roll_forward(fri, {"SA", "US"}) == date(2026, 12, 14)    # ...but not a USD settlement day


def test_cutoff_moves_value_date():
    d, notes = execution_date(AS_OF, datetime(2026, 12, 10, 13, 30), "SA", "USD", "CROSS_BORDER")
    assert d == date(2026, 12, 14) and any("cut-off" in n for n in notes)


# --- statements -------------------------------------------------------------------------------
def _stmt():
    es = [Entry("EPC-ALPHA-SAR", PRIOR, PRIOR, 250000.0, "DBIT", "FT1", mt_type="NTRF", e2e_id="EPC1500000001",
                narrative="TRF TO ABC STEEL", remittance="INV-1"),
          Entry("EPC-ALPHA-SAR", PRIOR, PRIOR, 900000.0, "CRDT", "FT2", mt_type="NTRF", narrative="MILESTONE")]
    return Statement("EPC-ALPHA-SAR", "S1", 123, PRIOR, "SAR", 1_500_000.0, 2_150_000.0, es, "MT940")


def test_mt940_round_trip():
    s = _stmt()
    txt = mt940.write(s, ACCOUNTS["EPC-ALPHA-SAR"].iban, include_e2e=True)
    back = mt940.parse(txt, {ACCOUNTS["EPC-ALPHA-SAR"].iban: "EPC-ALPHA-SAR"})[0]
    assert back.opening == s.opening and back.closing == s.closing and back.seq_no == 123
    assert [e.signed for e in back.entries] == [-250000.0, 900000.0]
    assert back.entries[0].e2e_id == "EPC1500000001"


def test_camt053_round_trip():
    s = _stmt()
    xml = camt053.write([s], {a: x.iban for a, x in ACCOUNTS.items()}, {a: x.bic for a, x in ACCOUNTS.items()},
                        "M1", datetime(2026, 12, 10, 2, 0))
    back = camt053.parse(xml, {x.iban: a for a, x in ACCOUNTS.items()})[0]
    assert back.closing == 2_150_000.0 and back.entries[0].e2e_id == "EPC1500000001"


def test_planted_statement_problems(wb):
    status = {r["account"]: r for r in wb.import_log}
    assert status["MAR-DELTA-USD"]["status"] == "REJECTED"
    assert status["HQ-BETA-SAR"]["status"] == "ACCEPTED WITH WARNINGS"


# --- payment controls -------------------------------------------------------------------------
def test_planted_payment_problems(wb):
    by_ben = {}
    for p in wb.sc.payments:
        by_ben.setdefault(p.ben_id, []).append(p)
    rules = lambda b: {r for p in by_ben[b] for _, r, _ in p.issues}
    assert "R01" in rules("B010")         # bad IBAN
    assert "R03" in rules("B021")         # missing structured town (CBPR+)
    assert "R04" in rules("B002")         # duplicate invoice
    assert "R08" in rules("B023")         # watch-list fuzzy match
    assert "R09" in rules("B003")         # bank details changed yesterday


def test_segregation_of_duties():
    w = Workbench.create()
    p = next(x for x in w.sc.payments if x.ben_id == "B003" and x.status == "PENDING APPROVAL")
    ok, msg = w.approve(p.pay_id, "omar")
    assert not ok and "changed this beneficiary" in msg
    ok, msg = w.approve(p.pay_id, "ravi")
    assert not ok                      # AP specialist cannot approve (and created it)
    assert w.approve(p.pay_id, "lina")[0]
    assert p.status == "PENDING APPROVAL"  # risk hold needs the Group Treasurer too
    assert w.approve(p.pay_id, "faisal")[0]
    assert p.status == "APPROVED"


# --- pain.001 ---------------------------------------------------------------------------------
def test_pain001_lint_passes_and_catches_errors(wb):
    w = Workbench.create()
    w.auto_approve_demo()
    files = w.generate_files()
    for name, xml in files.items():
        if name.endswith(".xml"):
            findings = pain001.lint(xml, today=AS_OF)
            assert findings[0][0] == "OK", findings
    xml = next(v for k, v in files.items() if k.endswith(".xml"))
    broken = xml.replace(b"<NbOfTxs>", b"<NbOfTxs>9", 1)
    assert any(r == "NBOFTXS" for _, r, _ in pain001.lint(broken))


def test_full_lifecycle():
    w = Workbench.create()
    w.run_end_to_end()
    reasons = {r["reason"] for r in w.bank_results if r["status"] == "RJCT"}
    assert reasons == {"AM04", "AC04", "AC01"}
    assert w.recon_stats["rate"] > 0.9
    jl = w.journals()
    assert abs(sum(l["debit"] for l in jl) - sum(l["credit"] for l in jl)) < 0.01


# --- reconciliation ---------------------------------------------------------------------------
def test_one_to_many_receipt():
    e = Entry("EPC-GAMMA-SAR", PRIOR, PRIOR, 300.0, "CRDT", "X", counterparty="RENEWABLES DEVELOPER CLIENT")
    items = [ExpectedItem(f"A{i}", "EPC-GAMMA-SAR", PRIOR, amt, "SAR", "Renewables developer client", f"R{i}",
                          kind="AR_INVOICE") for i, amt in enumerate([100.0, 200.0, 50.0])]
    recon.reconcile([e], items)
    assert e.recon_status == "MATCHED" and e.recon_rule.startswith("R4")


def test_name_similarity_ignores_legal_suffixes():
    assert controls.name_similarity("WATER UTILITY CLIENT COMPANY", "Water utility client Co.") == 1.0


# --- FX ---------------------------------------------------------------------------------------
def test_forward_interest_rate_parity():
    # EUR/USD 1.08, USD 4.5%, EUR 2.5%, 90 days
    f = fx.forward("EUR", "USD", 90)
    assert f == pytest.approx(1.08 * (1 + 0.045 * 0.25) / (1 + 0.025 * 0.25), rel=1e-9)
    assert f > fx.spot("EUR", "USD")      # higher-yielding USD trades at a forward discount
