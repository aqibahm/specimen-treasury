"""SWIFT MT helpers: the 'X' character set, amounts, dates and field wrapping."""
from __future__ import annotations

import re
import unicodedata
from datetime import date

X_ALLOWED = re.compile(r"[^A-Za-z0-9/\-?:().,'+ ]")


def to_x_charset(text: str) -> str:
    """Transliterate to the SWIFT X character set (MT messages cannot carry Arabic or '&', '_' ...)."""
    text = text.replace("&", "+").replace("_", "-").replace("@", "(AT)")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return X_ALLOWED.sub(" ", text)


def mt_amount(value: float) -> str:
    """125000.5 -> '125000,50' (comma decimal, no thousands separator)."""
    return f"{value:.2f}".replace(".", ",")


def parse_mt_amount(s: str) -> float:
    return float(s.replace(",", "."))


def yymmdd(d: date) -> str:
    return d.strftime("%y%m%d")


def parse_yymmdd(s: str) -> date:
    return date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))


def wrap(text: str, width: int = 35, lines: int = 4) -> list[str]:
    text = to_x_charset(text).strip()
    out = [text[i:i + width] for i in range(0, len(text), width)]
    return out[:lines] or [""]
