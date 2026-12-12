"""Business-day calendars, cut-off times and value-date rolling.

Holiday tables are ILLUSTRATIVE for the demo period. A production TMS loads bank- and
currency-specific calendars from the provider or the banks.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

# weekday(): Monday=0 ... Sunday=6
WEEKENDS = {
    "SA": {4, 5},   # Friday, Saturday
    "AE": {5, 6},   # Saturday, Sunday (UAE banks since 2022)
    "GB": {5, 6},
    "US": {5, 6},
    "CN": {5, 6},
    "DE": {5, 6},
}

HOLIDAYS = {
    "SA": {date(2027, 2, 22),                      # Founding Day
           date(2027, 3, 9), date(2027, 3, 10), date(2027, 3, 11), date(2027, 3, 14)},  # Eid al-Fitr (approx.)
    "AE": {date(2026, 12, 2), date(2026, 12, 3), date(2027, 3, 9), date(2027, 3, 10)},
    "GB": {date(2026, 12, 25), date(2026, 12, 28), date(2027, 1, 1)},
    "US": {date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15)},
    "CN": {date(2027, 1, 1), date(2027, 2, 5), date(2027, 2, 8), date(2027, 2, 9)},
    "DE": {date(2026, 12, 25), date(2026, 12, 26), date(2027, 1, 1)},
}

# Settlement country of each currency (for cross-currency value-date checks)
CCY_COUNTRY = {"SAR": "SA", "AED": "AE", "GBP": "GB", "USD": "US", "CNY": "CN", "EUR": "DE"}


def is_business_day(d: date, country: str) -> bool:
    return d.weekday() not in WEEKENDS.get(country, {5, 6}) and d not in HOLIDAYS.get(country, set())


def is_business_day_all(d: date, countries: set[str]) -> bool:
    return all(is_business_day(d, c) for c in countries)


def roll_forward(d: date, countries: set[str]) -> date:
    """Following business-day convention across all calendars."""
    while not is_business_day_all(d, countries):
        d += timedelta(days=1)
    return d


def add_business_days(d: date, n: int, countries: set[str]) -> date:
    step = 1 if n >= 0 else -1
    remaining = abs(n)
    while remaining:
        d += timedelta(days=step)
        if is_business_day_all(d, countries):
            remaining -= 1
    return d


# Cut-offs (local time of the debit bank, AST for KSA). Illustrative.
CUTOFFS = {
    "DOMESTIC_HV": time(14, 0),     # RTGS high value SAR
    "DOMESTIC_INSTANT": None,       # 24/7 instant (amount-capped)
    "CROSS_BORDER": time(13, 0),
    "BOOK_TRANSFER": time(16, 0),
    "PAYROLL": time(12, 0),
}

INSTANT_CAP_SAR = 20_000  # SAMA sarie instant payments cap per transaction


def payment_type(debit_country: str, ccy: str, benef_country: str, amount: float, own_account: bool) -> str:
    if own_account:
        return "BOOK_TRANSFER"
    domestic = (debit_country == benef_country and CCY_COUNTRY.get(ccy) == debit_country)
    if domestic and debit_country == "SA" and amount <= INSTANT_CAP_SAR:
        return "DOMESTIC_INSTANT"
    if domestic:
        return "DOMESTIC_HV"
    return "CROSS_BORDER"


def execution_date(requested: date, submitted_at: datetime, debit_country: str, ccy: str,
                   ptype: str) -> tuple[date, list[str]]:
    """Return the achievable execution/value date and the reasons it moved."""
    notes = []
    countries = {debit_country, CCY_COUNTRY.get(ccy, debit_country)}
    d = max(requested, submitted_at.date())
    cutoff = CUTOFFS.get(ptype)
    if cutoff is not None and d == submitted_at.date() and submitted_at.time() > cutoff:
        d += timedelta(days=1)
        notes.append(f"after {cutoff.strftime('%H:%M')} cut-off")
    if ptype == "DOMESTIC_INSTANT":
        return d, notes
    rolled = roll_forward(d, countries)
    if rolled != d:
        closed = sorted(c for c in countries if not is_business_day(d, c))
        notes.append(f"{d.isoformat()} not a business day in {', '.join(closed)}")
    return rolled, notes
