"""MT101 (Request for Transfer) writer – for banks that still take legacy MT on their corporate channel."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from .models import Beneficiary, Payment
from .refdata import ACCOUNTS, ENTITIES
from .swift import mt_amount, to_x_charset, wrap, yymmdd


def write(payments: list[Payment], beneficiaries: dict[str, Beneficiary], sender_ref: str,
          sender_bic: str = "SPCMSAR0XXX") -> str:
    by_acct = defaultdict(list)
    for p in payments:
        by_acct[(p.debit_acct, p.execution_date or p.requested_date)].append(p)
    msgs = []
    total = len(by_acct)
    for idx, ((acct_id, exec_date), items) in enumerate(sorted(by_acct.items(), key=lambda x: str(x[0])), 1):
        acct = ACCOUNTS[acct_id]
        ent = ENTITIES[acct.entity]
        lines = [
            f"{{1:F01{sender_bic}0000000000}}{{2:I101{acct.bic}XXXXN}}{{4:",
            f":20:{to_x_charset(sender_ref)[:13]}{idx:03d}",
            f":28D:{idx}/{total}",
            f":50H:/{acct.iban}",
            *wrap(ent.name, 35, 4),
            f":30:{yymmdd(exec_date)}",
        ]
        for p in items:
            ben = beneficiaries[p.ben_id]
            lines += [
                f":21:{to_x_charset(p.e2e_id)[:16]}",
                f":32B:{p.ccy}{mt_amount(p.amount)}",
                f":57A:{ben.bic}",
                f":59:/{ben.account}",
                *wrap(ben.name, 35, 2),
                *wrap(f"{ben.town or ''} {ben.country}".strip(), 35, 1),
                ":70:" + wrap(p.remittance, 35, 4)[0],
                *wrap(p.remittance, 35, 4)[1:],
                ":71A:SHA",
            ]
        lines.append("-}")
        msgs.append("\n".join(lines))
    return "\n\n".join(msgs)
