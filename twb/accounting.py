"""GL journal generation from reconciled statement lines (the TMS -> ERP accounting interface)."""
from __future__ import annotations

from .models import Entry
from .refdata import ACCOUNTS, FLOW_CODES, to_sar

OUT_CLEARING = "119000"     # outgoing payments clearing
IN_CLEARING = "118000"      # incoming receipts clearing
IC_ACCOUNT = "150000"       # intercompany / internal funding


def journals(entries: list[Entry]) -> list[dict]:
    """Return balanced journal lines for every MATCHED or AUTO-POSTED entry."""
    lines = []
    for n, e in enumerate([x for x in entries if x.recon_status in ("MATCHED", "AUTO-POSTED")], 1):
        acct = ACCOUNTS[e.acct_id]
        bank_gl = acct.gl_account
        code = e.flow_code
        if code in ("BNK-FEE", "BNK-PRF"):
            contra = FLOW_CODES[code][2]
        elif code == "IC-SWEEP":
            contra = IC_ACCOUNT
        elif code == "TRS-FX":
            contra = FLOW_CODES[code][2]
        elif e.cdi == "CRDT":
            contra = IN_CLEARING
        else:
            contra = OUT_CLEARING
        dr, cr = (bank_gl, contra) if e.cdi == "CRDT" else (contra, bank_gl)
        jid = f"JE-{e.booking_date:%Y%m%d}-{n:04d}"
        text = f"{FLOW_CODES.get(code, ('',))[0]} | {e.bank_ref} | {e.matched_to or e.recon_rule}"
        for gl, side in ((dr, "D"), (cr, "C")):
            lines.append({
                "journal": jid, "entity": acct.entity, "posting_date": e.booking_date.isoformat(),
                "gl_account": gl, "debit": e.amount if side == "D" else 0.0,
                "credit": e.amount if side == "C" else 0.0, "ccy": acct.ccy,
                "amount_sar": round(to_sar(e.amount, acct.ccy) * (1 if side == "D" else -1), 2),
                "text": text[:120], "source_entry": e.entry_id,
            })
    return lines
