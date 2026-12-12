"""13-week rolling cash forecast (direct method) and forecast-vs-actual variance."""
from __future__ import annotations

import random
from datetime import date, timedelta

import pandas as pd

WEEKS = 13
MIN_BUFFER_SAR = 60_000_000
UNDRAWN_RCF_SAR = 250_000_000

ROWS = ["Customer milestone receipts", "Advance payments received", "Supplier & subcontractor payments",
        "Payroll (WPS)", "Tax & government", "Debt service", "Capex & equipment imports"]


def week_start(d: date) -> date:
    """KSA business week starts on Sunday."""
    return d - timedelta(days=(d.weekday() + 1) % 7)


def build(as_of: date, opening_sar: float, receipt_delay_weeks: int = 0, receipt_haircut: float = 0.0,
          seed: int = 11) -> pd.DataFrame:
    rng = random.Random(seed)
    start = week_start(as_of)
    weeks = [start + timedelta(weeks=i) for i in range(WEEKS)]
    data = {r: [0.0] * WEEKS for r in ROWS}

    def put(row, d, amount):
        idx = (week_start(d) - start).days // 7
        if 0 <= idx < WEEKS:
            data[row][idx] += amount

    # Customer milestones (probability-weighted), shifted by scenario delay and haircut
    milestones = [(21, 14.2e6, .95), (28, 5.2e6, .9), (38, 22.5e6, .85), (49, 8.9e6, .9), (56, 31.0e6, .75),
                  (66, 6.4e6, .95), (73, 18.7e6, .8), (84, 12.3e6, .85), (2, 4.1e6, 1.0), (45, 4.1e6, 1.0),
                  (76, 4.1e6, 1.0)]
    for days, amt, prob in milestones:
        put(ROWS[0], as_of + timedelta(days=days + 7 * receipt_delay_weeks), amt * prob * (1 - receipt_haircut))
    put(ROWS[1], as_of + timedelta(days=60), 40.0e6 * (1 - receipt_haircut))         # new BESS contract advance
    # Supplier & subcontractor AP: weekly base plus lumpy items
    for i, w in enumerate(weeks):
        data[ROWS[2]][i] -= rng.uniform(3.5e6, 6.5e6)
    for days, amt in [(9, 9.0e6), (35, 6.5e6), (63, 12.0e6)]:
        put(ROWS[2], as_of + timedelta(days=days), -amt)
    # Payroll on the 27th, GOSI on the 15th, VAT quarterly, zakat annual
    for m in range(4):
        y, mo = (as_of.year + (as_of.month + m - 1) // 12, (as_of.month + m - 1) % 12 + 1)
        put(ROWS[3], date(y, mo, 27), -4.85e6)
        put(ROWS[4], date(y, mo, 15), -0.74e6)
    put(ROWS[4], date(2027, 1, 31), -6.3e6)       # VAT return Q4
    put(ROWS[4], date(2027, 2, 28), -9.8e6)       # zakat (illustrative timing)
    for d in (date(2026, 12, 31), date(2027, 3, 31)):
        put(ROWS[5], d, -11.2e6)                  # quarterly facility profit + amortisation
    # Equipment imports (BESS cells, transformers) in SAR equivalent
    for days, amt in [(26, 18.0e6), (54, 26.0e6), (82, 12.0e6)]:
        put(ROWS[6], as_of + timedelta(days=days), -amt)

    df = pd.DataFrame(data, index=[w.strftime("%d %b") for w in weeks]).T
    net = df.sum()
    opening, closing = [], []
    bal = opening_sar
    for v in net:
        opening.append(bal)
        bal += v
        closing.append(bal)
    df.loc["Net cash flow"] = net
    df.loc["Opening cash"] = opening
    df.loc["Closing cash"] = closing
    df.loc["Minimum buffer"] = MIN_BUFFER_SAR
    df.loc["Headroom incl. undrawn RCF"] = [c - MIN_BUFFER_SAR + UNDRAWN_RCF_SAR for c in closing]
    return df


def variance_history(as_of: date, seed: int = 5) -> pd.DataFrame:
    """Synthetic 8 past weeks of forecast vs actual by category, for accuracy tracking."""
    rng = random.Random(seed)
    start = week_start(as_of)
    rows = []
    for k in range(8, 0, -1):
        w = start - timedelta(weeks=k)
        for cat, base, noise in [("Receipts", 16e6, .28), ("Operating payments", -9.5e6, .12),
                                 ("Payroll & tax", -1.6e6, .04), ("Imports", -7e6, .22)]:
            fc = base * rng.uniform(.6, 1.4)
            act = fc * (1 + rng.uniform(-noise, noise))
            if cat == "Receipts" and k in (6, 3):
                act = fc * 0.45            # a delayed milestone
            rows.append({"week": w.strftime("%d %b"), "category": cat, "forecast": fc, "actual": act})
    df = pd.DataFrame(rows)
    df["variance"] = df["actual"] - df["forecast"]
    df["accuracy"] = 1 - (df["variance"].abs() / df["actual"].abs()).clip(upper=1)
    return df
