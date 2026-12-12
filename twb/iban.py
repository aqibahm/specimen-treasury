"""IBAN utilities: ISO 13616 mod-97 validation and check-digit generation.

Only the country formats used by the demo are hard-coded; the algorithm itself is generic.
"""
from __future__ import annotations

import re

# Country code -> (total length, BBAN regex) for the countries in the demo.
IBAN_FORMATS: dict[str, tuple[int, str]] = {
    "SA": (24, r"\d{2}[A-Z0-9]{18}"),      # 2-digit bank code + 18 alphanumeric account
    "AE": (23, r"\d{3}\d{16}"),            # 3-digit bank code + 16-digit account
    "GB": (22, r"[A-Z]{4}\d{6}\d{8}"),     # bank code + sort code + account number
    "DE": (22, r"\d{8}\d{10}"),
}


def _to_digits(s: str) -> str:
    return "".join(str(int(ch, 36)) for ch in s)


def mod97(iban: str) -> int:
    iban = iban.replace(" ", "").upper()
    rearranged = iban[4:] + iban[:4]
    return int(_to_digits(rearranged)) % 97


def check_digits(country: str, bban: str) -> str:
    """Compute the two IBAN check digits for a country code and BBAN."""
    value = int(_to_digits(bban.upper() + country.upper() + "00"))
    return f"{98 - value % 97:02d}"


def make_iban(country: str, bban: str) -> str:
    return f"{country}{check_digits(country, bban)}{bban}"


def validate(iban: str) -> tuple[bool, str]:
    """Return (ok, reason). Reason is empty when valid."""
    if not iban:
        return False, "IBAN missing"
    s = iban.replace(" ", "").upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{1,30}", s):
        return False, "Invalid characters or structure"
    country = s[:2]
    if country in IBAN_FORMATS:
        length, bban_re = IBAN_FORMATS[country]
        if len(s) != length:
            return False, f"{country} IBAN must be {length} characters (got {len(s)})"
        if not re.fullmatch(bban_re, s[4:]):
            return False, f"{country} BBAN structure invalid"
    if mod97(s) != 1:
        return False, "Check digits fail mod-97"
    return True, ""


def pretty(iban: str) -> str:
    s = iban.replace(" ", "")
    return " ".join(s[i:i + 4] for i in range(0, len(s), 4))


BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def validate_bic(bic: str) -> bool:
    return bool(bic) and bool(BIC_RE.match(bic))
