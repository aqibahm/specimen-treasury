"""FX: interest-rate-parity forwards, exposure vs hedge coverage, and mark-to-market."""
from __future__ import annotations

from datetime import date

import pandas as pd

from .models import Deal
from .refdata import MM_RATES, POLICY, SPOT_PER_USD, to_sar

DAYCOUNT = {"GBP": 365}            # money-market basis; most currencies ACT/360


def spot(base: str, quote: str) -> float:
    """Units of quote per 1 base."""
    return SPOT_PER_USD[quote] / SPOT_PER_USD[base]


def forward(base: str, quote: str, days: int) -> float:
    s = spot(base, quote)
    tq = days / DAYCOUNT.get(quote, 360)
    tb = days / DAYCOUNT.get(base, 360)
    return s * (1 + MM_RATES[quote] * tq) / (1 + MM_RATES[base] * tb)


def forward_points(base: str, quote: str, days: int, pip: float = 1e-4) -> float:
    return (forward(base, quote, days) - spot(base, quote)) / pip


PEGGED = {"USD", "AED"}

# Transaction exposures (payables in foreign currency, by month) for SAR-functional entities.
EXPOSURES = {
    "EUR": {"2027-01": 1_900_000, "2027-02": 1_200_000, "2027-03": 2_400_000, "2027-04": 800_000,
            "2027-05": 1_100_000, "2027-06": 600_000, "2027-09": 1_500_000},
    "CNY": {"2027-01": 15_000_000, "2027-02": 32_000_000, "2027-03": 18_000_000, "2027-04": 25_000_000,
            "2027-05": 10_000_000, "2027-06": 8_000_000, "2027-08": 30_000_000},
    "GBP": {"2027-01": 900_000, "2027-03": 400_000},
    "USD": {"2027-01": 6_500_000, "2027-02": 4_000_000, "2027-03": 5_200_000},
}


def policy_ratio(months_ahead: int) -> float:
    if months_ahead <= 3:
        return POLICY["hedge_ratio_0_3m"]
    if months_ahead <= 6:
        return POLICY["hedge_ratio_3_6m"]
    return POLICY["hedge_ratio_6_12m"]


def coverage(deals: list[Deal], as_of: date) -> pd.DataFrame:
    rows = []
    for ccy, months in EXPOSURES.items():
        for m, exp in months.items():
            y, mo = map(int, m.split("-"))
            ahead = (y - as_of.year) * 12 + mo - as_of.month
            hedged = sum(d.buy_amount for d in deals if d.buy_ccy == ccy and d.value_date.strftime("%Y-%m") == m)
            target = 0.0 if ccy in PEGGED else policy_ratio(ahead)
            rows.append({"ccy": ccy, "month": m, "months_ahead": ahead, "exposure": exp, "hedged": hedged,
                         "coverage": hedged / exp if exp else 0, "policy": target,
                         "gap_to_policy": max(0.0, target * exp - hedged),
                         "exposure_sar": to_sar(exp, ccy), "pegged": ccy in PEGGED})
    return pd.DataFrame(rows).sort_values(["ccy", "month"])


def mtm(deals: list[Deal], as_of: date) -> pd.DataFrame:
    rows = []
    for d in deals:
        days = (d.value_date - as_of).days
        mkt = forward(d.buy_ccy, d.sell_ccy, days)          # sell ccy per 1 buy ccy
        value_sell = d.buy_amount * (mkt - d.rate) / (1 + MM_RATES[d.sell_ccy] * days / 360)
        rows.append({"deal": d.deal_id, "type": d.deal_type, "pair": f"{d.buy_ccy}/{d.sell_ccy}",
                     "notional": d.buy_amount, "contract_rate": d.rate, "market_forward": mkt,
                     "value_date": d.value_date, "days": days,
                     "mtm_sar": to_sar(value_sell, d.sell_ccy), "counterparty": d.counterparty,
                     "confirmed": d.confirmed})
    return pd.DataFrame(rows)
